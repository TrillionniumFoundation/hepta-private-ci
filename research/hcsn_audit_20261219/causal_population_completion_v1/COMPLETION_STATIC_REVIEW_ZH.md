# 因果概率流中断、不可变前缀恢复与 completion 静态复核

## 结论

原资格仍为失败，不能改写为成功。原 source commit 为 dbb7e37b9f9d88f5b59db426a6543c7a05cb170a，失败证据已发布 a71e569750b7187dbed48ccd430413554cdc5939；原归档 SHA256 为 91f976b297dca473de220af24df3c3efe74e3f8749ea474318c621d1bd7316b3，324989 B。

失败发生在第一个 W 方向的输入保存阶段。原 driver 使用 fd_+block 文件前缀，block 为大写 W；冻结 Records.path 只允许小写标识符。rec.save 在调用计数增加和模型调用之前抛出 ValueError。没有执行 W 方向 FD forward，也没有该输入的半成品分片。full reverse 已经产生 W 梯度，两件事不可混淆。

这一命名契约也被我的先前静态审阅漏过。原静态报告和原失败均保持原样；本报告补充定位与修复范围，不用新报告覆盖旧判断。

## 1. 原中断状态与完整已执行前缀

原 controller 退出 1，未超时、无 launch exception。原 26 项判断为 20 项通过、6 项失败：panel 异常及五项未完成调用计数。它们不是六个数值梯度失败。

仅七个成功调用已经执行：

1. base；
2. full_adjoint；
3. omitted_feedback_adjoint；
4. fd_channels_0_plus；
5. fd_channels_0_minus；
6. fd_channels_1_plus；
7. fd_channels_1_minus。

对应 5 个 network_forward、2 个 network_reverse。每个调用的 input/output 均有完整 JSON 与 NPZ，共 28 份前缀文件，已逐字与发布的原归档成员比较。原 artifact manifest、原 summary 绑定及七条调用成本记录一致。

原程序含摘要 wall 为 0.2913488190024509 s，controller 为 0.4676112289962475 s；scientific_calls 为 0.04994414299289929 s。controller 包含程序 wall，不能相加。这些原成本不能因复用结果而丢弃。

## 2. 恢复器契约

新目录的 prefix_recovery.py 为 7260 B，SHA256 ba9381b055e8da19101819426aaf39fc8c4f2a7ed3e0b852a27f7ac79c1e6624，blob f1aaa8e5aa92c89283f2c98674a0eac5a4be6e22。

ORIGINAL_PREFIX_MEMBERS.json 为 7082 B，SHA256 0ea43e9012e197c5f974ea4d1ece62e8a5e130be53efb5f0c17151482961e735，blob 1da996d718bff9d06a23a835be9e2723ee601fdd。清单绑定原 archive、原失败 commit、七个名字及 28 件 bytes/SHA256；恢复模块内再次绑定该清单 SHA。

Recovery(ROOT) 初始化、每次 recover 和最终 verify 均核对完整前缀。NPZ 使用 allow_pickle=False，逐字段核对 metadata shape/dtype 和全部数组覆盖。实际输入递归比较字典键、序列、标量以及数组 shape/dtype/逻辑 C 顺序字节；标量 float 也按 binary64 比较。仅沿用原 serializer 对 numpy 标量与 list/tuple 的表示约定。

每个实例按实际顺序记录 used，拒绝重复恢复。未知名字、输入不一致或原件身份变化一律抛出 RecoveryError，没有模型执行 fallback。返回的是从原 JSON/NPZ 解出的保存输出。manifest 与 used 的公开属性返回副本。

这证明的是保存输入契约。reverse 输入中的 trace_source 标签绑定此前从不可变前缀恢复的 base；新 driver 的原 run_panel 未增加对 base 的原地修改。恢复器不声称能验证任意调用者私自替换且未保存的函数实参。

## 3. 只读数据资格

独立 verify_prefix_recovery.py 先保存为 blob c3fc6cfa77bc63b404687ce59cf79ab096479cc4，再进行一次数据核验。

结果为 **4454 / 4454，通过，0 失败，0 producer 调用，0 科学模型 import**。它读取原保存数组，重建 base、reverse seed 和已执行通道扰动的输入；全部与原输入相同，恢复输出逐字段/数组字节与原输出一致。

七项拒绝控制全部有效：重复恢复、未知名称、数组字节改变、数组 dtype 改变、同值不同标量类型、缺失字典键、序列长度改变。数组字节控制包括改变零的符号位，避免仅用数值相等掩盖字节变化。

原 results 全部文件与恢复前缀在核验前后完全不变。该数据验证不执行模型、不重新计算 forward/reverse，因此不是原科学前缀重跑。4454 是 metadata、身份和恢复契约核验数量，不是新增实验数量。耗时约 0.823 s，独立保存，不计作新的模型耗时。

## 4. Completion 的允许变化与静态核对

最终 completion driver SHA256 为 7e76cc5f90205ed5786dbaac0cb3daf2a9d602782a477937febc099ce8e76546；protocol 为 323b4fbead17e5de5fed7f71dd205d2485b25966391b3d704fcdebdd7f4a9490。

AST 比较确认：

- make_panel、loss、perturb、forward_call、reverse_call 与原 driver 完全一致；
- run_panel 唯一变化是 FD 保存前缀的 block.lower()；
- 模型核心、tail-v2 依赖、Records helper 和 controller 均逐字未改；
- 原协议除 schema 外的既有字段全相同，仅追加恢复 provenance 与 fresh/reused 计数。

主流程在七个已知名称分支严格恢复原输出，不调用传入的科学 function；新科学调用只进入剩余分支。恢复失败没有转成重算。初始化与末尾 verify 的失败仍由 controller 保留 exit/stdout/stderr/source 身份，可能没有 summary；此边界未被隐藏。

预期计数分别为：

| 口径 | network_forward | network_reverse | JVP | core_forward | core_reverse |
|---|---:|---:|---:|---:|---:|
| 逻辑完整面板 | 41 | 6 | 1 | 2 | 2 |
| 原前缀复用 | 5 | 2 | 0 | 0 | 0 |
| 新执行 | 36 | 4 | 1 | 2 | 2 |

模型、目标、方向、阈值、负控及 warm-state 门均保持原定义。已执行通道 FD 的原判断可以从保存操作数再次核对，但不重新执行其四个 forward。

recovery_read 与 prefix_validation 单独记时；复用记录的新 scientific seconds 为零，原科学成本在旧回执保留。完整研究成本可以将互不重叠的原、新 controller 时长相加，但不能重复加各自内部程序 wall。

## 5. 冷检出恢复与执行边界

restore_prefix.py（SHA256 3d57a87c778218a858a9bbee0e60ebf5740f30eb386cd22e9bde3a8a2b31feba）静态核对通过：先验证原 archive 与清单，按精确成员复制；已有相同文件接受，已有不同文件拒绝覆盖。它不执行 producer。prefix 二进制来源是已发布原归档，完整 completion 归档应再次收录它们。

以上通过的是恢复数据契约与 completion 静态审核，尚未执行剩余科学调用。后续必须先冻结发布再唯一续算；原失败仍须与续算结果一起报告。不能将这一过程叙述为原资格第一次运行即全部通过。

