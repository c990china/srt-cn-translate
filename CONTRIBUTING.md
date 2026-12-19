# 贡献指南 / Contributing

感谢你愿意改进 srt-cn-translate。这个项目很小——一个模块、四个子命令、零第三方依赖——所以流程也尽量简单。

Thank you for improving srt-cn-translate. It is a small project (one module, four subcommands, no third-party dependencies), so the process is deliberately simple.

## 提问或报问题 / Questions and bugs

- 使用问题、缺陷：请[提 issue](https://github.com/c990china/srt-cn-translate/issues/new/choose)，按模板填写。**带复现命令和最小样例的问题会被优先处理。**
- Questions and bugs: please [open an issue](https://github.com/c990china/srt-cn-translate/issues/new/choose) using a template. Reports with a command and a minimal sample get handled first.

## 本地开发 / Local development

需要 Python 3.9+。

```bash
git clone https://github.com/c990china/srt-cn-translate.git
cd srt-cn-translate
python -m venv .venv && .venv/Scripts/activate      # macOS / Linux: source .venv/bin/activate
pip install -e ".[dev]"

pytest                                   # 测试
ruff check src scripts tests             # 静态检查（只查语法错误和未使用/未定义的名字）
```

Windows 上如果终端是 GBK 编码，测试输出里的中文可能显示成乱码，不影响结果；需要时可设 `PYTHONUTF8=1`。

## 几条约定 / Conventions

1. **零第三方依赖**：运行时只用标准库。确实需要新依赖时，请先开 issue 说明理由。
   Runtime code stays stdlib-only. If a dependency seems necessary, open an issue first.
2. **校验必须独立**：`verify` 独立读盘、独立解析，不借用组装阶段的中间变量——这是本项目的核心设计，改动时请保持。
   `verify` must keep reading and parsing the files on disk by itself; never let it self-certify from in-memory state.
3. **保持三种调用方式等价**：`srt-cn-translate …`、`python -m srt_cn_translate …`、`python scripts/srt_tools.py …`。
   All three invocation styles must stay equivalent.
4. **更新日志只追加**：行为有变化就在 `docs/更新日志.md` 追加一条，写清改了什么、为什么、是否出错。
   Append to `docs/更新日志.md`; never rewrite earlier entries.
5. **提交信息**：`feat:` / `fix:` / `docs:` / `test:` / `chore:` 开头，中英文均可。
   Prefix commits with `feat:` / `fix:` / `docs:` / `test:` / `chore:`.

## 提 PR / Pull requests

- 从 `main` 切分支，改动尽量聚焦在一件事上；模板里的自测项请如实勾选。
  Branch from `main` and keep each PR focused; tick the checklist honestly.
- 使用 AI 辅助写的贡献是欢迎的，但请确保你自己理解并能解释全部改动。
  AI-assisted contributions are welcome, as long as you understand and can explain every line you submit.

## 项目结构 / Layout

```
src/srt_cn_translate/srt_tools.py   全部实现：解析、对齐、组装、校验、命令行
scripts/srt_tools.py                零安装兼容入口（克隆即用）
tests/                              pytest：纯函数单测 + 四个子命令端到端
docs/更新日志.md                     更新日志
SKILL.md                            给 AI 助手用的流程说明（口径、步骤、坑）
```
