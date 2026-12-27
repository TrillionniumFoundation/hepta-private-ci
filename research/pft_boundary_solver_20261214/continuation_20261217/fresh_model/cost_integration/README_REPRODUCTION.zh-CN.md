# 如何复算这份成本基线

`build_cost_baseline.py` 是**读取已恢复本地原件的成本复算器**：只读原始证据，核对封存 SHA、候选报告、计数和计时包含关系，在自身目录写入派生成本表。它不是 GitHub/ROG 数据采集器，不会下载、解包、补齐输入或执行模型/数值审计。裸克隆本仓库后直接运行，并不保证已经具备必需的恢复目录。

本说明只解释布局和范围，不改变历史成本、源 pin、门槛或结果。最新状态先读 `COST_INTEGRATION_STATUS.zh-CN.md`；`COST_BASELINE.json` 是原 fit/Newton training 的历史快照，不含后来未知的第一次 calibration 或仍待回执的后续阶段。

## 已发布证据的位置与身份

原证据在私有仓库 `TrillionniumFoundation/hepta-private-ci` 的 `research/pft-psd-moment-sum-20261214-2b6f` 研究分支。以下包位置已经由根代理在固定 commit `9db30443d313e033653bba609f3ca643e65d41d6` 实际回读，不使用会移动的 main 链接。

| 已发布原包 | 本次恢复本地别名 | 范围 | 字节数 |
|---|---|---|---:|
| [original_fit_json_and_audit.tar.gz](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9db30443d313e033653bba609f3ca643e65d41d6/research/pft_boundary_solver_20261214/continuation_20261217/fresh_model/original_fit_recovery/original_fit_json_and_audit.tar.gz) | `original_archive.tar.gz` | 25 个原 fit/source/audit 文件 | 255424 |
| [pft_newton_v2_qualified_training_audit_20261218.tar.gz](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9db30443d313e033653bba609f3ca643e65d41d6/research/pft_boundary_solver_20261214/continuation_20261217/fresh_model/newton_supplement/training_v2/pft_newton_v2_qualified_training_audit_20261218.tar.gz) | `newton_archive.tar.gz` | 62 个 Newton 训练、审计、回执、源码及运输记录文件 | 114713 |

原 fit 包 SHA256 为 `3bb0cb20dc5ce3c55cdfb9bdb2004c2536145a6fb2bd97e6d49fc0348dcb38f0`，Git blob 为 `c914d7c4de4caa03de2069802740da661e21ede7`。Newton 包 SHA256 为 `7731ed5a764a7fb74e65df80b50cd9a9f866b468da7947c58239e8eb6393013e`，Git blob 为 `6c3429b56d1ac2205f2c020f1e91573f959faf6c`。本地包名只是恢复别名，不能据它猜测 Git 路径。

原包未包含全部训练缓存和候选 NPZ。这不妨碍 JSON 成本复算，但不足以离线重跑完整科学数值审计。确认包的完整 SHA 后，按成员路径恢复普通文件；不要将同名新结果替换为原件。

两份额外必需原件**不在 25 文件原 fit 包中**，应从已发布恢复补充证据取得：

| 原件 | 本地恢复位置 | 字节数 | SHA256 |
|---|---|---:|---|
| 原 job 完整 stdout，含外层 fit receipt | `pft-cost-baselines/ORIGINAL_FIT_STDOUT_COMPLETE.jsonl` | 6559 | `de3ef98171f81060ec83e8592d5c8e89658fe9960143ed1a626984227ece49c8` |
| 原 selection 独立审计包装 receipt | `pft-cost-baselines/original_fit_recovery/AUDIT_EXECUTION_RECEIPT.json` | 8595 | `4b4ec37146db22a622deb87de516e754496f95604cc6aa7c2d3e38812c672af3` |

完整 job stdout 和其中 receipt 引用的 child stdout 是不同文件，摘要不能混用。已核对的 confirmation 发布 commit 为 [`f36df8a31fee0aa03b5a69596aef158797d71f45`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f36df8a31fee0aa03b5a69596aef158797d71f45)；后续 unknown/recovery 证据已在上述 `9db3044…` commit 发布。

## 必需的本地目录关系

将下列目录放在同一个恢复根目录内。脚本以自身目录的上一级为根，不依赖 shell 当前目录，也不要求一定沿用 `/workspace/scratch/66c09050769a`。

| 根目录下的位置 | 脚本直接读取的内容 | 恢复方法 |
|---|---|---|
| `pft-cost-integration/` | `build_cost_baseline.py`，也是派生表输出位置 | 保存发布脚本与成本索引；建议在独立复算副本运行 |
| `pft-original-fit-recovery/original_fit/` | `SELECTION_FROZEN.json`、18 个 `B_*.json` / `D_*.json` | 25 文件包按成员路径恢复到 `pft-original-fit-recovery/` |
| `pft-original-fit-recovery/audit/` | `SELECTION_INDEPENDENT_AUDIT.json`、`audit_sealed_selection.py` | 同一 25 文件包，保持原字节 |
| `pft-newton-target/` | `NEWTON_TRAINING_FROZEN.json`、`EXECUTION_RECEIPT.json`、`NEWTON_TRAINING_INDEPENDENT_AUDIT.json`、`QUALIFICATION.json`、9 个 `N_*.json`、四份计时范围源码 | 62 文件包直接恢复到该目录，包中没有额外顶层目录 |
| `pft-v5-sources/` | `natural_fit.py`、`natural_runtime.py` | 从原 v5 冻结七源中按原 SHA 恢复；成本脚本直接读取这两份 |
| `pft-cost-baselines/` | 上述完整 job stdout 和审计包装 receipt | 从已发布恢复补充原件恢复，保持 `original_fit_recovery/` 子目录 |

Newton 四份计时范围源码为 `natural_newton_training.py`、`ce_newton_reference.py`、`run_training_with_receipt.py`、`audit_newton_training.py`；脚本仅读取其字节溯源，不会 import 或执行。

`COST_BASELINE.json` 的 `sources` 列出本次直接读取的 **42 个文件**及全部字节数/SHA256。恢复后应对照这份历史清单，不重格式化 JSON、不修改数值，也不用当前分支同名新源码替换。脚本硬核对八份主要原件 pin，再用原封存的 `report_sha256` 核对全部 27 个候选；计时范围源码也应按历史清单核对版本。

## 执行和输出

输入恢复完整后，使用普通 Python 3 即可。脚本只用标准库，不需要 NumPy、Torch、ROCm 或原训练虚拟环境。将下面 `/path/to/recovered-workspace` 换成上述恢复根目录：

```sh
python3 /path/to/recovered-workspace/pft-cost-integration/build_cost_baseline.py
```

脚本没有网络采集参数或远端入口，不启动训练、校准、最终测试、模型前向或 Git 操作。缺输入、主要 pin 不匹配、候选报告不符或合计不一致时会失败；不能通过删记录或改 pin 让复算通过。

成功时写入 `COST_BASELINE.json`、`COST_BASELINE.csv`、`CANDIDATE_COSTS.csv`、`COST_BASELINE.zh-CN.md`、`PENDING_STAGE_LEDGER.json` 和历史基线 `ARTIFACT_INDEX.json`。再次运行会重写这些派生文件；如需保留既有发布副本的文件元数据，请在独立复制的恢复目录运行。

成本复算成功只表示上述 metadata 与源码字节支持已列计时和数量对账，不等于重新验证模型前向、NPZ 数值、原实验真实性、最终质量或端到端速度。这些证据仍由相应原件和独立科学审计承担。

## Unknown 账与独立刷新

`ORIGINAL_CALIBRATION_ATTEMPT_UNKNOWN_COST.json` 是后续单独增补的历史未知账，来源为 `pft-confirmation-recovery02/ORIGINAL_ATTEMPT_UNCERTAINTY.json`，SHA256 为 `6b471812e557b6e00bd7014fe50d67deaa0cd1ec30dea8363cb57fca93015acf`、Git blob 为 `0602d8d51dfe27aab453215c60ffd1b050f0d420`。它不由 `build_cost_baseline.py` 自动采集或生成；只复算旧基线不能删除 unknown 成本。

理论复审和 `pft-heptatorch-refresh/` 也是独立记录。HeptaTorch 的 `FETCHED_SOURCE_INDEX.json` 提供固定 commit URL、Git blob、SHA256 和字节数；该刷新只读了声明的 13 个文件版本，没有执行它们的编译器、native 程序或测试。

## 关于历史相对链接

历史报告中的 `../pft-original-fit-recovery/...`、`../pft-newton-target/...`、`../pft-cost-baselines/...` 是**当时工作区恢复布局的溯源路径**。归档或 Git 发布改变目录位置后，相对链接不一定可点击或指向原层级；它们不是对裸克隆目录结构的承诺。

定位已发布证据时，应优先使用发布索引、固定 commit/blob、完整 SHA256 和包内成员名，再映射到上面的恢复目录。不要因为历史相对链接打不开而替换、重建或重跑原科学证据。
