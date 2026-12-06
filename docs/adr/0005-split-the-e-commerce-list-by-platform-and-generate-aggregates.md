# 0005: Split the e-commerce list by platform and generate aggregates

Status: accepted, 2026-12-06

## Context

`src/routing/ecommerce.list` mixed buyer sites and seller consoles of many platforms into one list. Operators hold accounts on some platforms and not on others, and each account-bearing platform needs a fixed exit while plain buyer sites can follow the default proxy. One list cannot express that difference.

On platforms such as Amazon, eBay and Shopee the buyer site and the seller console share login domains, so the network layer cannot separate them. Temu and Lazada keep the seller console login on separate hostnames.

## Decision

- Source lists are split by platform: `amazon`, `ebay`, `etsy`, `shopee`, `walmart`, `shopify`, `aliexpress`, `temu-seller`, `temu-buyer`, `lazada-seller`, `lazada-buyer`, `tiktok-shop`, `marketplaces`. `src/routing/ecommerce.list` is removed.
- `scripts/build.py` merges them into aggregates that are published like any other list:
  - `ecommerce-account` from the six platforms whose buyer and seller logins share domains;
  - `ecommerce-seller` from `temu-seller` and `lazada-seller`;
  - `ecommerce-buyer` from `temu-buyer`, `lazada-buyer` and `marketplaces`;
  - `ecommerce`, the union of the three plus `tiktok-shop` and `aliexpress`, so the address published since 2026-10-30 keeps working.
- The build fails when the three `ecommerce-*` aggregates share an entry, or when an `ecommerce-account` suffix contains or is contained by an `ecommerce-buyer` suffix. Seller hostnames below a buyer suffix are allowed because the seller list is meant to be evaluated first.
- The build also writes a Surge module, `surge/modules/ecommerce-seller-direct.sgmodule`, with inline `DIRECT` rules for `temu-seller`, `lazada-seller` and `aliexpress`.
- ADR 0002 keeps applying: `ecommerce-seller` and `ecommerce` are evaluated before the consumer TikTok rule set.

## Considered options

- **Keeping one list and letting each client pick hostnames by hand**: the Surge profile of this repository's owner had grown twelve hand-written rules that repeated entries of the list.
- **Putting every platform into the account aggregate**: plain buyer sites would then be forced onto a fixed residential exit and use its bandwidth.
- **A Surge module that defines its own policy groups**: Surge does not allow a module to add policies, and a rule naming a policy missing from the profile is reported as an unknown policy. Inline rules with the built-in `DIRECT` work in any profile.

## Consequences

- A client that routes the three aggregates to different policies must write them in the order account, seller, buyer.
- `aliexpress` and `tiktok-shop` are not part of the three aggregates and are referenced on their own.
- `COMMON_TWO_PART_TLDS` gained the country second-level suffixes used by the new lists (`com.sg`, `co.id`, `co.th`, `com.my`, `com.ph`, `com.vn`, `com.br`); without them `shopee.com.my` would compile to a single exact hostname.
