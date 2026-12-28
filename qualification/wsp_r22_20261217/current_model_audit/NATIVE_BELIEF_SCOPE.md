# Supplied-law native_belief 的能力边界

## 已审原件

CI main **215ae819345d0211b512edcbfbe59a03176ee4b8** 下 `qualification/wsp_analytic_belief_program_20261201/native_belief.rs`，Git blob **2745a673c000300befc107041913521d322ab9a1**、SHA-256 **431498aae7b006b93083a75052fc535701ab477d01cdffd81b32946e80b4aa3e**，10,224 B。本轮只审 source，不重跑模型或原实验。

同目录递归 tree **6dd32b9b4eef2429fce641b5fa03cabac07982ba** 在该 main 只含这一源文件，没有附属完整价值/风险运行结果。因此此审计只能说“该文件及其已审所在目录未提供完整执行证据”，不能由 absence 推断所有历史分支从未做过验证。

## 区间包围的量词

每个 world 读取一套 prior、六张 transition tables、confusion 与 reliability schedule，然后为若干 completed-observation histories 计算 posterior。输入 F64 标量以 point interval 开始，down/up 给每次非负 add/mul/div 作向外一 ULP 包围。除法要求 normalization denominator 的 lower bound 严格为正。

由此产生的是 **在该 supplied 数值 law 下的算术区间**。程序没有将 learned 与 independent 两套 law 组成共同不确定性集合，没有对它们取 posterior hull，也没有识别真实 law 的统计置信覆盖。多个 world 是独立循环，不能等同于同一策略在多个 law 下共同满足约束。源码还依赖 caller 提供有效 stochastic prior/table/confusion：局部有限性、非负性、部分概率上界检查，不等于输入联合满足每行和为 1 的认证。

若要只在两个声明 law 共同认可时切换，至少需要对同一合法信息状态的区间 `[l_L,u_L]`、`[l_I,u_I]` 构造覆盖两者的 hull `[min(l_L,l_I), max(u_L,u_I)]`，仅在 hull 严格位于 1/2 的同一侧时考虑交换。它不是两个区间的交集；取交集可能丢失任一 law，从而伪造稳健性。这只是已声明两-law 家族的局部条件，仍不覆盖未知 true law、奖励非对称、终端费用或完整风险门。

纯数学反例说明单 law 条件的不足：若两 law 给同一终端状态的正类概率分别为 0.6 与 0.4，则依据前者将动作从负类切成正类会改善前者的对称正确率、损害后者。这里是范围反例，不是对现有数据新造或重跑的实验结果。

## terminal words 保留不等于原目标通过

`permute` 只会交换 terminal score[4]/score[5]，要求它们和为 0，保留 continuation score[0..3] 的 F64 words。它既不读到达占用，也不读每根完整收益分布、stored primary 奖励、费用、CVaR5、负收益概率或原组 gate。测试证明完成观测语义、模糊区间不改和词级保留，不能扩写成完整价值/风险测试。

即使在 caller 已验证固定前缀且 terminal 选择机制适合交换的特例中，局部 posterior 排序的改进也必须乘以实际 occupancy，并按原收益定义和原 law 做全根验证。Root 本轮分析的旧投影 family 使用 85→48→4 F64 Belief 分支和 T6 替换，来源为 Runtime **c6e41dde28bf828823ee10dca7d09a13af836209** 与 HeptaTrader **2b5d7ee927d9c2a08498dd2b9aca091ac9fa8f07**；不是本 native_belief 二进制结果。

Root 的保留字段重算已表明该投影 family 有两组 primary 下降、6 根 lower-CVaR5 下降、9 根负收益概率上升，并以精确混合论证排除了统一正采用率。不能把 native_belief 的单 law 区间或 word 保全用于覆盖这些失败，也不能把两个不同程序的结果做成同一次比较。

## 可复用部分及明确缺口

可复用的是 completed-observation 过滤、有界输入/工作量、positive-denominator 条件和保留 continuation words 的候选生成。完整接入需要另加：原 law/clock/state/action mapping 的身份和 stochastic 验证；同一可观测信息状态的跨-law共同候选；完整占用与根分布；原四组 primary、全部 64 根 CVaR/负收益概率门；参数/actor 可实现性；实际浮点执行与 checkpoint 来源；独立质量数据。ES0 在该旧 T6 原合同中仅为报告项，不能事后改成原准入门。未执行这些项时，不能声明未知 true-law 改善、NDU 收益或部署资格。
