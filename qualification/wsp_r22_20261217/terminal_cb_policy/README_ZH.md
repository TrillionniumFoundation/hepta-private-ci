# T6 共同 CB 策略的有界精确求解准备包

状态：**源码与构造资格完成，真实 302-role IR 读取及真实策略枚举尚未派发。** 本包由 root 审核后单次执行；没有新神经前向、训练、候选 decoder、checkpoint 修改、生产服务调用或新 holdout。

## 要回答的问题

原有限偏置池无通过者，只能说明该池失败。本包扩大到固定 CB 等价类上的全部确定性终端动作 0/4/5，同时保留原 A 的全部 T6 前缀和原 64 根门。结果分清：

- 数学上是否存在共同 CB 策略通过根风险和四组主值；
- 是否已经证明这个有限策略问题的最优值；
- 这个策略能否由指定 F64 网络和参数预算表示。第三项始终为 UNKNOWN，本包不做权重实现。

THEORY.md 是原样复制的 19,527 字节数学推导，SHA256 为 6941f0c42134bb1b855b02edd42d1de4b6c1eda0b825ffd6e54a0f952c31c547。root 已核对有限阈值 CVaR 析取、类级 big-M、原 A 可不满足 CB 可测性、四组组合与对偶界符号；这是源码范围内的数学复核，不是实际数据最优证明。

## 源文件职责

| 文件 | 职责 |
|---|---|
| PROTOCOL.json | 在真实数据读取前固定源身份、策略语义、拓扑/枚举/算术/资源上限 |
| retained_io.py | 核验旧 source lock 的完整 31 个成员；从已核验字节加载模块；复用原 302-role reader、CB key、完整 law 重构和原评价器 |
| policy_core.py | 精确 Fraction 系数、非负前缀测度、二部图、局部枚举、四组 master 和有理数位数统计 |
| run_policy.py | 创建唯一 evidence、资源和源码门、私有系数/hidden 导出、阶段收据、失败保留 |
| qualify.py | 只用构造输入验证新边界；不读取任何实际科研 input role |
| QUALIFICATION.json | 实际完成的构造资格原件，绑定以上代码及协议的完整 SHA |
| SOURCE_LOCK.json | root 发起实际任务前需要绑定的完整准备包源清单 |

旧科学源固定为 /home/qian-qi/wsp-r22-t6-common-bias-ef7f2d66edc9-v1/source，SOURCE_LOCK.json 的 SHA256 为 69b586a5b2338c3aba503aaa88cfe79a1b2f4faf5dca1b6b717366690458fd6b。它的 31 个成员先全部核验，随后从这些字节编译所需模块，未通过验证的可变路径代码不被导入。两个读取链均有整文件 extent/SHA 和稳定文件身份检查；新源码不能通过旧 Python 模块缓存代替。

## 真实数据 admission

真实入口复用未修改的原读取契约：302 个角色、202,684,069 字节，所有角色一次读取且必须全部消费。它核验旧输入/捕获/owner/manifest 链、原 H49 与 X85、全 15,066 行/4,986 个 CB 类的固定 membership SHA、各类投影输入与旧 hidden48/p/logit 字一致，以及原缓存 output ledger。

旧 projected 的 p/z 仅用于核验已存路由字与动作字：调用原路由函数检查旧数据，不计算新 sigmoid、矩阵乘或新参数下动作。完整 old64 风险分布由原 evaluate_T6_root 在原 A 上重构，包含 T6 前已终止的概率质量和存储 reward 的舍入修正。parent gzip 仅作已有 checkpoint 身份解码，不执行网络。

导出的 64 个正占用类 hidden48 来自原缓存的 IEEE F64 小端字；全 CB 类成员仍全部核对，不能只读取被选中的 64 类再声称完成总 admission。

## 精确枚举与结论

活动类不超过 64；每连通分量不超过 8 类；局部三元组总数不超过 100,000；根×策略检查不超过 500,000。64 类和每分量 8 类已给出更紧的组合上限：局部总数至多 52,488，根检查至多 419,904。

每个分量保留**所有**满足该分量全部根 CVaR 和负收益概率门的 ternary 策略。局部不筛四组收益、不做 Pareto 删除。原 A 在同类中可有不同动作，因此空局部集合不会被“补上 A”掩盖。

全局流程先检查独立局部最大值的一组最小字典序见证。如果四组合计非负，它达到独立上界，因而可证策略最优。如果局部最大值之和不正，能够排除严格改进。其余情况只在全组合乘积不超过 100,000 时完整枚举 master；否则只在局部并列最大值的组合乘积不超过该上限时完整检查这些并列组合。不能闭合时返回 UNRESOLVED 和完整局部选项/上界。

若获得正的最优见证，则另外使用未修改的原 evaluator 对全部 64 根重放，并检查原 summarize_primary、精确总体目标及四组增量完全相同。未活动的 T6 类以公共 STOP 扩展，保存完整 joint-policy 身份。这是抽象策略 law 验证，不是网络前向或权重可表示性验证。

超出拓扑上限会导出已通过 admission 的 IR、hidden 和拓扑后返回 TOPOLOGY_CAP，策略枚举次数为 0。算术、时间或输出容量失败均留下失败/部分证据，不能产生不可行或最优声明。

## 有理数与 HIA 边界

本包只用 Fraction。原收益/占用产生的有理数不一定是 dyadic，不能塞进原 i64 dyadic HIA 核后宣称原生 NDU 执行。

RATIONAL_STATISTICS.json 按字段记录 numerator/denominator 最大位数与非 dyadic 次数；每根主值及负收益约束记录精确系数 LCM 位数，四组与全64目标先按公共 class/action 聚合再统计精确 LCM。CVaR 则记录概率和收益 LCM，以及 lcm(D_mass×D_payoff, den(κ)) 的安全共同整数倍率。后者是充分倍率，没有伪称最小的展开阈值行 LCM。

统计用 LCM 累积上限为 65,536 位；超过后只报已证明的下界与统计未完结，不改变策略系数，也不当作策略无解。Fraction 本身仍遵守协议的 16,384 位分子/分母上限。原子 union 超过原 1458 上限是资源拒绝，不被偷换为原数值风险门不通过。

## 构造资格

14 组实际 PASS，640 次未修改原 evaluator 的完整 law 对照，全部输入为构造世界。覆盖：

- 全 ternary 策略与独立原全 law 的原子表、stored-primary、CVaR、P(R<0) 精确相等；
- 原 A 同 CB 类不同动作、两完整 law、T6 前终止质量、零占用类；
- 正策略最优与原64门复核，以及零目标不能通过严格改进门；
- 2^-2000 正占用边不得删除、9 类分量在策略枚举前拒绝；
- 局部组收益可负而全局补偿、并列选择、需要局部次优的精确 master；
- 非空局部集合但四组全局无解、master cap 必须保持未解决；
- 非 dyadic LCM、负前缀、非法动作、空局部集合；
- hidden 位差/NaN、旧源更改、模块缓存、Python -O 入口拒绝。

QUALIFICATION_ATTEMPT_1.json 保留首次实际结果，QUALIFICATION.json 是其逐字副本。资格约 1.2284 秒；原 302 个科研 input role 读取 0，模型/NumPy/Torch/训练/新 DP 调用均为 0。资格读取的是锁定 source bundle 字节，其中含已发布的路径/PIN/参考结果 JSON；没有解析或使用参考结果数值来选构造测试或参数。该资格不能替代待执行的真实 IR admission，也没有运行旧 SCAN 或旧 native suite。

## 预备执行与资源

命令形式为固定旧 Python 路径、run_policy.py 文件路径和本包 SOURCE_LOCK.json 的完整 SHA256。root 的实际 H 请求应固定这三个身份，使用唯一稳定 idempotency key，且把完整请求、源码与 stdout/status 收据保存。不要对 launch_unknown 另起新 key。

入口要求旧 Python 3.12.16 的原二进制 SHA、CPU affinity 0、六线程环境为 1、nice 至少 15、有效 cgroup 内存上限不大于 1 GiB 与 CPU quota 不大于 1 核。外层任务必须先配置这些资源；脚本会读取当前 cgroup 确认，而不是只回显配置。另有 1.5 GiB RLIMIT_AS、650 秒科学墙钟、700 秒终结 alarm、660/680 秒 CPU 软硬上限和 512 MiB 输出磁盘余量。

输出固定为 /home/qian-qi/wsp-r22-t6-cb-policy-ef7f2d66edc9-v1/evidence，必须新建；已存在目录即拒绝，不覆盖 STARTED/旧结果。所有原数据和源码只读，新的源快照与私有 IR 在本任务目录内。公开汇总保留 scope、身份、计数、上界与状态；原 checkpoint、hidden、逐出现位置系数与私有 joint law 不推 Git。

