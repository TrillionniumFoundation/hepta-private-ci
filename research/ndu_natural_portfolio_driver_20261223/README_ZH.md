# 原三臂完整原件到固定生成器 portfolio 求解

本目录只增加已封存原件的后处理入口，不改生成器、训练流程、原 `b86` 独立 reader、`59df` posterior driver、`a237` 后验构造器或 `6f921` 求解器。源码冻结及本目录首次合成资格通过后，实际原件执行仍需单独给出具体输入和进程准入。

## 1. 每臂独立执行，固定五张训练图

每次进程只接收 `plain`、`phase_fixed`、`phase_trainable` 中一个原始 arm。输入描述文件必须整体外部 SHA 绑定，包含完整原科学 ZIP、已通过的原 `b86` 审计、完整 `59df` 输出目录、该目录原 manifest/terminal/result 三份字节身份，以及原执行回执和完整 stdout/stderr。

先运行完整原 `59df` gate，覆盖原七个 batch、56 棵原树及 4,088 个终端投影。随后重新绑定科学 ZIP 的全部成员清单、原 `b86` 来源以及五个完整 checkpoint 字节，最后只处理以下五个训练 prefix：

| 固定序号 | 原 prefix | checkpoint |
|---|---|---|
| 0 | `train_initial` | 初值 |
| 1 | `round_01/actual` | 原提案 1 |
| 2 | `round_02/actual` | 原提案 2 |
| 3 | `round_03/actual` | 原提案 3 |
| 4 | `round_04/actual` | 原提案 4 |

被原训练门拒绝的提案仍然保留。不能用最终 accepted checkpoint 替换其中任意一图。`eval_initial`、`eval_final` 只属于完整原件准入和首尾完整性检查，不构造其 solver model，也不优化其策略。每图两种固定请求，因此每臂五图、十份结果；只有三个独立进程都完整通过，才构成十五图、三十份结果。本入口不会因某个结果较好而挑图、挑臂或改变协议。

原三臂属于 `b86` schedule。新的 `a16` proposal qualification/capability-training 工件不满足这里的接口，不能把它的通过回执换名当作本输入；需要另行冻结 adapter。

## 2. 原件来源和真实进程记录

原 `59df` 的执行回执只有七个字段：`archive_sha256`、`audit_sha256`、`error`、`original_logs`、`returncode`、`source_manifest_sha256`、`wall_seconds`。入口要求精确整数退出码 0、`error=null`，两份日志完整字节 SHA 相同，并核对原 stdout 的 arm、train mode 和七批完成计数。

**该原回执没有 argv 或 output 路径。** 本目录不补造这些字段。输出目录关联来自事先整体封存的输入描述和完整 `59df` gate：二者须具有同一 source、原科学 ZIP 和审计身份。这是已有证据的边界，不能据此声称原控制回执本身记录了命令或目录。

实际原科学 ZIP 不再复制一份进新输出。入口使用冻结 `Bundle` 全量检查成员并重新绑定 checkpoint；执行结束重新校验完整 ZIP SHA、大小、stat。完整原 ZIP 和原 `59df` 目录仍是必须保留的私有原件。

## 3. 唯一类型实例和逐字重建

源码闭包共 63 个文件：原 posterior driver 的 40 件、solver 的 12 件、本目录 11 件（十份源/协议/说明及 manifest）。所有字节在执行前封存，执行后再次检查。

导入顺序是硬要求：先让原 `59df.activate` 建立唯一 `a237` 和 typed-core 实例，再调用原 solver 的 `load_math`，最后断言它使用同一组对象。不调用会重新装载 core 的旧 `law_driver.run`，也不绕过既有模块身份标记。

每图取原 ZIP 的八份完整 tree JSON，并与 `59df` 保留的原树逐字比较。用冻结 adapter 和 `a237` 重建全后验，再将完整 canonical record 与原 `POSTERIOR.private.json` 逐字比较。通过后才构造固定 solver model。每图仍包含 648 个条件来源原子和 584 个物理终端来源；所有正概率使用精确 `Fraction`。这些是模型概率质量，不是独立采样观测或风险倾斜后的权重。

## 4. 固定两个请求及比较口径

`free_CE` 表示没有新增完成率或逐模态质量下界，**仍扣原路径费用**。`hard_failure_zero` 增加物理失败概率严格等于零，其他模态下界仍为空。两者都保留五个动作的正支持：整数 count 总和 16，每个动作至少 1。

目标为原内容联合质量减完整终端路径费用后、参数为 1 的 entropic CE。费用只在终端扣一次，中间 reward 为零。原费用没有覆盖 phase 额外计算，因此这里不声称全成本最优或实际推理加速。

正支持意味着，只要原模型中存在一个不完整的正质量终端，hard-zero 就精确不可行；该不可行结果必须原样保存。全部终端完整时，hard-zero 与 FREE 是同一优化问题。固定精度、`required_ce_gap=2^-32` 和 solver 状态均沿用封存实现，不按结果调整精度。

baseline 和候选使用精确有理数终端 reward。它们不是旧 native Q32 近似回报计算出的端点原数，不能要求两套 CE 端点逐字相同。如日后与旧 CE 比较，必须纳入既有单策略 `2^-33` reward 近舍入界。

对于新候选和此处同口径 baseline，保存的差区间为：

\[
 [L_{\mathrm{new}}-U_{\mathrm{old}},\ U_{\mathrm{new}}-L_{\mathrm{old}}].
\]

每个可行候选同时保存全部终端物理质量、四模态均值、联合质量、费用、reward、深度、STOP 概率及逐项差值。actor table 的键只取原完整公开输入，目标和来源保留在私有模型/求解材料中。表仍只适用于此固定模型；没有部署，也没有证明一个共享神经 actor 能实现该逐公开状态最优表。

## 5. 完整保留和失败门

每图保留六份新文件：一个容纳八份原 tree 完整 hex 字节的容器、完整 solver model、完整 baseline、FREE 结果、hard-zero 结果、绑定说明。重建的 posterior 原文经逐字比较后只记录身份，不再重复复制其大文件。五图六件的各文件上限总计 105.3125 MiB；完整来源最多 3 MiB，原审计与日志和小型绑定文件另外受总门约束。

非最终化阶段最多 120 MiB、176 次写入，继承的 create-only 总门最多 128 MiB、192 次写入/文件，留下 8 MiB 与 16 个入口用于失败和最终化。该有限预留不保证任意长度异常均能写满 8 MiB trace 后再成功落下所有元数据。任何预算耗尽、短写、fsync 或最终化错误都不算通过，必须保留完整目录、失败前缀及进程 stdout/stderr，不能删文件后伪装成完整输出。

`RESULT.private.json` 故意保持 `passed=false`、`finalization_pending=true`。完成目录清单后才写独立 terminal。即使完整 `passed=true` terminal 已落盘，后续异常产生的 `FINALIZATION_FAILURE.private.json` 仍具有否决权。只有实际进程退出码 0、无否决文件、全部 121 个规定成功文件和完整首尾来源检查都通过，才接受一臂完成。

`portfolio_driver_gate.py` 不重新运行模型、codec、posterior 或 solver。它检查完整目录及源/原件身份，并用保存的终端物理概率重新核对指标代数和 CE 区间相减；这不是另一个独立优化器实现，也不宣称重新证明了 Bellman 最优性。原 solver 的推导和资格另见其已封存目录。

## 6. 首次合成资格及实际执行

`QUALIFICATION_PROTOCOL.json` 预先固定 12 项接口与失败保全用例。唯一完整合成 run 会真实执行旧 Bundle/绑定/后验以及新五图、十次 solver 请求，但旧科学审计和原 native process 回执是明确标识的 mock。它们不代表真实科学、独立数值审计或另一条真实旧 CLI 进程。两个最终化/原件变更用例只复制首次合成 run 的完整 graph 字节，以隔离控制流；不会把这些副本宣称为再次求解。

资格保留全部源码、21 份只按字节读取的旧生成器源、完整合成 ZIP、成功与失败目录、长异常以及 symlink 的目标词。上限为 4,096 个原件、512 MiB。外层单次控制限时 300 秒，无自动重试，并保留 wrapper 原文、完整 stdout/stderr、真实 exit、所有原件清单及完整 ZIP 的 CRC/成员 SHA 核验。这里的 POSIX 保留与文件描述符行为不构成跨平台已执行声明。

源码/协议审查、首次合成资格与完整原件复核通过后，operator 才能为一个实际 arm 封存具体输入描述。正常 Python 必须启用断言，禁止 `-O`，并禁止 bytecode 写入。以下只是接口，SHA 和退出码必须来自真实封存记录：

```bash
python -B portfolio_driver.py \
  --inputs INPUT_SPECIFICATION.private.json \
  --inputs-sha256 INPUT_SPEC_SHA256 \
  --source-manifest-sha256 DRIVER_MANIFEST_SHA256 \
  --output NEW_PRIVATE_OUTPUT_DIRECTORY

python -B portfolio_driver_gate.py \
  --output NEW_PRIVATE_OUTPUT_DIRECTORY \
  --source-manifest-sha256 DRIVER_MANIFEST_SHA256 \
  --inputs-sha256 INPUT_SPEC_SHA256 \
  --actual-process-exit-code RECORDED_PROCESS_EXIT_CODE
```

若使用隔离的 `-I` wrapper，应由已封存 wrapper 显式设置本目录的模块搜索路径，保留 wrapper 全文和身份。不得用命令中手填的 0 替代实际控制回执。

## 7. 来源

- [封存 solver 的接口和边界](../ndu_natural_portfolio_solver_20261223/IMPLEMENTATION_ZH.md)
- [原 posterior driver](../ndu_natural_posterior_driver_20261223/README_ZH.md)
- [当前协议](PROTOCOL.json)
- [首次资格协议](QUALIFICATION_PROTOCOL.json)

所有自然媒体、embedding、逐 context 原树、后验、策略表及完整私有路径继续保持私有。可以公开通用源码和不含逐样本信息的聚合执行摘要；本目录不解除先前尚未获得的媒体/来源公开授权。
