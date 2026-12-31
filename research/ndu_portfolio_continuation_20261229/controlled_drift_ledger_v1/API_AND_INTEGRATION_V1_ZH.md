# Drift ledger V1：最小接口与集成边界

状态 SOURCE_ONLY。三函数只操作有限Rust值，不写磁盘、SQLite、owner或Git，不调用模型、求解器或HIA。

## 1. 构造

research_drift_ledger_new_v1(scope, epoch, radius_bits, total_failure_bits, specs)
返回ResearchDriftCreationV1。specs有1–64行，ID严格递增，每行outcomes为1–16。
scope包含task、row_schema、outcome_and_score、sampling_contract四个[u64;4]身份。
它们只用于完整相等比较，不在此认证hash、语义真实性或物理kernel。

构造检查s≤20，逐行width/order，并且恰一次调用原research_failure_allocation_v1检查所有k及总预算。
超预算返回BudgetExceeded，原helper类型错误映射为Confidence(原error)。
成功状态只含全零counts/N/u，revision=0；每行k和全局k_total固定。
只有getter，无公开可变字段、Default/Deserialize、历史导入或更新failure_bits接口。
跨独立实例、重启或新的epoch还需要外部预声明的共同失败预算；构造成功不是新概率预算的自动授权。

## 2. 整表advance

research_drift_advance_v1(old, expected, visit, drifts)返回新ResearchDriftStepV1。
expected必须完整等于old.binding；同revision不同epoch或任一scope字变化都拒绝。
revision_checked_add溢出拒绝，不能回绕。epoch保持不变。
visit为None或一条(row_id,outcome_index,generated_under完整binding)；只接受旧binding生成的观测。
成功只递增该行对应计数与N一次，N在10^9时拒绝新增样本。
None意味着本步没有纳入新的完整样本；是否允许不完整/未揭示观察仍由采样合同决定，本接口不提供missing correction。

drifts必须与完整库存一一同序，不能省略未访问行。
每项(row_id,radius_bits,Some(a)/None)使用同一个Q。Some(a)要求a≤Q，None明确按Q计入并记unknown_rows_mask。
每一行均计算min(NQ,u+Na)，N为本次可能加1后的样本数。
所有域检查在克隆新库存之前完成，旧输入不变；返回成功后由调用方自己的事务机制提交。
未知真实漂移不填0；显式Some(0)的真实性仍需外部证明，不由本函数批准。

## 3. 半径compose

research_drift_radius_v1(ledger, expected, row_id, extra)只读。
它校验binding/行/extra精度与范围后，从私有counts调用原time-uniform核恰一次。
不存在外部statistic参数，不能借公开结果struct伪造过小统计半径。
当前统计结果完整保存在返回的statistic中；其原Kind不被当成半径严格小于1的标志。

extra=(radius_bits,candidate,proxy)只服务临时比较。
两项各为Some(a≤Q)或None；None按Q，来源未知标记保留。两项即使为0也不会写入账本。
N>0一般行返回min(Q,statistic.numerator+ceil(u/N)+candidate+proxy)/Q。
N=0多结果行返回1；singleton返回0；这两种情况仍先验证extra并真实调用一次统计核。
ledger_ratio_denominator在N=0为None，避免制造u/0；其余为NQ，不约分。
如果只考察当前经验模型，调用方须显式给Some(0),Some(0)，不能把缺失项自动解释成0。

## 4. 工作、错误与费用

Creation.work的helper计数为budget=1、time_uniform=0；
Step.work两者均0；Radius.work为budget=0、time_uniform=1。
这些是已返回路径中实际程序调用的固定计数，整数bound是粗源码界；不是动态CPU/owner费用。
错误返回只有确切enum，没有半份ledger、半张策略或伪造的零成本工作回执。
调用方必须在入调用前记录attempt、出调用后记录返回或错误；未到达路径不能填为执行成功。

全部成功结果的physical_cost_ticks=None，execution_authority=DenyAll。
真实预算/收费、漂移有效性、统计观测来源、NDU目标/值、学习更新的安全接受均不由这两个数值helper代办。
旧fixed-n半径函数从不调用；构造只调用它所在模块的预算分配helper。
旧time-uniform函数字节不变，调用的额外非平稳qbar适用性来自单独已审漂移理论。

## 5. 首拒与生命周期

新建先按RowCount、RadiusBits、逐行OutcomeWidth/RowOrder、原budget helper、BudgetExceeded顺序拒绝。
advance按BindingMismatch、RevisionExhausted、完整DriftCoverage/Denominator/Numerator、VisitBinding/Row/Outcome/SampleCap顺序检查。
radius按BindingMismatch、QueryRow、ComparisonDenominator/Numerator，然后调用统计核。
无公开历史导入，所以不存在“任意caller N/u能通过范围门就当真实历史”的捷径。
测试中的私有seed明确是合成输入；生产端不可调用该测试模块。

旧snapshot可被保留和克隆；expected检查只保证与本次传入snapshot一致。
它不是全局持久化防回滚、CAS、签名、执行准入、单写owner或崩溃恢复的实现。
在固定行/结果/评分语义变更时，本版不自动搬移旧counts；需要独立的转移/重校准合同。

## 6. 真实源码集成映射

新增source/research_drift_ledger.rs及对应_tests.rs，目标为codex-rs/hepta-bellman-operator/src同名文件。
LIBRARY_EXPORTS_V1.rs.fragment只列新module与public exports；不可用它覆盖当前lib.rs。
basis/runtime四个旧Rust文件必须按清单逐字存在，模块名research_count_confidence和research_time_uniform_confidence不变。
若目标crate缺少某项依赖，Runtime必须先绑定精确安装/集成版本；本包不声称它们当前已在main或已实际编译。
旧fixed-n六测试、旧time-uniform八测试可以因lib test编译而入二进制，但本次12项过滤不执行它们。
不另加通用runner、不改现有native/NN实验或结果字段。

逻辑状态的保守字段字节数为四份身份128+epoch/revision16+s/k_total2+一个行数1，
以及至多64×(row_id8+width1+k1+counts64+N8+u8)=5907。
这只是明确小整数编码下的字段清单上界；没有实现该codec，不能将它当实际RSS、Rust ABI或完整交付文件大小。
