#!/usr/bin/env python3
"""
homelab-rules builder
Generates routing rule-sets for Surge (.list), Mihomo (text & .mrs), and sing-box (.json & .srs).
"""

import ipaddress
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

COMMON_TWO_PART_TLDS = {
    "com.cn", "net.cn", "org.cn", "gov.cn", "edu.cn",
    "co.uk", "org.uk", "me.uk", "ltd.uk", "plc.uk",
    "co.jp", "ne.jp", "or.jp", "ac.jp", "go.jp",
    "com.hk", "org.hk", "net.hk", "edu.hk", "gov.hk", "idv.hk",
    "com.tw", "org.tw", "net.tw", "idv.tw",
    "com.au", "net.au", "org.au",
    "com.sg", "net.sg", "org.sg", "edu.sg", "gov.sg",
    "com.my", "net.my", "org.my", "edu.my", "gov.my",
    "co.id", "or.id", "web.id", "ac.id", "sch.id", "go.id", "net.id",
    "co.th", "in.th", "go.th", "ac.th", "net.th", "or.th",
    "com.ph", "net.ph", "org.ph", "edu.ph", "gov.ph",
    "com.vn", "net.vn", "org.vn", "edu.vn", "gov.vn", "int.vn",
    "com.br", "net.br", "org.br", "gov.br",
    "com.mx", "net.mx", "org.mx", "gob.mx", "edu.mx",
    "com.ar", "net.ar", "org.ar", "edu.ar", "gob.ar",
    "com.tr", "net.tr", "org.tr", "edu.tr", "gov.tr",
    "co.in", "net.in", "org.in", "firm.in", "gen.in", "ind.in", "edu.in", "gov.in",
    "co.kr", "or.kr", "pe.kr", "re.kr",
    "co.nz", "net.nz", "org.nz", "ac.nz", "govt.nz",
    "co.za", "net.za", "org.za", "web.za", "gov.za",
    "com.ua", "net.ua", "org.ua",
}

# Aggregates are built from the source lists named here and published like a source list.
# The three ecommerce-* aggregates are routed to different policies, so each entry belongs
# to one of them.
ECOMMERCE_AGGREGATES = {
    "ecommerce-account": ["amazon", "ebay", "etsy", "shopee", "walmart", "shopify"],
    "ecommerce-seller": ["temu-seller", "lazada-seller"],
    "ecommerce-buyer": ["temu-buyer", "lazada-buyer", "marketplaces"],
}
AGGREGATES = dict(ECOMMERCE_AGGREGATES)
AGGREGATES["ecommerce"] = sum(ECOMMERCE_AGGREGATES.values(), []) + ["tiktok-shop", "aliexpress"]

ADS_ALLOW_PARTS = [
    "ads-allow-meta",
    "ads-allow-tiktok",
    "ads-allow-google",
    "ads-allow-attribution",
]

FORBIDDEN_PROCESS_NAMES = {
    "node",
    "node.exe",
    "python",
    "python3",
    "python.exe",
    "bash",
    "sh",
    "Electron",
    "Updater",
    "parsecd",
}

# Surge modules cannot define policies, so module rules use the built-in policy DIRECT.
MODULES = {
    "ecommerce-seller-direct": {
        "title": "电商卖家后台直连",
        "desc": "Temu、Lazada 的卖家后台和速卖通走 DIRECT，规则插在规则列表最前面。由 marimario-labs/homelab-rules 生成。",
        "lists": ECOMMERCE_AGGREGATES["ecommerce-seller"] + ["aliexpress"],
    },
}


def is_apex_domain(domain: str) -> bool:
    """Check if domain is a registered root/apex domain (e.g. example.com, example.com.cn)."""
    parts = domain.lower().split(".")
    if len(parts) <= 2:
        return True
    last_two = f"{parts[-2]}.{parts[-1]}"
    if last_two in COMMON_TWO_PART_TLDS and len(parts) == 3:
        return True
    return False


def is_ip_or_cidr(entry: str) -> bool:
    """Check if entry is a valid IPv4/IPv6 address or CIDR network."""
    try:
        ipaddress.ip_network(entry, strict=False)
        return True
    except ValueError:
        return False


def classify_entry(raw_line: str):
    """
    Parse and classify a single rule line.
    Returns (rule_type, cleaned_value)
    rule_type: 'cidr' | 'wildcard' | 'suffix' | 'full'
    """
    line = raw_line.strip()
    if not line or line.startswith("#"):
        return None, None

    # Classical Surge/Mihomo prefixes
    if line.startswith("IP-CIDR,"):
        parts = line.split(",")
        return "cidr", parts[1].strip()
    if line.startswith("DOMAIN-SUFFIX,"):
        return "suffix", line.split(",", 1)[1].strip()
    if line.startswith("DOMAIN,"):
        return "full", line.split(",", 1)[1].strip()
    if line.startswith("DOMAIN-KEYWORD,"):
        return "wildcard", line.split(",", 1)[1].strip()
    if line.startswith("DOMAIN-WILDCARD,"):
        return "wildcard", line.split(",", 1)[1].strip()

    # Domain syntax prefixes
    if line.startswith("+."):
        return "suffix", line[2:].strip().lower()
    if line.startswith("."):
        return "suffix", line[1:].strip().lower()
    if line.startswith("full:"):
        return "full", line[5:].strip().lower()

    # CIDR network or IP
    if is_ip_or_cidr(line):
        return "cidr", line

    # Wildcard domain
    if "*" in line:
        return "wildcard", line.lower()

    # Plain domain: check if apex (suffix) or FQDN host (full)
    domain = line.lower()
    if is_apex_domain(domain):
        return "suffix", domain
    return "full", domain


def parse_source_file(file_path: Path):
    """Read and parse all rules in a source file with deduplication and sorting."""
    cidrs = set()
    suffixes = set()
    full_domains = set()
    wildcards = set()

    with open(file_path, "r", encoding="utf-8") as f:
        for raw_line in f:
            rule_type, val = classify_entry(raw_line)
            if not rule_type:
                continue
            if rule_type == "cidr":
                cidrs.add(val)
            elif rule_type == "suffix":
                suffixes.add(val)
            elif rule_type == "full":
                full_domains.add(val)
            elif rule_type == "wildcard":
                wildcards.add(val)

    return {
        "cidr": sorted(cidrs),
        "suffix": sorted(suffixes),
        "full": sorted(full_domains),
        "wildcard": sorted(wildcards),
    }


def merge_parsed(parsed_lists):
    """Merge parsed lists into one parsed dict."""
    merged = {key: set() for key in ("cidr", "suffix", "full", "wildcard")}
    for parsed in parsed_lists:
        for key in merged:
            merged[key].update(parsed[key])
    return {key: sorted(values) for key, values in merged.items()}


def validate_aggregates(routing_names):
    for name, members in AGGREGATES.items():
        if name in routing_names:
            sys.exit(f"{name} is an aggregate; remove src/routing/{name}.list")
        missing = [member for member in members if member not in routing_names]
        if missing:
            sys.exit(f"{name} refers to missing lists: {', '.join(missing)}")


def validate_ads_allow(routing_names, parsed_by_name):
    """Ensure the 4 platform ads-allow lists exist, are disjoint, and match legacy ads-allow if present."""
    missing = [name for name in ADS_ALLOW_PARTS if name not in routing_names]
    if missing:
        sys.exit(f"missing ads-allow platform lists: {', '.join(missing)}")

    for index, name in enumerate(ADS_ALLOW_PARTS):
        for other in ADS_ALLOW_PARTS[index + 1:]:
            for key in ("cidr", "suffix", "full", "wildcard"):
                common = set(parsed_by_name[name][key]) & set(parsed_by_name[other][key])
                if common:
                    sys.exit(f"{name} and {other} both contain: {', '.join(sorted(common))}")

    merged = merge_parsed(parsed_by_name[name] for name in ADS_ALLOW_PARTS)
    if "ads-allow" in parsed_by_name and parsed_by_name["ads-allow"] != merged:
        sys.exit("src/routing/ads-allow.list differs from the union of ads-allow-* lists")
    return merged


def _mihomo_domain_valid(pattern: str):
    if not pattern or pattern.endswith("."):
        return "empty or trailing dot"
    if any(ch.isspace() for ch in pattern):
        return "whitespace is not allowed"
    parts = pattern.lower().split(".")
    if len(parts) == 1 and parts[0] == "":
        return "empty domain"
    for i, part in enumerate(parts[1:], 2):
        if part == "":
            return f"empty label {i}"
    for i, part in enumerate(parts):
        if "+" in part:
            if part != "+" or i != 0 or len(parts) == 1:
                return f"invalid '+' placement in {pattern}"
        if "*" in part and part != "*":
            return f"partial wildcard in label {i + 1}: {pattern}"
    return None


def validate_fakeip_filter(parsed):
    """Ensure dns/fakeip-filter entries satisfy Mihomo DomainTrie wildcard rules."""
    if parsed["cidr"]:
        sys.exit(f"dns/fakeip-filter must not contain CIDR entries: {', '.join(parsed['cidr'])}")
    for item in parsed["suffix"]:
        err = _mihomo_domain_valid(f"+.{item}")
        if err:
            sys.exit(f"invalid fakeip-filter suffix '+.{item}': {err}")
    for item in parsed["full"]:
        err = _mihomo_domain_valid(item)
        if err:
            sys.exit(f"invalid fakeip-filter domain '{item}': {err}")
    for item in parsed["wildcard"]:
        err = _mihomo_domain_valid(item)
        if err:
            sys.exit(f"invalid fakeip-filter wildcard '{item}': {err}")


def generate_surge_always_real_ip(parsed, out_path: Path):
    """Generate flat Surge Host List entries for [General] always-real-ip."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    entries = set()
    for item in parsed["suffix"]:
        entries.add(item)
        entries.add(f"*.{item}")
    entries.update(parsed["full"])
    entries.update(parsed["wildcard"])

    ordered = sorted(entries)
    lines = [
        "# Profile: always-real-ip (Surge Host List)",
        "# Source: https://github.com/marimario-labs/homelab-rules",
        f"# Total: {len(ordered)}",
        "",
        *ordered,
    ]
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def generate_surge_domainset(parsed, out_path: Path, category: str, name: str):
    """Generate Surge DOMAIN-SET format (.domain for suffixes, domain for exact hosts)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    count = len(parsed["suffix"]) + len(parsed["full"])
    lines = [
        f"# Profile: {name} ({category})",
        "# Source: https://github.com/marimario-labs/homelab-rules",
        f"# Total: {count}",
        "",
    ]
    for item in parsed["suffix"]:
        lines.append(f".{item}")
    for item in parsed["full"]:
        lines.append(item)

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def validate_and_copy_apps_yaml(src_dir: Path, dist_dir: Path):
    """Validate src/processes/apps.yaml against forbidden interpreter names and copy to dist/."""
    apps_src = src_dir / "processes" / "apps.yaml"
    if not apps_src.is_file():
        sys.exit(f"missing process inventory: {apps_src}")

    text = apps_src.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text)
        categories = (data or {}).get("categories") or {}
        if not categories:
            sys.exit("src/processes/apps.yaml must define categories")
        in_apps = True
        def walk_rules(obj, key_ctx=""):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    walk_rules(v, k)
            elif isinstance(obj, list):
                for item in obj:
                    walk_rules(item, key_ctx)
            elif isinstance(obj, str) and key_ctx not in ("path_regex", "process_path_regex"):
                if obj in FORBIDDEN_PROCESS_NAMES:
                    sys.exit(f"forbidden shared/ambiguous process name in apps.yaml: {obj}")
        walk_rules(categories)
    except ModuleNotFoundError:
        in_categories = False
        for raw in text.splitlines():
            stripped = raw.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if stripped == "categories:":
                in_categories = True
                continue
            if not in_categories or "path_regex" in stripped:
                continue
            if stripped.startswith("- "):
                val = stripped[2:].strip().strip("'\"")
                if val in FORBIDDEN_PROCESS_NAMES:
                    sys.exit(f"forbidden shared/ambiguous process name in apps.yaml: {val}")
            elif ":" in stripped:
                val = stripped.split(":", 1)[1].strip().strip("'\"")
                if val in FORBIDDEN_PROCESS_NAMES:
                    sys.exit(f"forbidden shared/ambiguous process name in apps.yaml: {val}")

    out_path = dist_dir / "processes" / "apps.yaml"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(apps_src, out_path)
    print("Built processes/apps.yaml")


def check_disjoint(aggregates):
    """Seller hosts may sit below a buyer suffix; anything else must belong to one aggregate."""
    names = list(ECOMMERCE_AGGREGATES)
    for index, name in enumerate(names):
        for other in names[index + 1:]:
            for key in ("suffix", "full", "wildcard"):
                common = set(aggregates[name][key]) & set(aggregates[other][key])
                if common:
                    sys.exit(f"{name} and {other} both contain: {', '.join(sorted(common))}")

    account_suffixes = aggregates["ecommerce-account"]["suffix"]
    for suffix in account_suffixes:
        overlap = [s for s in aggregates["ecommerce-buyer"]["suffix"]
                   if suffix == s or suffix.endswith(f".{s}") or s.endswith(f".{suffix}")]
        if overlap:
            sys.exit(f"ecommerce-account entry {suffix} overlaps ecommerce-buyer: {', '.join(overlap)}")


def generate_surge_module(parsed, out_path: Path, spec: dict):
    """Generate a Surge module; its rules are inserted at the top of the profile's rule list."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"#!name={spec['title']}", f"#!desc={spec['desc']}", "", "[Rule]"]
    for item in parsed["suffix"]:
        lines.append(f"DOMAIN-SUFFIX,{item},DIRECT")
    for item in parsed["full"]:
        lines.append(f"DOMAIN,{item},DIRECT")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def generate_surge(parsed, out_path: Path, category: str, name: str):
    """Generate Surge format rule list."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Profile: {name} ({category})",
        f"# Source: https://github.com/marimario-labs/homelab-rules",
    ]
    count = sum(len(v) for v in parsed.values())
    lines.append(f"# Total: {count}")
    lines.append("")

    for item in parsed["suffix"]:
        lines.append(f"DOMAIN-SUFFIX,{item}")
    for item in parsed["full"]:
        lines.append(f"DOMAIN,{item}")
    for item in parsed["wildcard"]:
        lines.append(f"DOMAIN-WILDCARD,{item}")
    for item in parsed["cidr"]:
        lines.append(f"IP-CIDR,{item},no-resolve")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def generate_mihomo_text(parsed, out_path: Path, category: str, name: str):
    """Generate Mihomo plain text format rule list."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Profile: {name} ({category})",
        f"# Source: https://github.com/marimario-labs/homelab-rules",
    ]
    count = sum(len(v) for v in parsed.values())
    lines.append(f"# Total: {count}")
    lines.append("")

    for item in parsed["suffix"]:
        lines.append(f"+.{item}")
    for item in parsed["full"]:
        lines.append(item)
    for item in parsed["wildcard"]:
        lines.append(item)
    for item in parsed["cidr"]:
        lines.append(item)

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def generate_singbox_json(parsed, out_path: Path):
    """Generate sing-box rule-set source JSON (version 2)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rule_obj = {}

    if parsed["full"]:
        rule_obj["domain"] = parsed["full"]
    if parsed["suffix"]:
        rule_obj["domain_suffix"] = parsed["suffix"]
    if parsed["wildcard"]:
        regexes = []
        for item in parsed["wildcard"]:
            pat = re.escape(item).replace(r"\*", ".*")
            regexes.append(f"^{pat}$")
        rule_obj["domain_regex"] = sorted(regexes)
    if parsed["cidr"]:
        rule_obj["ip_cidr"] = parsed["cidr"]

    payload = {
        "version": 2,
        "rules": [rule_obj] if rule_obj else [],
    }

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.write("\n")


HOMELAB_RULE_SET = re.compile(r"homelab-rules@release/mrs/([a-z-]+)/([a-z0-9-]+)\.mrs")


def validate_templates(template_dir: Path, built_names):
    """A mihomo template may only download rule sets that this build publishes and that are not empty."""
    referenced = set()
    for template in sorted(template_dir.glob("*.yaml")):
        referenced.update(HOMELAB_RULE_SET.findall(template.read_text(encoding="utf-8")))
    missing = sorted(name for name in referenced if name not in built_names)
    if missing:
        sys.exit("templates reference rule sets that are not built: "
                 + ", ".join("/".join(name) for name in missing))


def compile_mrs(text_path: Path, mrs_path: Path, has_cidr: bool, has_domain: bool):
    """Compile Mihomo MRS binary using mihomo convert-ruleset."""
    if not shutil.which("mihomo"):
        return False

    behavior = "ipcidr" if (has_cidr and not has_domain) else "domain"
    mrs_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            ["mihomo", "convert-ruleset", behavior, "text", str(text_path), str(mrs_path)],
            check=True,
            capture_output=True,
            text=True,
        )
        return True
    except subprocess.CalledProcessError as e:
        print(f"Warning: Failed to compile MRS for {text_path}: {e.stderr.strip()}", file=sys.stderr)
        return False


def compile_srs(json_path: Path, srs_path: Path):
    """Compile sing-box SRS binary using sing-box rule-set compile."""
    if not shutil.which("sing-box"):
        return False

    srs_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            ["sing-box", "rule-set", "compile", str(json_path), "-o", str(srs_path)],
            check=True,
            capture_output=True,
            text=True,
        )
        return True
    except subprocess.CalledProcessError as e:
        print(f"Warning: Failed to compile SRS for {json_path}: {e.stderr.strip()}", file=sys.stderr)
        return False


def build_list(parsed, category: str, name: str, dist_dir: Path, has_mihomo: bool, has_singbox: bool):
    """Write all formats of one list and return the formats written."""
    generate_surge(parsed, dist_dir / "surge" / category / f"{name}.list", category, name)
    text_path = dist_dir / "text" / category / f"{name}.list"
    generate_mihomo_text(parsed, text_path, category, name)
    json_path = dist_dir / "singbox" / category / f"{name}.json"
    generate_singbox_json(parsed, json_path)
    written = ["surge", "text", "singbox"]

    rule_count = sum(len(v) for v in parsed.values())
    has_domain = bool(parsed["suffix"] or parsed["full"] or parsed["wildcard"])
    has_cidr = bool(parsed["cidr"])

    if rule_count > 0 and not has_cidr and not parsed["wildcard"]:
        generate_surge_domainset(
            parsed,
            dist_dir / "surge-domainset" / category / f"{name}.list",
            category,
            name,
        )
        written.append("surge-domainset")

    if has_mihomo and rule_count > 0:
        mrs_path = dist_dir / "mrs" / category / f"{name}.mrs"
        if compile_mrs(text_path, mrs_path, has_cidr=has_cidr, has_domain=has_domain):
            written.append("mrs")

    if has_singbox and rule_count > 0:
        srs_path = dist_dir / "srs" / category / f"{name}.srs"
        if compile_srs(json_path, srs_path):
            written.append("srs")

    print(f"Built {category}/{name} ({rule_count} rules)")
    return written


def main():
    root_dir = Path(__file__).resolve().parent.parent
    src_dir = root_dir / "src"
    dist_dir = root_dir / "dist"

    has_mihomo = bool(shutil.which("mihomo"))
    has_singbox = bool(shutil.which("sing-box"))

    print(f"Starting build from {src_dir}")
    print(f"Tools detected - mihomo: {has_mihomo}, sing-box: {has_singbox}")

    list_files = sorted(src_dir.glob("*/*.list"))
    if not list_files:
        print("No .list files found in src/", file=sys.stderr)
        sys.exit(1)

    routing_names = {f.stem for f in list_files if f.parent.name == "routing"}
    validate_aggregates(routing_names)

    built_counts = {"surge": 0, "surge-domainset": 0, "text": 0, "singbox": 0, "mrs": 0, "srs": 0}
    parsed_by_name = {}
    built_names = set()

    for src_file in list_files:
        category = src_file.parent.name
        name = src_file.stem
        parsed = parse_source_file(src_file)
        if category == "dns" and name == "fakeip-filter":
            validate_fakeip_filter(parsed)
            generate_surge_always_real_ip(parsed, dist_dir / "surge" / "dns" / "always-real-ip.txt")
        if any(parsed.values()):
            built_names.add((category, name))
        if category == "routing":
            parsed_by_name[name] = parsed
        for fmt in build_list(parsed, category, name, dist_dir, has_mihomo, has_singbox):
            built_counts[fmt] += 1

    ads_allow_merged = validate_ads_allow(routing_names, parsed_by_name)

    aggregates = {name: merge_parsed(parsed_by_name[member] for member in members)
                  for name, members in AGGREGATES.items()}
    check_disjoint(aggregates)
    if "ads-allow" not in parsed_by_name:
        aggregates["ads-allow"] = ads_allow_merged

    for name, parsed in aggregates.items():
        built_names.add(("routing", name))
        for fmt in build_list(parsed, "routing", name, dist_dir, has_mihomo, has_singbox):
            built_counts[fmt] += 1

    validate_templates(root_dir / "templates" / "mihomo", built_names)
    validate_and_copy_apps_yaml(src_dir, dist_dir)

    for module_name, spec in MODULES.items():
        parsed = merge_parsed(parsed_by_name[member] for member in spec["lists"])
        generate_surge_module(parsed, dist_dir / "surge" / "modules" / f"{module_name}.sgmodule", spec)
        print(f"Built surge/modules/{module_name}.sgmodule ({sum(len(v) for v in parsed.values())} rules)")

    print("\nBuild summary:")
    for fmt, count in built_counts.items():
        print(f"  {fmt.upper()}: {count} files generated")


if __name__ == "__main__":
    main()
