# homelab-rules

家庭实验室（Homelab）统一路由分流与网络过滤规则集，支持 **Mihomo (Clash.Meta)**、**sing-box** 与 **Surge**。

源规则集中维护在 `src/`，通过 CI 自动清洗、去重、排序并转换为各客户端专用的文本与二进制规则集格式，发布至 `release` 分支，配合 jsDelivr CDN 免翻墙极速分发。

---

## 目录结构

```text
.
├── src/                          # 规则源文件（按分类维护）
│   ├── sniffer/                  # SNI 嗅探规则
│   │   ├── force-domain.list     # 强制嗅探名单（流媒体、特定平台）
│   │   └── skip-domain.list      # 嗅探绕过名单（米家 IoT、厂商推送、远程控制、国内媒体 CDN）
│   ├── dns/                      # DNS 解析规则
│   │   └── fakeip-filter.list    # Fake-IP 过滤名单（NTP、内网、穿透控制等排除域名）
│   ├── processes/                # 跨平台桌面进程规则清单
│   │   └── apps.yaml             # macOS、Windows、Linux 远程控制、指纹浏览器与 AI 进程清单
│   └── routing/                  # 路由分流规则
│       ├── cloud-console.list    # 云厂商控制台（AWS / Cloudflare 控制台与 API）
│       ├── remote-control.list   # 远程桌面与控制服务（Tailscale, ToDesk, 向日葵, GameViewer 等）
│       ├── offshore-finance.list # 离岸金融（Wise, OCBC, iFast, HSBC Expat 等全球离岸与数字银行）
│       ├── us-finance.list       # 美国金融（Chase, BoA, Citi, Capital One, Schwab, Fidelity 等美国本土金融）
│       ├── amazon.list, ebay.list, etsy.list, shopee.list, walmart.list, shopify.list, aliexpress.list
│       │                         # 跨境电商平台，每个平台一个文件
│       ├── temu-seller.list, lazada-seller.list
│       │                         # 卖家后台的登录域名，和买家站分开
│       ├── temu-buyer.list, lazada-buyer.list, marketplaces.list
│       │                         # 买家站点
│       ├── tiktok-shop.list      # TikTok Shop 与跨境卖家后台
│       ├── ads-allow-meta.list, ads-allow-tiktok.list, ads-allow-google.list, ads-allow-attribution.list
│       │                         # 按平台拆分的海外广告投放与归因放行名单（保留 ads-allow 聚合兼容）
│       ├── ads-allow-cn.list     # 国内广告投放后台（腾讯广告、巨量引擎）
│       ├── landing-override.list # 强制住宅/落地出站名单
│       └── direct-override.list  # 强制直连出站名单（含国内 AI API 与需直连的重叠域名）
├── scripts/
│   ├── build.py                  # 多格式转换与编译脚本
│   └── fetch_metacubex.py        # 拉取并转换 MetaCubeX 上游名单为 Surge DOMAIN-SET / IP RULE-SET
├── dist/                         # 导出产物（发布至 release 分支）
│   ├── surge/                    # Surge 格式 (.list)、always-real-ip.txt、module (.sgmodule) 与 meta-ip/
│   ├── surge-domainset/          # Surge DOMAIN-SET 格式（自有名单与 CI 转换的 meta/ 上游名单）
│   ├── text/                     # Mihomo 纯文本格式 (.list)
│   ├── singbox/                  # sing-box 源码格式 (.json)
│   ├── mrs/                      # Mihomo 规则集二进制 (.mrs)
│   ├── srs/                      # sing-box 规则集二进制 (.srs)
│   └── processes/                # 经校验的 apps.yaml 清单副本
├── templates/
│   └── mihomo/                   # Mihomo 配置模板（gateway.yaml、desktop.yaml、config.yaml）
└── .github/workflows/
    ├── build.yml                 # GitHub Actions 自动构建与发布流水线
    └── daily-metacubex.yml       # 每日定时同步 MetaCubeX 上游名单至 release 分支
```

---

## 客户端配置示例（jsDelivr CDN）

发布产物镜像基准路径为：
`https://fastly.jsdelivr.net/gh/marimario-labs/homelab-rules@release/<format>/<category>/<name>.<ext>`

### 1. Mihomo (Clash.Meta)

#### 推荐方式：MRS 二进制规则集（`format: mrs`）
```yaml
rule-providers:
  fakeip-filter:
    type: http
    behavior: domain
    format: mrs
    path: ./rules/fakeip-filter.mrs
    url: "https://fastly.jsdelivr.net/gh/marimario-labs/homelab-rules@release/mrs/dns/fakeip-filter.mrs"
    interval: 86400

  remote-control:
    type: http
    behavior: domain
    format: mrs
    path: ./rules/remote-control.mrs
    url: "https://fastly.jsdelivr.net/gh/marimario-labs/homelab-rules@release/mrs/routing/remote-control.mrs"
    interval: 86400

rules:
  - RULE-SET,remote-control,DIRECT
```

#### 纯文本规则集（`format: text`）
```yaml
rule-providers:
  force-domain:
    type: http
    behavior: domain
    format: text
    path: ./rules/force-domain.list
    url: "https://fastly.jsdelivr.net/gh/marimario-labs/homelab-rules@release/text/sniffer/force-domain.list"
    interval: 86400
```

---

### 2. sing-box

#### 推荐方式：SRS 二进制规则集（`format: binary`）
```json
{
  "route": {
    "rule_set": [
      {
        "tag": "remote-control",
        "type": "remote",
        "format": "binary",
        "url": "https://fastly.jsdelivr.net/gh/marimario-labs/homelab-rules@release/srs/routing/remote-control.srs",
        "download_detour": "direct"
      },
      {
        "tag": "cloud-console",
        "type": "remote",
        "format": "binary",
        "url": "https://fastly.jsdelivr.net/gh/marimario-labs/homelab-rules@release/srs/routing/cloud-console.srs",
        "download_detour": "direct"
      }
    ],
    "rules": [
      {
        "rule_set": "remote-control",
        "outbound": "direct"
      }
    ]
  }
}
```

#### JSON 源码规则集（`format: source`）
```json
{
  "route": {
    "rule_set": [
      {
        "tag": "cloud-console",
        "type": "remote",
        "format": "source",
        "url": "https://fastly.jsdelivr.net/gh/marimario-labs/homelab-rules@release/singbox/routing/cloud-console.json",
        "download_detour": "direct"
      }
    ]
  }
}
```

---

### 3. Surge

在 Surge 配置文件中的 `[Rule]` 区块引用：

```ini
[Rule]
# 纯域名规则优先使用前缀树索引的 DOMAIN-SET
DOMAIN-SET,https://fastly.jsdelivr.net/gh/marimario-labs/homelab-rules@release/surge-domainset/routing/direct-override.list,DIRECT
DOMAIN-SET,https://fastly.jsdelivr.net/gh/marimario-labs/homelab-rules@release/surge-domainset/routing/ads-allow-google.list,PROXY
# 兼容 RULE-SET 格式（含 CIDR 或通配符的规则需使用 RULE-SET）
RULE-SET,https://fastly.jsdelivr.net/gh/marimario-labs/homelab-rules@release/surge/routing/remote-control.list,DIRECT
# MetaCubeX 上游转换名单
DOMAIN-SET,https://fastly.jsdelivr.net/gh/marimario-labs/homelab-rules@release/surge-domainset/meta/cn.list,DIRECT
RULE-SET,https://fastly.jsdelivr.net/gh/marimario-labs/homelab-rules@release/surge/meta-ip/google.list,PROXY,no-resolve
```

#### 卖家后台直连 module

只用自己的机场 profile 的 Surge 用户可以安装 module，Temu、Lazada 的卖家后台和速卖通使用 DIRECT，规则插在规则列表最前面，其余流量不变。module 由 `temu-seller`、`lazada-seller`、`aliexpress` 生成，规则只用内置策略 DIRECT：

```text
surge:///install-module?url=https%3A%2F%2Ffastly.jsdelivr.net%2Fgh%2Fmarimario-labs%2Fhomelab-rules%40release%2Fsurge%2Fmodules%2Fecommerce-seller-direct.sgmodule
```

module 的启用状态不会在设备之间同步，每台设备要各装一次。

---

## 跨境电商名单的拆分与聚合

跨境电商的源文件按平台拆分，`scripts/build.py` 再把它们合并成四个聚合名单，聚合名单和其他名单一样发布到 `release` 分支：

| 聚合名单 | 由哪些源文件合并 | 用途 |
|---|---|---|
| `ecommerce-account` | amazon, ebay, etsy, shopee, walmart, shopify | 有账号的平台。买家站和卖家后台共用登录域名，网络层分不开，整个平台指向同一个出口 |
| `ecommerce-seller` | temu-seller, lazada-seller | 登录域名和买家站分开的卖家后台 |
| `ecommerce-buyer` | temu-buyer, lazada-buyer, marketplaces | 买家站点 |
| `ecommerce` | 上面三个聚合名单的全部源文件，加 tiktok-shop 和 aliexpress | 2026-10-30 起发布的地址，内容保持可用 |

- `ecommerce-account`、`ecommerce-seller`、`ecommerce-buyer` 互不重复，构建时发现同一个条目出现在两个聚合名单里，或者 `ecommerce-account` 的域名和 `ecommerce-buyer` 的域名有包含关系，构建会失败并报出条目。
- 三个聚合名单指向不同的策略时，按 account、seller、buyer 的顺序写规则。`seller.temu.com` 和 `login.lazada.com` 同时落在买家名单的 `temu.com`、`lazada.com` 之下，卖家名单必须排在买家名单前面。
- `aliexpress` 和 `tiktok-shop` 不在前三个聚合名单里，需要时单独引用。

---

## Mihomo 配置模板

`templates/mihomo/` 是给只用自己机场订阅的 Mihomo 用户准备的整份配置，策略组和规则的顺序与上面推荐的顺序一致，分为三个文件：

| 文件 | 内容 |
|---|---|
| `gateway.yaml` | 在路由器上运行时放在配置开头的部分：监听 7890 端口，允许局域网设备连接，开启 TUN，关闭进程匹配 |
| `desktop.yaml` | 在电脑上运行时放在配置开头的部分：监听 7890 端口，只允许本机连接，不开启 TUN，按进程名匹配规则 |
| `config.yaml` | 两种运行方式共用的部分：DNS、嗅探、机场订阅、策略组和规则 |

模板里有五个占位符，渲染时由使用者的参数替换：

| 占位符 | 含义 |
|---|---|
| `{{SUBSCRIPTION_URL}}` | 机场订阅链接。内容可以是带 `proxies:` 的 YAML，也可以是 v2ray 或 xray 格式的分享链接 |
| `{{CONTROLLER_SECRET}}` | 控制 API 的口令 |
| `{{DNS_LISTEN}}` | DNS 的监听地址，路由器上是 `[::]:1053`，电脑上留空 |
| `{{RESIDENTIAL_FILTER}}` | 筛选住宅代理节点的正则表达式，决定 `🏪 海外平台` 的成员 |
| `{{RESIDENTIAL_US_FILTER}}` | 筛选美国住宅代理节点的正则表达式，决定 `🗽 美国金融` 的成员 |

生成一份配置的步骤：

1. 新建一个参数文件，字段如下面的例子。`residential_filter` 和 `us_filter` 可以省略，省略时按节点名里的 `家宽`、`住宅`、`ISP`、`Residential`、`Static` 等字样筛选。
2. 把 `gateway.yaml`（路由器）或 `desktop.yaml`（电脑）和 `config.yaml` 按这个顺序拼接成一个文件。
3. 用参数值替换文件里的占位符。
4. 运行 `mihomo -t -f <生成的文件>` 检查语法。

```json
{
  "target": "desktop",
  "subscription_url": "https://example.com/subscribe/REPLACE-ME",
  "controller_secret": "REPLACE-ME"
}
```

```bash
cat templates/mihomo/desktop.yaml templates/mihomo/config.yaml > mihomo.yaml
mihomo -t -f mihomo.yaml
```

使用时要注意：

- 订阅链接和控制 API 的口令是秘密，生成后的配置不要公开。
- `🏪 海外平台`、`🗽 美国金融` 和各地区组是手动选择的组，默认选中第一个匹配到的节点。机场里没有匹配的节点时，组里只有 REJECT，对应的站点会连不上，这是有意的：有账号的站点不应该换到普通节点上。
- 规则集从 `fastly.jsdelivr.net` 下载，下载连接固定使用 DIRECT。启动时规则集还没有载入，下载连接如果按规则匹配，会按最后一条规则处理，交给 `🐟 漏网之鱼`。
- 广告拦截使用 MetaCubeX 的 `category-ads-all`。skk 的名单没有 Mihomo 可以直接引用的格式，所以这里的拦截范围和 Surge 配置里的不同。
- DNS 上游都写成 IP，并且写了 `proxy-server-nameserver`。luci-app-nikki 的设置里可以打开 `respect-rules`，打开以后 DNS 查询也按规则匹配：域名写法的 `doh.pub` 会被 `doh_domain` 规则拒绝，没有 `proxy-server-nameserver` 时 Mihomo 不接受整份配置。
- PayPal 的网站会拒绝一部分机场的住宅节点。2026-12-06 测试时，所用机场的四个住宅节点都连不上 `www.paypal.com`，DIRECT 可以。`💳 贝宝支付` 默认用 `🏪 海外平台`，要先确认选中的节点能打开 PayPal。
- `gateway.yaml` 里 TUN 的 `auto-route`、`auto-redirect`、`auto-detect-interface` 都是 `false`，转发规则由 luci-app-nikki 设置。
- `python3 scripts/build.py` 会检查模板引用的规则集都在构建产物的范围内，引用了不存在的规则集时构建失败。

验证情况（2026-12-06）：`desktop` 和 `gateway` 的渲染结果都通过 `mihomo -t`。`desktop` 在 macOS 上用 Mihomo v1.19.34 运行过一次，24 个规则集全部载入，16 个测试请求都命中预期的规则和策略。`gateway` 在 PVE 上的 ImmortalWrt 25.12.2 虚拟机里由 luci-app-nikki 启动过（Mihomo `alpha-ac017cd`，`respect-rules` 打开，luci-app-nikki 的 mixin 文件关闭）：24 个规则集全部载入，路由器自己发出的 16 个请求和另一台设备经代理端口发出的 16 个请求都命中预期的规则和策略，DNS 监听端口对局域网设备返回 fake-ip，默认组的出口在 HK。没有验证的两项：局域网设备把这台路由器当网关时的透明转发；mixin 文件和模板同时启用。第一次启动时 Mihomo 因为缺少 `proxy-server-nameserver` 拒绝了配置，模板因此加上了这一项。

---

## 规则链推荐优先级顺序（Rule Precedence）

在各客户端（Mihomo、sing-box、Surge）配置完整分流规则时，各规则集推荐按以下顺序前置生效：

```text
1. direct-override       -> DIRECT                # 强制直连例外
2. landing-override      -> 住宅/固定落地          # 强制住宅/专用落地例外
3. ads-allow             -> 代理 / 白名单放行      # 必须置于通用 AdBlock (category-ads-all/REJECT) 之前
   ads-allow-cn           -> DIRECT                # 同上，国内广告投放后台
4. (广告拦截规则)        -> REJECT                # 可选：通用广告拦截
5. remote-control        -> DIRECT / 专线          # 远程桌面与运维穿透
6. cloud-console         -> 稳定代理              # 云厂商控制台（置于通用 CDN/S3 规则之前）
7. us-finance            -> 🇺🇸 美国落地           # 美国银行与券商（强风控，禁 urltest）
8. offshore-finance      -> 🇸🇬 狮城/欧洲落地      # 离岸与多币种金融
9. ecommerce-account     -> 固定出口              # 有账号的电商平台，整个平台保持同一个出口
   ecommerce-seller       -> 住宅/专用落地或 DIRECT # 跨境电商卖家后台（必须置于通用 geosite-tiktok 之前）
   ecommerce-buyer        -> 代理                  # 买家站点，排在上面两个之后
10. (通用业务组)         -> 各对应策略组          # TikTok (消费端), Meta, Google, YouTube, Netflix 等
11. geosite-cn           -> DIRECT                # 国内域名直连
12. geoip-cn             -> DIRECT                # 国内 IP 直连
13. (兜底规则/FINAL)     -> 🚀 默认代理 / 漏网之鱼
```

---

## 规则编写规范（Rule Syntax）

源文件集中在 `src/` 目录下，每行一条规则，语法规则由 `scripts/build.py` 自动化处理：

1. **根域名（Apex Domain）**：
   直接书写域名（如 `amazon.com`、`wise.com`）。构建脚本自动将其识别为根域名，并在各客户端编译为全子域匹配（Surge `DOMAIN-SUFFIX`、Mihomo `+.amazon.com`、sing-box `domain_suffix`）。
2. **精确子域名（Full Host）**：
   直接书写二级或多级域名（如 `console.aws.amazon.com`、`ads.google.com`）。构建脚本自动识别为非 Apex 域名，编译为完整主机名精确匹配（Surge `DOMAIN`、sing-box `domain`）。
3. **指定子域名及其下属所有子域**：
   使用 `+.` 前缀（如 `+.expat.hsbc.com`、`+.seller.tiktok.com`）。编译为该子域名及其所有更深层子域名的匹配，避免意外匹配顶级根域。
4. **IP 网段（CIDR）**：
   直接书写 IPv4 或 IPv6 CIDR（如 `192.168.1.0/24`、`10.0.0.0/8`），自动识别为 `IP-CIDR` 规则。

---

## 本地构建

无需任何额外依赖，只需 Python 3.8+ 即可生成 Surge、Mihomo Text 与 sing-box JSON：

```bash
python3 scripts/build.py
```

若本地 PATH 中安装了 `mihomo` 和 `sing-box` 二进制，脚本将自动编译生成 `.mrs` 和 `.srs` 二进制产物。若缺失上述命令，构建脚本会自动跳过二进制阶段并输出提示，不会中断。

---

## CI / CD 流程

每次向 `main` 分支提交、`PR` 合并或由每日定时任务（`daily-metacubex.yml`）触发时，GitHub Actions 工作流将执行：
1. 自动拉取最新 `mihomo` 与 `sing-box` Linux 二进制。
2. 运行 `scripts/build.py` 完整编译自有名单（含 `dist/surge-domainset/`、`always-real-ip.txt` 与 `apps.yaml` 校验）。
3. 运行 `scripts/fetch_metacubex.py` 拉取 MetaCubeX `meta-rules-dat` 所需名单，转换为 Surge `DOMAIN-SET` 与 IP `RULE-SET`（不包含任何 AGPL-3.0 外部衍生文件）。
4. 将编译好的 `dist/` 产物推送至 `release` 分支，并刷新 jsDelivr 缓存。

每次 push 到 `main` 都会完整构建并发布。这个工作流不接入 `marimario-labs/ci-shared` 的 tree-reuse 门禁：构建产物就是 `release` 分支的内容，合并 PR 时如果跳过构建，`release` 分支就不会更新。
