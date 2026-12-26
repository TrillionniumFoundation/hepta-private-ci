# 并发 49d 成果与本线 F64 成功点的范围核对

本次只读 `hepta-private-ci` 的固定提交 `49d379a87dd152735ec2e8237876ca50275c5e3f`，以及它引用的 `hepta-runtime` 固定提交 `818af98c1c2d1bf4d707b254f991ddac20853739`。核对公开原源码、协议和实际结果，没有重新运行其数学检查、原生 kernel、模型、求解器、Actor 或 DAG。源文件固定身份与数值摘要见 [PARALLEL_49D_SCOPE_REVIEW_PUBLIC.json](PARALLEL_49D_SCOPE_REVIEW_PUBLIC.json)。

## 1. saved-H 顺序头的全部 F32 Q147 排除

原 [qualify_bound.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49d379a87dd152735ec2e8237876ca50275c5e3f/qualification/wsp_currenth_seq48_allf32_20261220_6016/qualify_bound.py) 与 [RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49d379a87dd152735ec2e8237876ca50275c5e3f/qualification/wsp_currenth_seq48_allf32_20261220_6016/RESULT.json) 的实际合同同时限定：

- BP4 Belief 与 body 固定，输入为原 2288×48 保存 H；全部 109824 个 H 字均检查过界。
- 三个 continuation 头，每头 48 个 F32 权重和 1 个 F32 bias，共 147 个 F32 字；在原中心 R 的完整 196 头半径 4 球内。
- 原 99 个正权重比较、原动作标签、mask 和 lower-index tie；终端分数采用原 50 个实际保存行的 F64 字，STOP 为零。
- 算术仅为已资格 HIA sequential48+bias：F32 精确提升 F64，48 次独立 RN64 乘与49次独立 RN64 加，固定舍入/渐进下溢合同。

源码对任一球内候选使用每坐标 `|Q_j|≤max|R_Q|+4`，从而 `S_max=49(max|R_Q|+4)`。统一绝对舍入误差使用 `gamma_100 S_max` 加渐进下溢项，再用原正乘子对误差加权。保存结果的统一单 Q 误差界约 `2.362144159771799e-12`，扣除误差后严格余量约 `0.016144334932309906`，精确余量和平方比较均通过。

这能排除该固定合同中的全部 F32 Q147，不能扩大为现有 BLAS 的全候选界或完整 Actor 排除。原结果也明确将这些扩大声明置为 false。该事件实际 wall **8.968816057000367 秒**、CPU **0.5857755330000001 秒**；新增 H、head、Actor、sigmoid、DP、LP、native、编译、训练、权重修改、lambda 求解均为 0。它引用以前的原生资格，不应再次计作新 native 调用。

## 2. 实际 50 状态的共同终端偏移为空

原 [commonc50.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49d379a87dd152735ec2e8237876ca50275c5e3f/qualification/wsp_currentq50_commonc_exact_20261220_6016/commonc50.py) 只研究一维分数族：`q'_4=q4_saved-c`、`q'_5=q5_saved-c`，而 `q'_0..3` 完全不变。没有把它等同于修改原模型某个现成参数。

全 50 行、190 比较均被检查，产生 48 下界、70 上界和72个与 c 无关的比较；独立比较全部通过。交集的最紧闭下界为 `1334318863043599/72057594037927936`，最紧开上界为 `-3204845984023333/18014398509481984`，下界严格大于上界，故这一理想实数分数族无共同可行 c。原 [RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49d379a87dd152735ec2e8237876ca50275c5e3f/qualification/wsp_currentq50_commonc_exact_20261220_6016/RESULT.json) 没有选择 c、创建 checkpoint 或声称 F32 部署不可行。

worker wall **0.04559865099872695 秒**、CPU **0.041131368 秒**；[外层 supervisor](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49d379a87dd152735ec2e8237876ca50275c5e3f/qualification/wsp_currentq50_commonc_exact_20261220_6016/SUPERVISOR_RESULT.json) wall **0.5510512879991438 秒**。worker 已位于外层时间窗内，不能把两者相加。新增模型、DP、优化、head、HIA common_reference 和权重编辑均为 0。这不是一般 Q147 编辑或 Belief 编辑的不可行证明。

## 3. HIA 新 interval planner 的 24 次有限原生资格

核对了 [实际 QUALIFICATION_RESULT](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818af98c1c2d1bf4d707b254f991ddac20853739/experiments/weight/hia_terminal_common_interval_20261220_v1/qualified_native_v1/QUALIFICATION_RESULT.json)、调用终态、`common_cases.py`、独立整数 `common_reference.py` 以及 driver 中的完整逐例调用/验收路径。

该 kernel 编译给定保存分数的精确区间和有限 F32 可表示集合。24 次固定合成功能例包括19语义例、5拒绝例；19份独立整数参考与实际输出除有界搜索步数外的完整 21312 字节相等，拒绝例要求全部输出未改，并核对输入、canary 与浮点控制字。实际一次 assembly、一次顶层 emission、一次 compile wrapper、一次实际 link、一次 ELF load、24 target 返回；辅助 `fegetenv` 72 次、`fesetenv` 24 次另计。

实际 launcher wall **22.757059127001412 秒**，其 child-group wall **18.984330224000587 秒**。wait4 完成子进程 CPU **4.792585 秒**，launcher 自身 CPU **2.824298 秒**；worker 自报自身加回收孩子 CPU **4.696143 秒**是另一观察口径，不能再与 wait4 重复相加。ELF 129576 字节，SHA256 `89add1cd5096646e00d2ec6a3b6ea22de3c463c36478e73623fa7bdfe2e34786`。

实际真实 50 状态 native 调用仍为 0，模型、Actor、DP、优化、权重修改均为 0。24/24 是有限合成合同的函数验收，不是全输入形式证明、完整编译器细化证明或模型质量资格。本次只读审阅也没有独立重跑这些24例。

## 4. 为何与 Q147 F64 价值改善不矛盾

| 维度 | saved-H F32 排除线 | 本线已验收 F64 点 |
| --- | --- | --- |
| 冻结合同 | BP4/body、原保存 H 和原动作标签 | R3 Belief 与上游，原 reference-safe 价值合同 |
| 状态域 | 原 2288 标签及99个支持比较 | 33 已曝光设计世界、13452 状态；19943 原比较加16目标/路径比较 |
| 参数与算术 | F32 Q147，已资格 sequential48+bias F64 运算 | F64 Q147，原始 Actor 执行和完整双 law 价值递推 |
| 验收目标 | 全部指定标签可实现性 | reference 全状态不减且固定目标 root 严格改善 |
| 证明/实验结论 | 对该指定合同的全候选排除 | 一个具体冻结点通过 exact+Actor+DP |

名字相同的 Q147 或半径4并不足以把两套合同视为同一个问题。本审阅没有另行比较两套 Belief 或半径中心的全部原字，因此不声称已测得它们逐字不同；关键是已冻结的数据域、目标合同、算术和待证明命题本来就不同。本线也未宣称匹配旧2288全部标签。仅说“一个F32、一个F64”会遗漏这些更根本的区别。

共同 c 排除只针对两个 terminal 同时平移且其余四分数固定的一维族。本线修改三个 continuation 头的147个系数，终端和 Belief 保持 R3；产生的状态相关变化并不属于那个一维族，故不受该空交集结论排除。

## 5. 33 世界独立重计数的正确计量

49d 中的 [verify_retained_bytes.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49d379a87dd152735ec2e8237876ca50275c5e3f/qualification/wsp_parallel_fixedpoint_recovery_20261220_6016/verify_retained_bytes.py) 校验本线 7.27MB 包的146份 manifest 绑定文件、独立准备ZIP和manifest，总148成员，并重计33份保存摘要。它正确重现 reference 的20改善/26884相等/0下降及7个动作变化，但没有重算原精确约束、模型或DP。其回执未给独立 wall/CPU，记为未提供，不记为0秒。

本线随后另对26904个保存值对做了精确审计，明确两个 root-law来自一个世界；该审计另有6.46069秒回执，详见 [世界与成本补充](WORLD_AND_COST_ACCOUNTING_ZH.md)。上述并行研究成本不并入本线十事件756.851秒，也不能遗漏于全项目成本叙述。
