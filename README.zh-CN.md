<div align="center">

# GlyphRoute

**让每个真实文案字符先走一遍字体回退链，别等用户看见 □ 才发现缺字。**

[English](README.md) · [在线示例报告](https://kanadek.github.io/glyphroute/) · [规则说明](docs/rule-reference.md) · [故障修复](docs/troubleshooting.md)

![GlyphRoute 将真实本地化文案依次映射到主字体和回退字体，并输出终端、HTML、JSON、SARIF 与字体子集。](docs/assets/hero.svg)

</div>

字体文件能正常打开，不代表产品不会出现以下问题：

- 真实文案中的某个字符不属于任何已配置字体；
- `cmap` 显示“有字”，但实际字形没有可绘制轮廓；
- 某种语言大量落入非预期回退字体，风格和尺寸突然变化；
- 名义上的“备用字体”承担了大部分文本，却一直没人发现。

GlyphRoute 不做抽象 Unicode 字符表展示，而是扫描项目真正使用的文案，按照应用中的字体顺序逐字符路由，并把结果变成可复现的 CI 门禁。

## v0.1.0 已实现的真实功能

- 解析 JSON/ARB、TOML、CSV/TSV、PO/POT、`.properties`、`.strings`、YAML、Markdown 和纯 UTF-8 文本。
- 支持 NFC/NFD/NFKC/NFKD 规范化；正确区分连接符、变体选择符、双向控制符等默认无独立字形字符。
- 按真实顺序检查 TTF、OTF、WOFF、WOFF2、TTC、OTC 的 OpenType `cmap`。
- 检查可见字符是否映射到“空轮廓”，不是只判断 codepoint 是否存在。
- 同时输出终端、单文件 HTML、稳定 JSON、SARIF 2.1.0。
- 可按缺字、空字形和“回退字符出现次数占比”阻断 CI。
- 可按每个字体实际承担的字符生成 TTF/WOFF/WOFF2 子集、`unicode-range` CSS 与 SHA-256 清单。
- 包含 GitHub Action、自动生成的干净/损坏样例、48 项以上测试、Pages 和 Release 流程。

整个过程不需要服务器、账号、API Key、大模型、遥测，也不会把文案上传到 GlyphRoute。

## 快速开始

需要 Python 3.11+：

```bash
git clone https://github.com/KanadeK/glyphroute.git
cd glyphroute
python -m venv .venv
source .venv/bin/activate  # Windows：.venv\Scripts\activate
python -m pip install -e .
glyphroute init
```

按游戏或应用实际回退顺序修改 `glyphroute.toml`：

```toml
version = 1

[scan]
sources = ["locales/**/*.json"]
normalization = "NFC"
include_keys = false

[policy]
fail_on = "missing-or-blank"
max_fallback_percent = 35

[[fonts]]
path = "fonts/Primary.ttf"
label = "主字体"

[[fonts]]
path = "fonts/Fallback-CJK.otf"
label = "中日韩回退"
```

执行检查：

```bash
glyphroute scan \
  --config glyphroute.toml \
  --json artifacts/glyphroute.json \
  --html artifacts/glyphroute.html \
  --sarif artifacts/glyphroute.sarif
```

退出码：`0` 表示规则通过；`1` 表示发现真实覆盖问题；`2` 表示配置、输入或运行环境错误。

## 仓库自带双向验收

```bash
python scripts/generate_demo_assets.py

# 必须通过：拉丁主字体 → 中文回退 → 符号回退
glyphroute scan --config examples/glyphroute.toml

# 必须返回 1：🧭 完全缺失；☠ 存在 cmap 映射但轮廓为空
glyphroute scan --config examples/glyphroute-risk.toml
```

这几份极小字体由项目脚本原创生成，只用于测试，不是可用于产品的正式字体。

## 字体精简

```bash
python -m pip install -e ".[woff]"
glyphroute subset \
  --config glyphroute.toml \
  --flavor woff2 \
  --output-dir dist/fonts \
  --css dist/fonts/fonts.css
```

每个输出字体只保留实际路由到它的字符，并生成 `glyphroute-subsets.json`。注意：字体精简不会改变原字体许可证，使用前仍需核对修改与再分发权限。

## GitHub Actions

```yaml
- uses: actions/checkout@v7
- uses: KanadeK/glyphroute@v0.1.0
  with:
    config: glyphroute.toml
    sarif: glyphroute.sarif
```

完整的 SARIF 上传示例见 [英文 README](README.md#github-actions)。

## 不是空壳

完整验收命令：

```bash
python -m pip install -e ".[dev,woff]"
python scripts/check.py
```

它会执行格式检查、Lint、严格类型检查、样例再生成、48 项以上测试与分支覆盖率、正常/故障 CLI 双向验收、字体子集、wheel/sdist 打包和包元数据核验。失败后按 [故障修复手册](docs/troubleshooting.md) 先复跑失败项，再跑完整验收。

## 边界

- 当前判断基于 Unicode scalar 与 OpenType `cmap`，不宣称能够验证复杂文本塑形、连字、附标定位或各操作系统的最终渲染。
- “空轮廓”提示需要人工复核彩色位图或 SVG 字体边缘情况。
- 报告只保留字符、次数和相对位置，不保存整段文案、绝对项目路径或字体二进制。
- 不可信字体属于不可信输入，应在隔离环境中检查。

更多信息：[架构](docs/architecture.md) · [输入格式](docs/input-formats.md) · [路线图](docs/roadmap.md) · [贡献指南](CONTRIBUTING.md) · [安全政策](SECURITY.md)。

## License

GlyphRoute 代码与脚本生成的示例字体使用 [MIT License](LICENSE)；用户自己的字体继续受原许可证约束。
