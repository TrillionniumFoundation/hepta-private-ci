# 有限时域 NDU：逐层图、完整策略区间与实际资格

本阶段把已经审阅的标量 NDU enclosure 接成有界有限 DAG 求解器，并完成一次隔离 ROG 实际门禁。105 个 package tests、20 个有效图和 12 个错误输入全部通过；独立参考枚举了 264 个精确 Fraction 策略和 256 个 Decimal 策略。完整科学资格耗时 4.058883168 秒。原始输出、拒绝日志、独立参考值与封存记录全部随本包保留。

结论限定于本阶段的有限确定图。没有自然模型调用、训练、真实 completion 执行或全模态 foundation model 质量结论。二进制的结果始终带 `DENY_ALL`，不会授予外部执行权。

## 数学及执行含义

每个动作只有一个 count=1 后继，且指向下一层。负整数 tick 费用及 terminal reward 先按实际数学域精确检查，再外向转换；仍沿用原 scalar 的参数和范围门，M≤4。每个动作在下游区间两端调用同一标量 enclosure，逐层构成最优值区间。

选择规则使用动作下端，固定顺序破平局。随后另传播整条实际所选策略的上下界；根损失由“最优值上端 − 所选完整策略下端”外向计算。不能用每个节点自己最优的 continuation 代替实际返回策略的 continuation，也不能把输出区间理解为永远返回 exact argmax。

接口有 40 层（含 terminal）、每层 128 状态、总计 4096 状态、16384 边、每状态 16 动作的准入上限。解析、验证和备份共用 WorkControl，原生入口固定 30 秒和 10⁷ 个累计工作单位；输入最多 2 MiB。计数是实现声明的工作单位，不是全部 CPU、哈希、输出格式化或主机成本。来源/目标语义绑定仍由调用者核对；摘要一致本身不证明 graph quotient 正确。

当前资格使用 7 状态小图，分别覆盖线性、非线性和近似平局。它没有证明所有达到准入上限的图都能在时限内完成。非线性 profile 含 logcosh，但每动作后继确定、方差为零，所以 β=0 与 β=0.1 的真实参考值相同；本阶段不据此声称随机风险分散收益。

## 实际结果及保留的非零差值

| 检查 | 实际记录 |
| --- | --- |
| package tests | 105 / 105；含 6 个本阶段新测试 |
| 有效输入 | 20 / 20 完成并通过全部 state/action/policy 区间对照 |
| 错误输入 | 12 / 12 非零退出；stdout 为空，无部分策略 |
| 精确 Fraction 策略评价 | 264 |
| Decimal 参考策略评价 | 256，100 位精度、每根 280 次二分 |
| 最大报告区间宽度 | 5.717648576819556e−15 |
| 最大根损失上界 | 5.717648576819557e−15 |
| 小图最大累计工作单位 | 10673 |
| 原生模型调用 / 训练 | 0 / 0 |

两个近似平局案例 `near_tie_1` 与 `near_tie_3` 的所选策略真实损失严格为正。完整精确分数保存在 QUALIFICATION 和 ACTUAL_REVIEW 中；返回上界分别为 5.828670879282073e−16 和 6.03683769639929e−16，均覆盖实际非零差值。其余精确线性案例的所选根损失为零；非线性参考在其声明精度下为零。资格没有因近似平局而重新调阈、删例或强求选择 exact argmax。

Decimal 对照沿用预声明的 1e−75 参考计算容差；生产核的外向算术来自既有 scalar enclosure 理论及实现。不能把独立 Decimal 数值对照本身称为新的严格无限精度证明。

## 冻结、门禁和资源

最终源码冻结是 `SOURCE_FREEZE_V1.json`：SHA256 `4cae52500c74400c72fc023c50389639d987b6018707b3796453ea879465f2da`。它列出 13 个本阶段文件、43 个继承科学文件及 71 个构建依赖，共 127 个身份；各阶段运行前后全部不变。

实际顺序为 `just test` → `just fix` → 单独构建 probe → scientific qualification，四阶段 exit 0。fix 后没有重复测试，源没有改变。使用新的独立 target，未复用其他候选的 Cargo target；原 gate、日志和资源回读在 `actual/`。编译为 3 jobs / 16 GiB，科学 child 为 1 CPU affinity / 512 MiB RLIMIT_AS / 120 秒；原生每次 invocation 的内部固定门保持不变。

运输封装会在每阶段 leader 结束或超时后先终止自己创建的 process group，并确认同组 live descendants 为空，再读取日志和源码身份。它依赖冻结子程序继承该组，不声称是任意敌对程序的 OS sandbox。

原生二进制保留在隔离 ROG：23645016 字节，SHA256 `ca7ae31b490aa7e9cde54610768b0a061e97208f978778df01f3949c871e5321`。Git 包只收身份回执，不复制二进制、target 或任何私有输入。

## 原件与独立聚合

`actual/qualification_v1/` 包含 32 个输入的原始 INPUT、STDOUT、STDERR、RUN，以及 20 份独立 REFERENCES。`NATIVE_SEAL.json` 在全部原生输出收齐后、参考值计算前写入；冻结 qualifier 控制流和原封存记录共同保留这一步骤。没有把参考解作为 native 的输入。

`ACTUAL_REVIEW.json` 是额外只读复核：重核 127 个 source identity、各 stage 的 before/after 和日志身份、全部 152 个数值文件、原生输入/输出绑定、保存的独立参考值是否落在每个 state/action/完整策略区间中、全部 β 配对及两个非零 near-tie gap。它不重启 native，也不再求参考根。审计脚本作为 `audit_publication.py` 保留；其本地 ROG 绝对路径是原执行 provenance，迁移重跑需要显式指定新的路径并重新冻结。

显式发布白名单为 `PUBLICATION_MANIFEST_V1.json`。lib.rs 的唯一前置共享 blob 是已发布 policy-interval 阶段的 SHA256 `a2e72a1a34d0d398963fe1aad396a6d6374cb949c86a523d450839b14c59d3be`；既有数学核没有改写。源码、独立资格、证明、机械证据和解释按分组审阅与普通 FF 发布，不覆写任何旧失败资格。
