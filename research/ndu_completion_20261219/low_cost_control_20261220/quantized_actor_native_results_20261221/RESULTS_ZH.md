# 真实 96×3 HIA 整数 actor：18 个固定 profile 的完整资格结果

本次唯一正式执行通过：外层进程、科学 driver 和 55 个独立受管阶段全部真实退出成功，最终 `ECHILD`、`observed=[]`、`output_complete=true`。18 个保留 actor 均生成并运行了自己的 HIA 有号整数点积工件。全部 792 条实际路径中的 1,318 次控制调用通过严格动作判据，与同一已访问状态、同一菜单下的三个动作参照均无差异。原始终态、逐项计数和完整文件身份见 [RESULTS.json](RESULTS.json) 与 [RAW_RUN_MANIFEST.json](RAW_RUN_MANIFEST.json)。

这次执行完成的是固定微型模型的原生控制组件及单路径资格。数据范围只有已经使用过的两个训练输入，生成器仍使用 F64。没有训练、标签评分、新验证集评测或部署加速测量。

## 1. 冻结与真实执行

科学源和完整冻结发布在 `c4af43003921c5f4a7635deeb09b907d2fe5b01e`。[固定资格协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c4af43003921c5f4a7635deeb09b907d2fe5b01e/research/ndu_completion_20261219/low_cost_control_20261220/quantized_actor_qualification_20261221/PROTOCOL.md) 预先限定了全部 actor、输入、预算、算术 fixture、独立阶段顺序和首次失败停止条件。

| 项目 | 实际结果 |
|---|---:|
| source freeze | `69e6ab9eddfd4d0848aa312b3c8173c2f9fde87b583c9edf463e9fc8720c84d5` |
| native 七源 freeze | `5f3f128c3ba6ea985336e02699984f202847f8d046d5764351d11bab7dbc3071` |
| 前后保持一致的身份 | 129 项 |
| 实际工具、outer、driver 退出码 | 全部 0 |
| 独立 owned stages | 55，全部完整成功 |
| 最终后代收尾 | `ECHILD`，`observed=[]`，`live_polls=0` |
| outer 的完整墙钟 | 164.471616 秒 |
| 外部进程收集器墙钟 | 164.767958 秒 |
| 自动重试 | 0 次 |

执行前只 fetch 固定研究分支以读取发布对象，没有 checkout/reset。新外层逐字节比较发布 commit 中的 16 个科学源/冻结文件；最终收尾后只重新读取字节，没有创建新的检查子进程。

## 2. 四层工作量分别闭合

| 层次 | 实际执行 | 通过的必要条件 |
|---|---|---|
| 真实常量构建 | 18 个 profile，各 object/shared 两种构建，共 36 次 build API | 固定 Hepta `a2bc7dd6d479ca667098b83bc4c9fcce87e92580`、GNU ld 身份、完整 profile、对象/共享工件一致性 |
| 真实整数核 | 4,104 次调用：3,564 正常、540 明确拒绝 | 完整 u64 ABI 状态、逐整数输出、逐步容量界、成功/失败字节保持 |
| 算术与菜单 fixture | 1,447 项：978 输入、414 动作、55 责任菜单 | 独立 RNE 期望、T−1/T 严格动作边界、合法 mask、288/576 已付费用之后的预算菜单 |
| 实际生成路径 | 1,080 请求：288 提前拒绝、792 实际路径 | 真实层/native 调用观察、选择的 refiner、576 责任、实际费用、STOP、同概率 RNG 回放 |

18 个 profile 分别对应 raw/pre、三个 seed 和 confidence/state/blind，产生 18 个不同 SHA 的共享工件。整数核使用预先准备的有号 i64 权重与偏置、共同输出尺度、逐坐标输入界和 checked 乘加。构建没有执行生成的核；每项整数资格在独立 wrapper 实际退出并取得最终 `ECHILD` 后，才向路径阶段提供工件身份。

输入只从 retained `train_inputs.npz` 的 x/id 成员解码前两行，id 为 1059 和 205。15 个预算为 `5791,5792,6080,6367,6368,10143,10144,11871,11872,14783,14784,15071,15072,18000,36000`，每个均使用 physical 和 virtual18k 坐标。不同配置共用预定 seed 配方，不把这 792 个耦合执行视为 792 个独立统计样本。

288 次拒绝对应 B<6368 的四个预算，均发生在任何该请求的 generator Linear/native 调用及采样之前；它们没有输出 payload。每个 path worker 的冷装载仍真实解码 joint.npz 的全部 20 个数组，包括未执行的旧 actor 层。报告记录了这一装载范围，不将它写成“只加载使用到的层”。

## 3. 动作、路线及未覆盖分支

| 路径观察指标 | 实际值 |
|---|---:|
| native 控制调用 | 1,318 |
| 严格动作判据通过 | 1,318 |
| 与同状态旧 F64 softmax 动作不同 | 0 |
| 与同状态 F64 直接 logit argmax 不同 | 0 |
| 与精确实数线性动作不同 | 0 |
| 模糊 margin 的实际 F64 回退 | 0 |
| 超出 r 快域的实际 F64 回退 | 0 |

上述三个参照都使用本次同一 feature vector 和同一个 **576 责任菜单**。结果不等同于与旧 288 责任策略的整个输出分布相同，也不形成全部输入的旧 F64 行为定理。严格动作判据的数学对象仍是精确实数线性 argmax；本次没有比较或保持 softmax 概率。

| actor 家族/arm（合计三个 seed） | 实际路径 | STOP | T | TI | native 决策 |
|---|---:|---:|---:|---:|---:|
| raw confidence | 132 | 24 | 108 | 0 | 240 |
| raw state | 132 | 24 | 108 | 0 | 240 |
| raw blind | 132 | 24 | 108 | 0 | 240 |
| pre confidence | 132 | 112 | 20 | 0 | 152 |
| pre state | 132 | 40 | 87 | 5 | 224 |
| pre blind | 132 | 42 | 84 | 6 | 222 |
| 合计 | 792 | 266 | 515 | 11 | 1,318 |

本次真实路径没有访问 I、IT，也没有触发实际 F64 回退。这些覆盖缺口原样保留。菜单和阈值 fixture 中出现的相应数学状态，不能替代未访问的整路径或回退执行证据。

## 4. 费用与资格诊断分开计数

792 条完成路径的策略费用合计 **6,704,256 Linear MAC**。其中生成器为 6,324,672 F64 Linear MAC，控制核为 379,584 有号整数 Linear MAC；策略 F64 回退费用为 0。实际观察到 4,242 次 generator Linear 调用。

| 费用来源 | 算式或计数 |
|---|---:|
| 所有实际路径的 draft | 792×5,792 = 4,587,264 |
| 实际 T refinement | 526×3,200 = 1,683,200 |
| 实际 I refinement | 11×4,928 = 54,208 |
| native actor | 1,318×288 = 379,584 |
| 路径额外 F64 动作诊断 | 379,584 F64 MAC |
| 路径整数 oracle | 379,584 个整数乘累积 |
| 路径精确 dyadic oracle | 379,584 个有理数乘积 |
| 路径 RNG 诊断回放 | 1,318 次 categorical draw |
| 整数资格的正常核计算 | 3,564×288 = 1,026,432 整数 Linear MAC |
| 整数资格的独立参考 | 1,026,432 个 Python 整数乘累积 |

两个阶段共调用 HIA 导出函数 5,422 次，其中 4,882 次进入正常点积，540 次在拒绝检查中返回。拒绝的 dot MAC 为 0，其 ABI/域检查、FFI 和记录工作仍有真实费用。

这里的 Linear MAC 和各类参考乘积不是硬件指令、全部 FLOPs 或全部工作量普查。格式重算、编译、特征检查、非线性函数、量化/packing、身份哈希、RNG、JSON 与 I/O 均进入对应实际墙钟。纯 FFI、choose、路径、stage 与 outer 窗口互相嵌套，不能相加后声称得到另一项总时间。

## 5. 这次通过的范围

这次补上了“真实训练常量 → HIA checked i64 核 → 已绑定 loader → 真实单路径”的实际接线，全部 18 个固定 actor 都有完整构建、整数资格、路径原件和已闭合的生命周期。输入转换、menu/动作判据与必要的 F64 回退仍位于 Python；生成器的神经层仍为 F64。它没有新增训练、NDU 质量评测、unseen cohort 证据或全模态大模型结论。

整路径资格包含独立诊断、事件 fsync、完整工件核验和额外 RNG 回放，不能解释为部署延迟。此次也没有执行与 F64 dot→argmax 的独立性能对照，因此不报告 HIA speedup。

## 6. 原件身份与后继审计

完整运行有 1,051 个 manifest 成员、81,538,805 字节；这两个数都不含顶层 manifest 自身。顶层 manifest 为 188,061 字节，SHA `c1689a6d26cc8fb101eb26399990774c1e9c4554d5930812825a0a161f9a5568`。RESULT SHA 为 `e758b752a9d906d893271d1cb6be6a8166eac53d0f519aaeb23f762b7bc543ab`。

进程收集器的 `OUTER_TERMINAL.json` SHA 为 `f1d7748fbaac156a6c08a8b1c696d86ee284b90211e4dd45e51a3b5760f77e90`，其 manifest SHA 为 `659d5a4e8e3dcb8efd4ee13bd9cb944f43504593f6e6033062cb6230c71ec21f`。公开投影只保留身份与计数；私有绝对路径、完整命令和原始执行日志留在完整原件。

[summarize_results.py](summarize_results.py) 仅校验所读终态文件的身份并相加保存的计数，实际 exit0，未重跑模型、native 或编译。这份摘要不是独立算术重审。后继独立审计所需的 schema、字段与路径见 [AUDIT_SCHEMA_ZH.md](AUDIT_SCHEMA_ZH.md)。
