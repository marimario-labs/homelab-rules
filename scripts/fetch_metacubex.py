#!/usr/bin/env python3
"""Fetch selected MetaCubeX meta-rules-dat lists and convert them for Surge.

Outputs:
  dist/surge-domainset/meta/<name>.list   (Surge DOMAIN-SET)
  dist/surge/meta-ip/<name>.list          (Surge IP RULE-SET)

Only MetaCubeX meta-rules-dat (meta branch) is fetched. Never fetch or embed
SukkaW/Surge (AGPL-3.0) artifacts in this repository.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import ipaddress
import subprocess
import sys
import urllib.request
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo"

GEOSITES = {
    "cn": 50000,
    "category-cdn-cn": 20,
    "google": 500,
    "github": 20,
    "youtube": 50,
    "netflix": 10,
    "disney": 50,
    "hbo": 20,
    "hulu": 15,
    "spotify": 10,
    "tiktok": 15,
    "paypal": 50,
    "meta": 100,
    "category-doh": 30,
    "category-ntp": 30,
    "category-remote-control": 3,
    "private": 30,
}

GEOIPS = {
    "google": 1000,
    "netflix": 20,
    "private": 10,
}


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "homelab-rules-builder/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def convert_geosite_to_domainset(text: str) -> list[str]:
    entries: set[str] = set()
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "#" in line:
            line = line.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("full:"):
            domain = line[5:].strip().lower()
            if domain and not any(c in domain for c in ("*", "/", ":", " ", "@", "+")):
                entries.add(domain)
            continue
        if line.startswith("+.") or line.startswith("*."):
            domain = line[2:].strip().lower()
            if domain and not any(c in domain for c in ("*", "/", ":", " ", "@", "+")):
                entries.add(f".{domain}")
            continue
        if line.startswith("."):
            domain = line[1:].strip().lower()
            if domain and not any(c in domain for c in ("*", "/", ":", " ", "@", "+")):
                entries.add(f".{domain}")
            continue
        if any(c in line for c in ("*", "/", ":", " ", "@", "+")):
            continue
        entries.add(line.lower())
    return sorted(entries)


def convert_geoip_to_ruleset(text: str) -> list[str]:
    entries: list[str] = []
    seen: set[str] = set()
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        net = ipaddress.ip_network(line, strict=False)
        rule = f"IP-CIDR6,{net}" if net.version == 6 else f"IP-CIDR,{net}"
        if rule not in seen:
            seen.add(rule)
            entries.append(rule)
    return entries


def count_entries_in_text(text: str) -> int:
    return sum(1 for line in text.splitlines() if line.strip() and not line.strip().startswith("#"))


def read_baseline_count(root_dir: Path, rel_dist_path: str, baseline_ref: str | None) -> int | None:
    local_file = root_dir / "dist" / rel_dist_path
    if local_file.is_file():
        return count_entries_in_text(local_file.read_text(encoding="utf-8", errors="ignore"))
    if baseline_ref:
        proc = subprocess.run(
            ["git", "-C", str(root_dir), "show", f"{baseline_ref}:{rel_dist_path}"],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            return count_entries_in_text(proc.stdout)
    return None


def validate_count(name: str, new_count: int, min_count: int, baseline_count: int | None):
    if new_count < min_count:
        raise ValueError(f"{name}: entry count {new_count} is below minimum {min_count}")
    if baseline_count and baseline_count > 2 * new_count:
        raise ValueError(
            f"{name}: entry count dropped sharply from {baseline_count} to {new_count}"
        )


def write_output(out_path: Path, title: str, source_url: str, entries: list[str]):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    header = [
        f"# Profile: {title}",
        f"# Source: {source_url}",
        f"# Total: {len(entries)}",
        "",
    ]
    out_path.write_text("\n".join(header + entries) + "\n", encoding="utf-8")


def process_geosite(root_dir: Path, name: str, min_count: int, baseline_ref: str | None) -> tuple[str, int]:
    url = f"{BASE_URL}/geosite/{name}.list"
    raw = fetch_text(url)
    entries = convert_geosite_to_domainset(raw)
    rel_path = f"surge-domainset/meta/{name}.list"
    baseline = read_baseline_count(root_dir, rel_path, baseline_ref)
    validate_count(f"geosite/{name}", len(entries), min_count, baseline)
    write_output(root_dir / "dist" / rel_path, f"meta/{name} (Surge DOMAIN-SET)", url, entries)
    return rel_path, len(entries)


def process_geoip(root_dir: Path, name: str, min_count: int, baseline_ref: str | None) -> tuple[str, int]:
    url = f"{BASE_URL}/geoip/{name}.list"
    raw = fetch_text(url)
    entries = convert_geoip_to_ruleset(raw)
    rel_path = f"surge/meta-ip/{name}.list"
    baseline = read_baseline_count(root_dir, rel_path, baseline_ref)
    validate_count(f"geoip/{name}", len(entries), min_count, baseline)
    write_output(root_dir / "dist" / rel_path, f"meta-ip/{name} (Surge IP RULE-SET)", url, entries)
    return rel_path, len(entries)


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch and convert MetaCubeX rules for Surge.")
    parser.add_argument(
        "--baseline-ref",
        default=None,
        help="Optional git ref (e.g. origin/release) used to guard against sharp drops.",
    )
    args = parser.parse_args()

    root_dir = Path(__file__).resolve().parent.parent
    tasks = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        for name, min_count in GEOSITES.items():
            tasks.append(executor.submit(process_geosite, root_dir, name, min_count, args.baseline_ref))
        for name, min_count in GEOIPS.items():
            tasks.append(executor.submit(process_geoip, root_dir, name, min_count, args.baseline_ref))

        results = []
        for fut in concurrent.futures.as_completed(tasks):
            results.append(fut.result())

    for rel_path, count in sorted(results):
        print(f"Built {rel_path} ({count} entries)")
    print(f"MetaCubeX conversion complete: {len(results)} files generated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
