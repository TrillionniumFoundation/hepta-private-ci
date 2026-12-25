# 本轮最终代码格式门回执

**已在 `desktop` 的隔离 sparse checkout 中实际执行两次原仓库 `just fmt`，两个命令均退出 0。** 首批覆盖五个目录的 21 个 Python 文件；后补 `contact_oscillator/` 的 3 个文件单独执行增量格式门，没有重复首批快照。完整结构化回执、命令输出、控制器终态、每个输入及输出文件的 SHA-256 均保存在 [FINAL_FORMAT.json](FINAL_FORMAT.json)。

两次执行都有经仓库 `changed_paths()` 实际确认的非空变更清单，但 `selected_formatter_groups=[]`、`selected_formatter_commands=[]`。原始输出均为：

```text
No changed files need formatting. Use --all for a full repository check.
```

原因是当前默认格式配方的 Python 路径选择仅覆盖 `sdk/python/`、`scripts/`、`.github/`，没有选择本轮 `research/` 下的脚本。本记录证明实际执行了要求的格式入口，**不表示这些 Python 文件已被格式化，也不表示全仓 CI 通过**。[冻结格式选择源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b2c9d384a75dda5609b3a30f698412ed85ebc8f9/scripts/format.py)与两次实际执行的源码身份一致。

## 覆盖快照

| 目录 | Python 文件数 | 范围 |
| --- | ---: | --- |
| `guarded_clock/` | 5 | 当前实现、证明、验证、测试与绘图 |
| `observability/` | 1 | 符号恒等式和实际算子检查 |
| `oscillator/` | 11 | 当前 6 个源码，另含初始失败证据中的 5 个源码留档 |
| `event_sensitivity/` | 1 | 冻结事件灵敏度验证 |
| `integral_identification/` | 3 | 含后补的独立数据复算脚本 |
| `contact_oscillator/` | 3 | 后补的模型、证明与验证源码 |
| **合计** | **24** | **19 个当前源码、5 个历史失败留档，共 134,927 字节** |

清单包含最终冻结的 `oscillator/plot.py` 和 `integral_identification/independent_recompute.py`。历史失败源码也按原字节纳入身份绑定，没有作为通过测试的当前版本报告。

## 实际执行与身份

复用[前次格式审查](renewal/cloud_and_format_evidence.json)的隔离流程：从现有本地对象库执行 `git clone --shared --no-checkout --local`，设置有限 sparse 路径，在临时 checkout 中写入本轮实际源码字节并 stage，然后从 `codex-rs/` 执行原始 `just fmt`。实际 `just` 版本为 1.51.0。

| 批次 | 非空变更路径数 | durable job ID | `just fmt` 退出码 |
| --- | ---: | --- | ---: |
| 首批五目录 | 21 | `1a2782f050a-10ced-1c8f2` | 0 |
| `contact_oscillator` 增量 | 3 | `1a27835485e-10ced-1c93b` | 0 |

两次临时 checkout 的基底均为 `96d83e44e3336090e0fd050609bc7080cecb50c0`。这是已有对象库中的格式执行基底；本轮研究源码来自单独绑定 SHA-256 的实际输入，不能把该基底写成本轮研究分支的 HEAD。以下三个配方文件在执行前后均保持相同身份，并与已核对的研究参考 `b2c9d384a75dda5609b3a30f698412ed85ebc8f9` 一致：

| 配方文件 | Git blob SHA-1 |
| --- | --- |
| `justfile` | `a215a76cf407ace9715bca39c20497014e7dd4dc` |
| `scripts/format.py` | `4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb` |
| `scripts/just-shell.py` | `bb2db6ebc4312a301ee39d2793fde16289d046d8` |

首次启动请求因执行文件写为非绝对路径 `python3` 被工具以 `INVALID_ARGUMENT` 拒绝；改用 `/usr/bin/python3` 后才创建首批执行任务。该拒绝保留在 JSON 中，不计为已执行的格式命令。增量任务的一次日志读取出现传输响应问题，随后读取同一已完成任务取得完整日志，没有重启任务。

## 完整性与范围

两份 durable 终态均为 `succeeded`、`output_complete=true`、`output_durable=true`。执行后的 24 个源码 SHA-256 与输入一致，三个配方文件的字节也未改变；交付前再次核对当前六目录，文件清单及全部源码身份仍相同。两次仅清理各自由 `tempfile.mkdtemp` 创建、具有专用前缀且经父目录与非符号链接断言检查的临时目录，回执均记录清理完成。

本格式门没有网络拉取、云认证扫描或科学实验重跑，也没有运行全仓 CI。证据保留了全部命令、stdout/stderr、文件身份和清理字段；公开版本仅把工作机 home、本地来源仓库、临时根目录与 SSH 路由名称替换为标明含义的占位符。原始控制器 stdout 的 SHA-256 在替换前计算，分别为：

- 首批：`f28bade6e91b4b16036315edf6360af16d7660fe1480f7e76df35128412b83b5`。
- 增量：`a797092f8fd272c67cbca8c206206a0c060dcd3e67911a31029736b6c4076e75`。
