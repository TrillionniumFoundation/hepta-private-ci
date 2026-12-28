# 跨仓库 HIA、原生训练与云算力审计

日期：2026-12-17（America/New_York）。以下是本轮已读取的固定快照，不宣称是并发开发后的最终最新状态。源码、构建、数值验证、模型效果、采用分别判定。

## 固定源码

| 仓库 | 提交 |
| --- | --- |
| Hepta | 8d2c2a8cbc6f92454ccab160e86574404c23b9a6 |
| hepta-runtime | 9c0ebc58cbd79907a56b9d5c2d1d84141f707a11 |
| HeptaTorch 初始快照 | c9a53a01e7ee13d537262d5d4fce5bb80a6953ae |
| HeptaTorch 七提交补查 | 36fc95abe55e782e5b2845e5ed154aef2951712e |
| Trillionnium-Chain main | 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88 |
| Chain PFT loader | 4b93ab654bf676aaac5bc677a58323c605d9994e |
| Chain PFT controls | 063ef92f62c1309eaf8054a6dcc893ff41a34247 |

子审计已读实现、规格与对应证据，并枚举 Chain 分支寻找 PFT 后续。枚举到分支/文件不等于逐行完成全仓语义审计。

## Hepta：有用的实现层，不能补足数学不可辨识性

类型化 assembly/Core、显式 effect/资源约束、x86-64 ELF 和选定自举 owner 已存在。经典单镜像 126 函数/1515 块/8141 操作接近 128/1536/8192 配置上限；后续多模块和 140 函数/10296 操作运行是实质推进。默认 native emission 仍含 Python 托管编码，源码 admission、生成器、进程/证据保管、SQLite 和 Rust transport 仍承担实际行为。whole-language selfhost、编译器形式正确性、GPU/NPU 与完整 ARM 目标没有在支持矩阵中被普遍宣告完成。

binary64 文本转换的精确整数算法不是泛型矩阵求解器。HIA 可以承载有界 witness 验证、确定资源预算和有限张量内核；它不能单凭语言设计恢复缺失观测、保证全部权重唯一可辨识，或替代独立泛化测量。

来源：
- [CURRENT](https://github.com/TrillionniumFoundation/Hepta/blob/8d2c2a8cbc6f92454ccab160e86574404c23b9a6/docs/CURRENT.md)
- [Binary64](https://github.com/TrillionniumFoundation/Hepta/blob/8d2c2a8cbc6f92454ccab160e86574404c23b9a6/docs/HIA_AGENT_BINARY64_NATIVE.md)
- [自举支持矩阵](https://github.com/TrillionniumFoundation/Hepta/blob/8d2c2a8cbc6f92454ccab160e86574404c23b9a6/docs/HIA_SELFHOST_CORE_SUPPORT.json)

## hepta-runtime：已有真实 ridge 求解

Rust 增强 Givens QR 已处理 F64 Gram 吞掉正则项或 Cholesky 丧失正性的场景，求解堆叠系统 [sqrt(D) X; sqrt(lambda) I] delta = [sqrt(D)(y-X theta0); 0]。它保留 penalty、不加 jitter，O(p²) 存储，有 8000 万工作预算和共享 30 秒期限。已读源码，不只是 README。

因此本轮 exact PSD ingress 的贡献是扩大可验证矩条件或强化接收边界，不能声称首次获得 ridge solver。rank screen/残差诊断不是全输入的外向舍入证明；可选联合 L2 trust region 保留自己的限制。计算成功也不认证 checkpoint 来源或授予真实采用权。

- [数值说明](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9c0ebc58cbd79907a56b9d5c2d1d84141f707a11/docs/weight-runtime/NUMERICAL_RIDGE_QR.md)
- [实现](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9c0ebc58cbd79907a56b9d5c2d1d84141f707a11/src/mcp/weight_ridge_qr.rs)
- [HIA 集成范围](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9c0ebc58cbd79907a56b9d5c2d1d84141f707a11/docs/HIA_RUNTIME_INTEGRATION_CANDIDATE_20261217.md)

## HeptaTorch：有限训练已发生，资格必须绑定具体镜像

typed_training2971 有 56 编译单元、两次冷构建一致的 174 产品，有限 F64 部分反向和 F32 两层 SGD 实跑。F32 三个损失为 8、3.082275390625、1.2521471977233887，并与其固定 Torch 参考匹配。这支持有限原生训练，不支持完整 PyTorch 重写或大模型训练效率结论。

补查 36fc95 比 c9a53a ahead 7：
- 3368 函数镜像原 257 项回归实际 exit 0、406.457 秒，报告 PASS_COMPLETE_CURRENT_IMAGE_ORIGINAL257。source SHA256 5652f9c16954f41c17ab67f0b2a9aad674cdfcb8208a502ba92c596c87a7169c；native SHA256 8449ca1e3e3ca64421f2ebfd42144b67d492fc068cc732d4af6fa67c52d418ee。
- Q60 整数 tanh 与 rank-n 图集成候选有源码逆变换/检查推进，但相应 aggregate admission、冷构建或指定数值观测仍有明确待完成范围。
- 最新 r141 修正负输入 sigmoid 的舍入形式，两次实际冷构建均编译 29 单元，94 产品映射一致。最终镜像 d1b59f6274d511bc001c89a9a16a8baad5977d0e885e753046bf8ef706c96e78。
- r141 明确 numerical_comparison_complete=false、default_manifest_promoted=false、full_pytorch_rewrite_complete=false，不转移父镜像数值资格；旧 after-free ABI/Owner 差异仍未关闭。

性能比较必须绑定完整 image、dtype、舍入、布局、生命周期和参考，不能以同名算子或编译成功替代。

- [typed_training2971](https://github.com/TrillionniumFoundation/HeptaTorch/blob/c9a53a01e7ee13d537262d5d4fce5bb80a6953ae/tools/current_runtime/typed_training2971_v1/README.md)
- [七提交差异](https://github.com/TrillionniumFoundation/HeptaTorch/compare/c9a53a01e7ee13d537262d5d4fce5bb80a6953ae...36fc95abe55e782e5b2845e5ed154aef2951712e)
- [3368 回归](https://github.com/TrillionniumFoundation/HeptaTorch/blob/36fc95abe55e782e5b2845e5ed154aef2951712e/tests/training_joint3368_regressions257_v1/evidence/actual-native-v2/report.json)
- [r141 范围](https://github.com/TrillionniumFoundation/HeptaTorch/blob/36fc95abe55e782e5b2845e5ed154aef2951712e/reports/f32_sigmoid_forward_form_r141_v1/evidence.json)

## Chain：严格加载和连接存在，有用学习与采用仍待证据

main 的 useful-cell native 关系包含整数 masked/clipped momentum 更新、源/预处理/乘积/路由/反向/moments 重放和 W1 证明验证。字节 pin 与重放不自动认证外部来源，也不证明统计质量、训练工作难度、Sybil 抵抗或 native owner FinalUse。

completion join/business readback 能连接同一操作的已有原始字节，但当前 DENY_ALL 范围没有因此变成独立评估、付费真实任务或新训练收益。NoUpdate、服务费、改进奖励和共识信用分别判定。main release readiness 未宣告完整 native consensus、有用工作安全、production candidate/activation/release 完成。

PFT 分支已有 SHA 固定 candidate/features JSON 到 typed F64 handle 的原生加载器：维数 1..1024、输出 1..32、输入 16 MiB，验证承诺和 row ID。controls 的 9 项实际通过，11 项旧算术测试过滤；该批用合成输入，没有重跑历史真实候选。其范围是严格加载与拒绝边界，不是拟合、PSD 真值、checkpoint 来源或生产采用。

- [Useful native spec](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/development/specs/pon/USEFUL_CELL_NATIVE_V1.md)
- [Native source](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-pon-node/src/cell_native_v1.rs)
- [Completion join](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/development/specs/pon/CELL_LEARNING_COMPLETION_JOIN_V1.md)
- [Business readback](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/development/CELL_LEARNING_BUSINESS_READBACK_V1.md)
- [PFT protocol](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4b93ab654bf676aaac5bc677a58323c605d9994e/evidence/pft-native-loader-20261128/PROTOCOL.md)
- [PFT controls](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/063ef92f62c1309eaf8054a6dcc893ff41a34247/evidence/pft-native-loader-controls-20261128/OBSERVATION.md)

## 本轮算力与执行证据

ROG 实际执行 hepta-compute evaluate，job 1a2870b5b7d-774e-4067，exit 0，完整 stdout 1648 字节、空 stderr。三别名在两 provider 共六候选，全部 authenticated=false、ready=false：Kaggle HTTP_ERROR；Colab AUTH_KEYRING_LOCKED。未分配/提交云任务，未改凭据。这是一次 readiness 观察，不能解释为永久不可用或所有账户没有配额。

ROG 已确认 rustc/cargo 1.100.0、just 1.58.0，registry/cache 1228、registry/src 2847、git checkout 7 项，约 56.8 GiB 可用磁盘。独立 exact PSD 核心按冻结源码实际编译并 8/8 行为测试通过，证据另存 NATIVE_CORE_EVIDENCE.json。它不替代全包和五组真实激活验证。

完整包独立 checkout 首次因借用旧 objects 缺 blob 失败；新空仓浅抓任务 1a287186e26-774e-40e9 为 launch_unknown，随后多个网络路径临时不可达，只按原身份读回，不推定成功、不重复启动。

AI395 的 typed snapshot 曾成功：Ryzen AI MAX+395/Radeon8060S，总内存约 122.7 GiB、当时可用约 39.4 GiB、GPU busy 0%、driver GTT 100 GiB。GTT 不是独立 VRAM，也不证明 Torch/ROCm 可运行。原环境探查 job 1a2870dfc44-774e-407e 为 launch_unknown，按原身份查询没有目录；不能因此声称已执行或改名重投。默认 HF hub 的有限读取未发现目标模型 config，其他模型路径和解释器仍未完整核实。

- [Router](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9c0ebc58cbd79907a56b9d5c2d1d84141f707a11/tools/cloud-compute/README.md)
- [Colab](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9c0ebc58cbd79907a56b9d5c2d1d84141f707a11/tools/cloud-compute/colab/README.md)
- [Kaggle](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9c0ebc58cbd79907a56b9d5c2d1d84141f707a11/tools/cloud-compute/kaggle/README.md)

## 可行动缺口

| 缺口 | 完成标准 |
| --- | --- |
| 新 native ingress | 固定提交 just test -p codex-hepta-neuron；5 真实激活正例/6 负例在例程入口核对完整候选、矩和整数残差；按 AGENTS 再 fix/fmt |
| 观测条件与模型效果 | 固定 checkpoint/tokenizer，严格区分纯文本端点、hidden states/moments、cohort；独立样本验证并防信息泄漏 |
| 去中心化总收益 | 同样数据/精度/参数自由度/质量目标，与集中方案比较；计特征提取、矩、证明、验证、通信、失败恢复与控制成本 |
| HIA 性能贡献 | 对同一数学关系或算子比较 Rust/现有运行时/HIA，锁定镜像及数值语义，测完整成本 |
| 证据到采用 | 分别完成来源认证、独立效用、owner/FinalUse、奖励与共识资格 |
| 连续计算 | 原未知任务同身份读回；其他健康主机可用新证据身份做独立确定性资格验证，不重投未知训练 |

这些是实质证据要求，不能通过改名或记录“关闭”代替。HIA 可作为实现层，当前 exact PSD 验证推进可以修复一类具体工程边界；全模型反演、泛化和高效去中心化仍由数学条件与真实实验决定。
