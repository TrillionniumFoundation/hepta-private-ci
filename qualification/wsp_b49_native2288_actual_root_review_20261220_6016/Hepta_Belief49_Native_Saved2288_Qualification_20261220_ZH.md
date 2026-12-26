# Hepta Neuron：真实 2,288 状态的原生 Belief-only 迁移资格

## 实际结论

固定 BP4 与固定 b980 的原生 B49→clip→sigmoid→Call/Put 链，已在原保存的全部 2,288 个 H 状态上完成。唯一续验共 4 次 target：每臂一次完整 Belief head、一次原 first-legal argmax。两臂全部 4,576 个动作和匹配字节都与保存的 NumPy 结果相同。4,576 次整数逐操作 head 参考、4,576 次独立 sigmoid 区间参考及 13,728 次概率/终端误差比较全部通过。

**候选质量仍然拒绝。** BP4 为 2267/2288，b980 为 2186/2288；5 个修复、86 个回退、91 个动作变化、16 个两臂均错误状态。SAME50 仍为 46→50。真实原生输出完整保留这些负结果。

本次通过的是固定保存 H 下的 Belief-only 数值与动作迁移。Q0..3 来自原保存 NumPy 输出；没有重新计算 native Q147、body、H、递归 Belief、mass、law 或 DP。没有选择新候选、训练、编译或发布生产模型。结果不提供 NDU 收益、新环境收益或通用最优规划器资格。

## 1. 绑定和实际调用

| 原件 | 全字 SHA-256 |
|---|---|
| BP4，17592 B | 1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134 |
| 固定 b980，17592 B | b980a64de159f9f6c1b7aaf4881d088c62a5e64599d76549b46f4b0950635feb |
| 当前保存 H48，878592 B | 09503668f821fa85c051c132f5f508fdaf5c999c57f40fedc3c0e1d39f634c0f |
| 原 2288 行身份，199502 B | 532c35ffc953b190090b15266cda62008c927a29b4ce04ea2cfd5e6e21c7e5f6 |
| B49 链 ELF，50912 B | ef57f123f94f2190f8715d7bb6b0266acb856e30a1c7d436c2d9aaaed3c02761 |
| argmax ELF，26152 B | d101fb3671fbdf609d25273d485c649a41e88a01b97887c79644e1fb83d4bd24 |

两模型所有非 B49 字节相同。B49 保留原 F32 safetensors 词，原生头按已资格顺序提升，执行 48 个乘积、逐次求和与最后 bias；没有把新 F64 参数点隐式转换为 F32。

调用顺序为 BP4 head2288、BP4 argmax2288、b980 head2288、b980 argmax2288。所有完整 u64 返回为零。输入物理只读、原字与 canary 保持。实际计数为 2 次 ELF 加载、10 个 mmap、6 次 mprotect、12 次 fegetenv、4 次恢复、4 次 target；probe 与 scalar helper 外部调用为零。保存完整 32 B fenv，保持声明限于 MXCSR。

全输入/源码闭包在开始与结束均为 103 件、20379130 B，全字核验通过。原头 wire、mask、身份、profile、参数及来源 owner 摘要均绑定；来源字段不冒充认证或生产授权。

## 2. 数值资格

两臂全部 4576 个 native logit 词与整数逐操作参考完全相同。独立 sigmoid 参考输入是实际 native logit，包围 sigmoid(clip(native_z))。每行分别检查 p 与两个 terminal，没有由概率界省略最后终端舍入。

| 相对各自 native logit 的理想函数 | BP4 最大保存上界 | b980 最大保存上界 | 冻结门 |
|---|---:|---:|---:|
| p 绝对误差 | 1.398302286699305e-16 | 1.4646169972257195e-16 | < 2^-47 |
| minus terminal | 2.79660457339861e-16 | 2.929233994451439e-16 | < 2^-46 |
| plus terminal | 2.79660457339861e-16 | 2.929233994451439e-16 | < 2^-46 |

小数只用于展示；完整精确分子/分母、最大值所在行、全部 192 位 exp 区间端点已经保存。每臂全部 2288 个 reference flag 为 31，对应 head 位同、概率界、两终端界、trace 范围五项通过。

与原保存 NumPy 结果的差异单独报告：

| 数量或最大实际差异 | BP4 | b980 |
|---|---:|---:|
| logit 不同词数 | 1703 | 1774 |
| p 不同词数 | 967 | 996 |
| minus 不同词数 | 919 | 956 |
| plus 不同词数 | 919 | 956 |
| logit 最大绝对差 | 1.1102230246251565e-15 | 1.3322676295501878e-15 |
| p 最大绝对差 | 2.220446049250313e-16 | 2.220446049250313e-16 |
| 每个 terminal 最大绝对差 | 4.440892098500626e-16 | 4.440892098500626e-16 |

这里是保存数字间的精确 dyadic 差异；上一表是 native_z 的理想函数误差。原生固定逐次求和与保存 NumPy GEMV、原生稳定 sigmoid 与原 NumPy exp 公式不承诺位同。本次没有假设未经证明的 NumPy exp 误差界，也没有把有限观察扩大成全域 NumPy 等价。旧常数资格和 gamma97 理论没有重复运行。

## 3. 行为与保护集

18,304 个保存 Q0..3 词逐字保持；9,152 个 terminal 词来自真实 native 输出。合法 mask 与 first-legal tie 规则保持原合同。

| 原分组 | 行数 | BP4 正确 | b980 正确 | 修复 | 回退 | 动作变化 |
|---|---:|---:|---:|---:|---:|---:|
| design161 | 1387 | 1386 | 1346 | 0 | 40 | 40 |
| fresh128 | 901 | 881 | 840 | 5 | 46 | 51 |
| 全部 | 2288 | 2267 | 2186 | 5 | 86 | 91 |
| SAME50 子集 | 50 | 46 | 50 | 4 | 0 | 4 |

fresh128 是原保存分组名称，不代表本次新增独立环境。SAME50 只是完整集合的子集；其 50/50 结果不能替代完整保护门。

两臂动作 SHA 与原保存结果完全相同：BP4 为 a679c7f078d9222c120924bb0b6456ccbb963a85ab861ae4aa0740c7807b2745，b980 为 0c5fe2f01c2ea37d89002e1fedf2858d06dca622840094c219e0cba32698b801。本次数值差异没有引起任何新的动作变化，原候选的 86 个回退也完整进入原生验证结果。

## 4. 真实失败与同 key 续验

首次请求正常收集为 exit 1。新的解析器把原身份 JSON 顶层误当列表；实际顶层是 domain_codes/rows 对象。这是实现绑定错误，不能归因于数据或模型。失败发生在 ELF 加载、参考模块导入和 target 之前，所有这些计数均为零；真实 launcher 与 worker 成本仍保留。

修正只核对顶层恰为两键、精确 domain_codes，再读取原 rows。内层 design161 四字段、fresh128 六字段和值域不变。冻结前静态解码全部 2288 行，确认 1387/901 分组、4 个 source_policy、128 个原 world 和原顺序。

scientific key 仍为 wsp601614-b49-saved2288-native-belief-only-20261220-v1。原 claim 不删除、不覆盖；在原临时/durable 目录下只建立一次 continuation_v2。原 10 个运行文件、3 个 durable 文件在前后全部逐字保持。未知结果只允许同 key 只读对账。

扣除原成本后，worker CPU/组墙钟/外层/launcher CPU 从原 30/45/55/10 秒保守降为 29/44/54/9 秒。原 worker 已写 3896 B 从 8 MiB 文件预算扣除，剩余 8384712 B。科学 target、数学参考、固定参数和质量门未增加。

## 5. 成本与范围

| 观察 | 首次预检失败 | 实际续验 |
|---|---:|---:|
| wait4 worker CPU | 0.281883 s | 8.104425 s |
| worker 自报 CPU | 0.265914 s | 8.090198 s |
| 子进程组墙钟 | 0.314395457 s | 8.376263481 s |
| launcher 自身 CPU | 0.367983 s | 0.430695 s |
| launcher 总墙钟 | 0.611700991 s | 8.579066408 s |
| worker maxrss | 42412 KiB | 55184 KiB |

两次 wait4 CPU 合计约 8.386308 秒，互不重叠的 launcher 自身 CPU 合计约 0.798678 秒，总进程 CPU 约 9.184986 秒。worker 自报 CPU 与 wait4 重叠，不能再次相加。两段依次发生的组墙钟合计约 8.690659 秒；launcher 墙钟合计约 9.190767 秒。

续验采样 RSS 峰值为 56508416 B；未声称 cgroup 峰值或把各进程峰值相加当作同时峰值。续验 worker 在 4016 B RESULT 之前写出 1231446 B，未超出扣账预算。保存字节验收约 0.073 秒工具墙钟，无新增 ELF/head/argmax/参考/model/DP 调用。

## 6. 原件和发布

实际 RESULT：4016 B，SHA-256 f4af3d1649174ede3c220b34b43b7fea9a2f7c368de798249b33f6a40a094b8d。状态 FINITE_NUMERIC_POLICY_TRANSFER_AND_QUALITY_FAILURE_PRESERVED。数值/动作迁移 passed=true，候选质量与生产准入均 false。

实际 LAUNCH_RESULT：4766 B，SHA-256 72ad8ba30e9cebf9196821f4b705c6fbd5c65303c69c39c60a084b7972fc8a52，child_returncode=0。全部 buffer、reference、flags、attempts、profile、状态/质量/成本和工具会话原件均保留。

36 个实际文件共 1272846 B 已逐字复制保全。SAVED_OUTPUT_ACCEPTANCE.json 为 10005 B，SHA-256 a3d84266e8300ec0dc244a5c3e0871f2c3fe12df281d7c74603451d7bcbfc716；只读取保存字节，没有重新求参考。

完整续验协议为 46881 B / 1a1b11d860a3c2ed835a5e2431550fb147995138c524f9b2a8a2991f853307c1；REQUEST 为 1546 B / 768d995bee54bca97abb289541cfc73f5410a0b115e46c36aef324ba6ead0ed0。完整准备 Library 为 libfile_fde3_f-d75f0e7d1da88191a3d2a6efa6339632_8da960a3c0b48191a74898256d846263；原完整失败 Library 为 libfile_fde3_f-7ac329d6084c819195957b1185594c7a_8da960a3c0b48191a74898256d846263。

源码与原失败已推 runtime c539c919c81d2b29a4e2d154aebb2077eba24ed9，36 文件/212236 B 全文与 Git blob 回读通过，保留外部父 46a49a107ef27c6b2dd5ac179462b5730adafeae。实际结果 commit、Library 原包与全量回读由本目录的后续保全/发布回执定位。

后续关键缺口是有明确数学合同的原生 proposer 与 planner 接合。数值功能资格、精确约束证书、完整模型保护结果和全局价值准入必须分别成立；本次没有把它们合并成“模型能力提升”。

