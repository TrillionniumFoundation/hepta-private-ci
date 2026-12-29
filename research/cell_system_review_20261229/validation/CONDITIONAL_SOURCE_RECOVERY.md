# Conditional NDU：冻结源文件原件恢复观察

## 1. 结论与边界

固定审计提交 `b7a9acca608d2fb1570ec8471cda3a765c05b5a0` 的 conditional `SOURCE_FREEZE.json` 声明 19 份科学源文件，其中 5 份 residual replay 源文件未随该提交发布。现已在该提交 qualification receipt 指向的**同一确切运行目录**找到全部 5 份原件；其 SHA256 均与原 freeze 完全一致。5 份文件已不作字节变换地收集到 root 工作树的原相对路径，尚未 commit 或 push。

本次仅查询一次远端 main，得到 `1f512e1bb72564a37a508e0dd18b3516ef8dc5ef`；该快照也仍缺上述 5 份。因而这是**本地原件恢复完成、远端发布缺件尚待补齐**的观察，不是“当前 main 已补齐”的观察。历史 b7a 缺件结论保持不变。

核验时点：`2026-12-29T10:09:43.856709+00:00`。root 工作树当时 HEAD：`caa241095262e045e09579f432bddcd15f311e22`。完整机器身份记录见 [CONDITIONAL_SOURCE_RECOVERY.json](CONDITIONAL_SOURCE_RECOVERY.json)。

## 2. 唯一原件来源与搜索范围

原件来源由固定 [RUN_RECEIPT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/results_qualification_v1/RUN_RECEIPT.json) 的 `scientific_command --output-dir` 定位：

- receipt workspace 标识：`ca8ebade3ce1`；目录名：`hepta-private-ci`。
- 在该运行目录根下读取相对目录 `experiments/multimodal_output_portfolio/residual_hcsn_replay_20261229/`。
- receipt SHA256：`1c5439f17c4c59f6f4b24eb7fb52cf68b6cfc83adbac213ec35f4894b5394898`。
- conditional freeze SHA256：`09b7548a4f91ec9cb556973c24aaa4bee686862799bf2f4ee0f49c43a75f3ed7`。

确切目录首次读取即找到 5/5 匹配原件，因此没有扩大搜索到其他本机工作区、主机或账号。读取该来源目录的 Git HEAD/status 返回 exit 128，未建立其 Git 提交身份；不猜测原因，不修改 Git 权限或配置。来源证据依靠 receipt 定位及逐文件内容身份。

远端 main 只通过一次 `git ls-remote origin refs/heads/main` 固定为上述提交；对象已在本机，随后仅按该对象读路径树。固定 b7a 和该 main 的目标目录树读取均成功且为空。没有追逐后续 main，也没有从后续提交重构或猜造原件。

## 3. 恢复文件身份

下列文件均位于原相对目录 `experiments/multimodal_output_portfolio/residual_hcsn_replay_20261229/`。每项“预期 SHA256 = 来源 SHA256 = 恢复后 SHA256”，恢复后另逐字节比较来源与目的文件。

| 文件 | 字节 | 行 | SHA256 |
|---|---:|---:|---|
| PRE_RUN_PROTOCOL.json | 2232 | 17 | `64d2a71f5cd7c45635fa335dd68c6b1e19525623c44a4d2341d06b1195c15497` |
| SOURCE_FREEZE.json | 1604 | 49 | `a6d40ac841b86c2446cc3005bb8d06e5b14cbb6d051aa18bfa8f12c96e8bc299` |
| THEORY_ZH.md | 3022 | 32 | `b6258743f200566da5f987b19cffae14129814f418271a3e7ddd3942a755e21c` |
| __init__.py | 80 | 1 | `cccb04e7b6964f6d504134585a75d6b0df45d85ec796c8619e5d7488872cb9c9` |
| replay.py | 11526 | 171 | `bf360bf7de0d5d5c8d2a11f6f7ec9253ffacb877332af03c765077a1fa17f670` |

合计 **18,464 字节、270 行**。目的路径原先全部不存在；使用排他创建收集原字节，未覆盖已有文件，未做换行、编码或格式化变换。Git blob 身份如下，便于发布端构造树并读回：

| 文件 | Git blob SHA1 |
|---|---|
| PRE_RUN_PROTOCOL.json | `9a56bd72bfbf264a765f4ad18957551060b13c04` |
| SOURCE_FREEZE.json | `65b26fb35843180dcb7371f1afac3473251714ea` |
| THEORY_ZH.md | `82390dffe7efe4095528ba7c165e36b66142e4ff` |
| __init__.py | `1ff8d6033b6ba16497a61b09102974d0a9b55df5` |
| replay.py | `558ac1a4356dc06769087e61cf53fa94d8c8c87c` |

这里的 Git blob 值根据原字节计算，不代表本次创建了提交或写入了新的 Git 对象。

## 4. 已闭合与仍未闭合的范围

对原 conditional freeze 的全部 `scientific_sources` 做只读身份核对：

- **b7a 原有 14 个 Git blob + 恢复的 5 个原件 = 19/19 声明 SHA256 匹配。** 此项只闭合该清单所列直接源文件身份，不扩大为所有传递依赖、环境或结果资格。
- root 当前工作树只具有恢复的这 5 个文件；另外 14 个原有文件没有检出到该工作树。本次没有为此扩大恢复范围。因此没有声称此工作树当前可以直接启动 qualification/comparison。
- 最小发布动作是在已经包含原有 14 个文件的树上，加入上述 5 个精确原件。保留 conditional freeze、preflight、既有 qualification 日志/结果和历史审计的字节。
- 本次没有执行 `qualify`、`compare`、`replay` 或任何训练/科学实验。19/19 是文件身份观察，不是新执行通过结果；也不改变固定 b7a 中 comparison 未执行的结论。
- 没有修复或试跑 standalone `target_total` 的 tiny-alpha 数值域，没有改源公式或门限。

原 replay freeze 内的 `executed: false` 等字段按原件保留，不为了表述此次文件恢复而改动科学执行声明。发布缺件补齐与新科学执行是不同事件。

## 5. 原审计文件冻结

本次恢复前后下列两文件哈希相同，原报告及身份记录不回写：

| 文件 | 字节 | SHA256 |
|---|---:|---|
| CONDITIONAL_CONTROL_INCREMENT.md | 20841 | `10b19321eb3f684eaf297359912fa0bc0dd5cde94c588b38ab851bb20001ac32` |
| CONDITIONAL_CONTROL_IDENTITY.json | 15472 | `2b4c9394b4b74f1d3aaf8311aee08705e594f963bfa6fd8daa0745d617b3ca74` |

本次新增交付为 5 份原件与本观察的 Markdown/JSON 两份记录；没有 commit、push、freeze 修改或 preflight 删除。
