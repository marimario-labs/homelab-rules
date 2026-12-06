# 0006: Ship a Mihomo configuration template instead of per-person configurations

Status: accepted, 2026-12-06

## Context

The rule sets of this repository cover the business groups of a cross-border e-commerce
seller, but a Mihomo user still has to write the policy groups, the rule order, the DNS
block and the proxy provider by hand, and the result differs from person to person. The
people who need this use their own airport subscription and do not share one.

A Surge module cannot solve this for Mihomo users, and even for Surge a module cannot
define policy groups (ADR 0005). Sub-Store can render whole configurations, but it runs
on a private host and every rendered file would contain the subscription link of its
owner.

## Decision

Publish `templates/mihomo/` in this repository:

- `gateway.yaml` and `desktop.yaml` hold the settings that differ between a router and a
  computer: listener, TUN, process matching, control interface.
- `config.yaml` holds everything both share: sniffer, DNS, one proxy provider, the policy
  groups and the rules. It references the `mrs` rule sets of the `release` branch and of
  MetaCubeX meta-rules-dat.
- Five placeholders (`{{SUBSCRIPTION_URL}}`, `{{CONTROLLER_SECRET}}`,
  `{{DNS_LISTEN}}`, `{{RESIDENTIAL_FILTER}}`, `{{RESIDENTIAL_US_FILTER}}`) are replaced
  when a configuration is rendered. The placeholders themselves stay in the template, so
  the template contains no secret.
- `scripts/build.py` fails when a template references a rule set that the build does not
  produce.

Rules of the template:

- Rule sets are downloaded with `proxy: DIRECT`. Mihomo matches its own downloads by its
  rules when the field is missing; at start-up no rule set is loaded yet, so the download
  fell through to the catch-all policy and failed. fastly.jsdelivr.net is reachable from
  mainland China without a proxy.
- Groups that carry logins of accounts (`🏪 海外平台`, `🗽 美国金融`) are `select` groups
  with `empty-fallback: REJECT`. An account must keep one exit; an empty group therefore
  blocks the site instead of moving it to another node.
- Advertisement blocking uses MetaCubeX `category-ads-all`. skk's rule set, used by the
  Surge profile of the repository owner, has no format that Mihomo can load.
- No process rules. The process rules of the repository owner name personal applications.
- The `tun` block copies the values that luci-app-nikki uses (`auto-route`, `auto-redirect`
  and `auto-detect-interface` off); the package sets up the forwarding rules.
- The DNS block names its upstreams by IP address and sets `proxy-server-nameserver`.
  luci-app-nikki can turn on `respect-rules`. With it on, Mihomo rejects a configuration
  without `proxy-server-nameserver`, and a domain-form upstream such as `doh.pub` matches
  the `doh_domain` reject rule of the configuration itself.

The generator and the parameter files are not part of this repository, because a
parameter file contains a subscription link.

## Considered options

- **Rendered configurations stored in Sub-Store**: every file contains the subscription
  link of one person, and the friends do not use the owner's Sub-Store.
- **Only the Surge module**: it helps Surge users with the seller back ends, but Mihomo
  users still need the groups, and a module cannot add them.
- **One template per person under version control**: the differences between people are
  four parameter values; the template would be repeated and drift.
- **`url-test` for the account groups**: a latency change would move an account to
  another exit.

## Consequences

- Rule and group decisions now live in two places that must be kept consistent: the
  Surge profile of the repository owner and `templates/mihomo/config.yaml`. Both read the
  same rule sets, so list changes reach both without an edit.
- The two kinds of advertisement blocking differ in coverage; the allow lists are
  evaluated before the block list in both.
- On 2026-12-06 the `desktop` variant was run once with Mihomo v1.19.34 on macOS: all 24
  rule sets loaded and 16 test requests hit the expected rule and policy. The same day the
  `gateway` variant ran under luci-app-nikki on an ImmortalWrt 25.12.2 virtual machine
  (Mihomo `alpha-ac017cd`, `respect-rules` on, the package's mixin file switched off): all
  24 rule sets loaded, and 16 requests from the router itself and 16 requests from another
  device through the mixed port hit the expected rule and policy. The first start failed
  because `proxy-server-nameserver` was missing, which led to the DNS rule above. Not
  verified: a LAN device that uses the router as its gateway, and the package's mixin file
  together with the template.
- PayPal refused the connection through the four residential nodes of the airport used in
  the test and answered through DIRECT. `💳 贝宝支付` therefore needs an exit that is known
  to reach PayPal.
- `landing-override` and `direct-override` are empty lists and are not referenced.
