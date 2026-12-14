# Doc Review Queue

[English](README.md) · [演示报告](examples/demo/report.md) · [验证记录](VALIDATION.md)

英文安装指南改了命令参数，中文文档随后修了一个标题。还有哪一处需要核对？

Doc Review Queue 记录每篇译文**上次明确核对过的源文**，显示此后源文的差异。单独修改译文不会让这项待办消失。

```text
[REVIEW] quickstart.md: Source changed (translation edited since acknowledgement)
-python widget.py --mode legacy
+python widget.py --mode current
```

当前版本 0.1.0，适合用 Git 人工维护平行 Markdown 目录的项目。需要 Python 3.11 或更新版本。命令在本地运行，只用标准库，无需账号、联网或翻译服务。已有完整翻译流程的团队可以先看[方案比较](docs/RESEARCH.md)。

## 先看演示

在工具源码根目录运行，无需安装。

```sh
python -m doc_review_queue status --config examples/demo/doc-review.toml --diff
python -m doc_review_queue status --config examples/demo/doc-review.toml --format json --check
```

[虚构示例](examples/demo/README.md)有 **5 个文档路径、4 项待办**。第一条命令返回 0，第二条检测到待办，按约定返回 **1**。要试用 `ack`，请复制整个示例目录，保留原始检查点。

## 从本地源码安装

先在**工具源码根目录**创建虚拟环境。Windows PowerShell 可运行以下命令，路径设置仅在当前窗口生效。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
$env:Path = "$PWD\.venv\Scripts;$env:Path"
doc-review-queue --version
```

macOS 或 Linux 可运行以下命令。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
doc-review-queue --version
```

从源码安装可能需要联网下载构建工具。项目尚未在 PyPI 发布，离线安装请使用[自行构建的 wheel](CONTRIBUTING.md)。安装后也能通过同一环境的 `python -m doc_review_queue` 运行。

## 接入第一对文档

在同一终端切换到**自己的文档项目根目录**。以下示例假设有 `docs/en/guide.md` 和 `docs/zh/guide.md` 两份文件。新建 UTF-8 编码的 `doc-review.toml`。

```toml
version = 1
source = "docs/en"
target = "docs/zh"
state = ".doc-review-state.json"
exclude = ["drafts/*"]
```

1. 先运行 `doc-review-queue status --diff`。两份文件都存在、尚无检查点时会显示 `unreviewed`，第一次没有历史差异。阅读这两份文件，按需修订译文。
2. 核对完成后运行 `doc-review-queue ack guide.md`。使用报告里的相对路径，大小写要完全一致。子目录写成 `ack setup/install.mdx`，文件名以短横线开头时用 `ack -- -guide.md`。
3. 运行 `doc-review-queue status --check`。如果只有上述一对文件，待办应为 0。修改源文后再运行 `status --diff`，即可对比新旧源文。即使已经改好译文，仍需明确确认核对结果。

从其他目录运行时，把 `--config 路径/doc-review.toml` 放在 `status` 或 `ack` 之后。配置内路径相对于配置文件所在目录。可以一次列出多篇已核对文档，一篇不符合要求则整批不写入。只有显式执行 `ack` 才会更新检查点。两个命令都不改动文档。

## 读懂队列

| 状态 | 含义 | 是否有源文核对待办 |
| --- | --- | --- |
| `unreviewed` | 两份文档都有，尚无检查点 | 有 |
| `source_changed` | 源文与上次核对的快照不同 | 有 |
| `missing_translation` | 有源文，缺译文 | 有 |
| `orphaned` | 有译文，缺源文 | 有 |
| `source_unchanged` | 源文与检查点一致 | 无 |

**源文未变不代表译文正确或完整。** 有检查点时，`target_edited` 独立记录译文哈希是否变化，已核对的译文被删也算变化。没有检查点时该字段为 false，Markdown 报告显示 N/A。只有 `source_changed` 附带源文差异。

## 管理检查点

- 首次成功确认时创建 `.doc-review-state.json`。文件包含**完整源文快照**、源文和译文哈希、目录映射。检查内容适合公开后，再随配置和文档提交。含有私密内容的状态和报告请留在私有环境。
- 源文删除的内容仍可能保留在旧快照、差异和 Git 历史中。两边都删除时，该路径退出队列，旧检查点仍在。以后复用同一路径会重新用到它。重命名按新旧路径处理。
- 每对语言使用独立的配置和状态文件。状态意外丢失时先从版本库恢复，避免丢掉核对依据。状态损坏或目录映射不符时两个命令都会停止。详见[团队协作与恢复指南](docs/zh/workflow.md)。

## 报告和 CI

```sh
doc-review-queue status --format markdown > translation-review.md
doc-review-queue status --format json --no-diff > translation-review.json
doc-review-queue status --check
```

文本报告需加 `--diff` 才显示源文差异。Markdown 和 JSON 默认附带差异，`--no-diff` 可省略正文片段。将报告保存到文档目录以外，避免下次扫描把报告当成文档。命令重定向时输出 UTF-8，旧版终端可能再次转换编码。

| 退出码 | 含义 |
| --- | --- |
| 0 | 生成报告或确认成功，包括未启用 `--check` 的有待办报告 |
| 1 | 启用 `status --check` 且存在待办 |
| 2 | 参数、配置、状态或文件操作错误 |

建议先仅生成报告，再决定是否让待办阻断 CI。项目自身的双语指南采用只读报告。

## 匹配规则与限制

- 使用 `/` 分隔路径，按大小写完全一致的相对路径配对，只匹配小写后缀 `.md` 和 `.mdx`。源文目录必须存在，译文目录缺失时按空目录处理。
- 两个文档目录均须位于配置目录内，彼此分开且不能嵌套。状态文件位于两棵文档树之外。工具按文本读取文档，不支持文档符号链接、目录符号链接和 Windows 目录联接。
- `exclude` 可选，按 Python `fnmatchcase` 对两边的相对路径区分大小写匹配。`*` 可以匹配 `/`，排除文件不会跳过目录遍历。
- 忽略开头的单个 UTF-8 BOM 以及 CRLF 与 LF 的差别。其他空格、格式和 front matter 改动仍会提示。重复 BOM 或 LF 前重复的 CR 会报错。
- 状态通过原子替换写入，没有跨进程锁。避免同时写入，合并时需要复核。工具不做自动全量确认、自动翻译或译文质量评分。

## 开发与检查

```sh
python -m unittest discover -s tests -v
```

[贡献指南](CONTRIBUTING.md) · [项目简报](docs/PRODUCT_BRIEF.zh-CN.md) · [更新记录](CHANGELOG.md) · [MIT 许可证](LICENSE)
