# 固定 C 305 世界：可搬移证据核验

## 原件与范围

主包是 `Hepta_FixedC_305_Completed_Full_Reproduction_20261221_0b80.private.zip`，长度 12,318,004 B，SHA256 `17aa64b3f81b454387a77355cd9d6771c4fa4557273d7f2cab074a062a4a241b`。ZIP 内 `BUNDLE_MANIFEST.json` 长度 302,254 B，SHA256 `19ab9364d21f23f05646c310ece8e290ef4e446087fd195903e9d2d4b16b6522`。

主包保存打包时已经完成的源、输入、输出和原回执。稍后完成的保存标量复核、最终报告、独立审阅、打包 H 终态及本地回收账本属于补充包；不得误称它们早已位于主包中。

## 先核字节

使用 Python 标准库即可核验主包；该步骤不会解码任务图、加载模型、求解 LP/DP、调用 provider 或访问网络。

```bash
python verify_evidence_bundle.py \
  /absolute/path/Hepta_FixedC_305_Completed_Full_Reproduction_20261221_0b80.private.zip
```

验证器要求完整 ZIP SHA、manifest SHA、861 个唯一逻辑路径、656 个唯一对象、每个对象的完整大小与 SHA，以及精确 ZIP namespace 全部一致。通过后，可以用 manifest 的 `logical_path` 找到对应 `object`；原机器路径只作为来源记录，不是恢复所必需的路径。

例如，`v6/aggregate_reconciled_once/RESULT.json` 指向原最终聚合。`v6/jobs/audit_01/work/FIXED_C_RESULT.zip` 是首个 ROG 本地审计输出；原 a00 则通过 `formal_receipts/audit/00/result` 访问。`formal_receipts/construct/NN/result` 保存各构造输出。`construct/NN/inputs/` 保存原构造的 BATCH/CODE/PAYLOAD；a00 的输入在 `audit_a00/00/inputs/`，其余审计输入在 `v6/jobs/audit_NN/inputs/`。

所有嵌套 `FIXED_C_RESULT.zip` 都含 `BATCH_RESULT.json` 和其声明的 `cases/NNN.json.gz`。必须先核外层对象 SHA，再核批报告中每个压缩成员 SHA、展开长度和全局轴；不能仅挑选表现好的成员。原科学源码的 `controller_common.read_case_archive`、`stage_science.verify_saved_solution` 记录了具体合同。

## 数学结果的核验层次

1. 主包里的原构造和审计输出保留全部精确 Fraction、完整 η 证据、选择概率、完整兑现支付 PMF，以及原始输入身份。
2. 原正式审计已经对 305 个世界重新枚举固定策略历史、核验 1,044 份 η 证据，并绑定缓存 C 支付和 own 候选支付。
3. 补充的 `review_saved_scalars_once.py` 只核保存标量和有限支持轴，证明保存的全族上界确实低于 66 个根的较强基线。它没有重新解 LP、重做路径评价或更改候选。
4. `data/ROOT_CLASSIFICATION_305.jsonl` 保留完整轴；66 根不可行性和12根独立律尾风险失败分别有独立精确表。十进制显示只是展示，判断使用原 Fraction。

## 新执行与原回执分开

本包不是一个可以回放原 request ID 的 cloud launcher。已退休的 Colab 请求不可重放，原 UNKNOWN 历史也不能改写。ROG 本地回执证明的是本地实际观察，不构成 Colab 身份认证。

如需在另一机器进行科学复现，应另建明确的研究事件：固定同一科学 Entry/CODE 和输入，声明新的本地资源封套、输出目录与唯一身份，重新记录真实数值环境和成本。原 `_once.sh` 文件保留历史执行合同，不能直接用于新机器伪造旧终态。既有结果核验不需要这样的新科学执行。

## 当前存储状态

已完成主包仍在原 ROG 私有目录；本地副本使用固定 file version 分块回收并逐段核 SHA。账户 Library quota 阻止新的大包持久化，本次没有再次发起 create、删除旧文件或宣称保存成功。Git 提供报告、协议、可读代码、精确结果表和此状态；完整包的本地路径、回收校验及后续 Library 状态记录在交付清单。
