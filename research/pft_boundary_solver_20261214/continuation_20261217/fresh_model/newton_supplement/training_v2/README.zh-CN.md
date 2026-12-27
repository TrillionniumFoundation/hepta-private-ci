# Newton V2：ROG 资格、九项训练与独立复算归档

**实际结果：目标环境资格 16/16；原九组训练候选 9/9 收敛；独立 NumPy 原件复算 9/9 通过。**

科学源码、原 rho={1e-6,1e-3,0.1}、beta={1,16,256}、零初始化和每候选 10000 次混合 oracle 上限保持不变。复用原训练缓存；未加载模型、校准 tensor 或最终测试，未执行实际 FP32 安装。

## 收敛与成本

原 CE 梯度门槛为 1e-7；分母为 max(1, 原零更新 CE 梯度 Frobenius 范数)。独立审计从原训练行和九份 FP64 NPZ 重建原完整词表 CE、两项原惩罚和 D/B 两种目标/梯度。

| 候选 | 接受步数 | 独立原 CE 相对梯度 | 原训练实际调用 | 含审计与预留安装检查 | 候选训练秒 |
|---|---:|---:|---:|---:|---:|
| N_rho1e-06_beta1 | 5 | 6.995240493297e-10 | 34 | 36 | 0.313149058 |
| N_rho1e-06_beta16 | 3 | 2.934447639604e-08 | 19 | 21 | 0.279149965 |
| N_rho1e-06_beta256 | 3 | 4.884784285310e-13 | 19 | 21 | 0.512921599 |
| N_rho1e-03_beta1 | 5 | 5.672219920955e-10 | 34 | 36 | 0.311960014 |
| N_rho1e-03_beta16 | 3 | 2.885972823875e-08 | 19 | 21 | 0.261749281 |
| N_rho1e-03_beta256 | 3 | 4.874389851673e-13 | 19 | 21 | 0.217686770 |
| N_rho1e-01_beta1 | 4 | 8.452790773938e-09 | 26 | 28 | 0.295695844 |
| N_rho1e-01_beta16 | 3 | 1.313968993444e-08 | 19 | 21 | 1.235544591 |
| N_rho1e-01_beta256 | 3 | 4.506711555976e-13 | 19 | 21 | 0.326253465 |

独立审计另有一次共享零更新检查。目标/梯度、HVP、投影、线搜索调用的实际成本不同；混合调用数不能当作等成本函数评价。独立审计不改写原训练 seal，新增检查与成本另行保留。

| 成本层次 | 实际记录 |
|---|---|
| 九项候选合计 | 3.754110587 秒 |
| runner 完整训练阶段 | 6.844155595 秒 |
| 子进程 wall（启动/import/训练/序列化） | 7.655841813 秒 |
| 训练子进程 CPU user / system | 14.318500 / 2.688216 秒 |
| 训练最大 RSS | 1024216 KiB |
| 新独立审计 wall | 0.708315356 秒 |
| 新审计 CPU user / system；RSS | 2.077182 / 0.399842 秒；148916 KiB |
| 保留原 B 失败搜索 | 701.224633913487 秒，0/9 收敛 |

原选择仍为 D=D_rho1e-06_beta16、B=parent。原 D/B 候选耗时包含实际安装与校准，而此处仅训练缓存求解；这些秒数不能证明端到端训练加速。完整原成本在 TRAINING9_READBACK_REVIEW.json 中保留。审计 wall 从 NumPy import 前开始，进程启动和输出序列化另计。

## 完整性与归档范围

ROG 根目录：`/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-v2-qualification-20261218`；九份 NPZ 在 `training_v2_01/`。独立审计完整读取每个 NPZ、检查 SHA/128×846 FP64 更新/类集，再复算原目标。37 项输入/source/report/NPZ pin 在审计前后相同。完整路径、大小及 SHA 见 REMOTE_CANDIDATE_NPZ_MANIFEST.json。

**九份 NPZ 字节没有下载到此本地归档。** 本归档含九份 JSON、完整训练 seal、实际资格与独立审计、成本 receipt/plan、源码、wrapper、durable 运行身份和日志；脱离远端 NPZ 与原训练缓存不能离线复跑数值审计。

关键原件 SHA256：

| 文件 | SHA256 |
|---|---|
| NEWTON_SOURCE_FREEZE.json | 36cd0fee8c9191e7e7335d54159bc8c7744a8de7c009c8db525fbfc1e2388cba |
| QUALIFICATION.json | 2a437f88bf17527f9c88762c9966121495d6157c211bf22721a431df760d5b21 |
| NEWTON_TRAINING_FROZEN.json | 72fd3223a840b26ee5c46737a07a1a0b5f37ec712214cd2f2451eabed9eca774 |
| NEWTON_TRAINING_INDEPENDENT_AUDIT.json | d76227f97755da4fce98d9a3765b5f61f91da284a65066360522977157ffccc3 |
| EXECUTION_RECEIPT.json | acb166e7365239194c2caf38ae295f62cfb71b738ab7db2012ec1a9a527f89f8 |
| run_training_with_receipt.py | bea9eed59b7ece1af36bc1e94d428abf9bbf8f303fce3849e4f00613debf2c4d |
| audit_newton_training.py | 63bda413c11f346a0ae1a597d4ef0835fb1d93d02109a14edebe544a07253d64 |

RUNTIME_TRACEABILITY.json 保留四个唯一 durable job/key/request digest。正式训练与独立审计均为 succeeded、exit 0、output_complete、output_durable。工具回读原件与瞬态 SSH 失败均留在 transport_receipts；未更换身份重跑科学作业。

## 结论边界

闭合的是同一冻结训练目标上的九组收敛与原件复算。残差和强凸性上界是浮点诊断，未声称区间算术证明。实际 FP32 安装后梯度、冻结校准规则的资格/选择、最终留出质量与完整成本比较仍需后续冻结 confirmation 适配器；此阶段没有读取或选择这些结果。

## 仓内展示与完整归档

本目录直接展示核心报告、九项候选和审计源码；完整62文件（含冻结源和传输原件）在 pft_newton_v2_qualified_training_audit_20261218.tar.gz 内。EVIDENCE_INDEX.json 的成员路径以该归档根为准。原始README字节亦保留在归档中。
