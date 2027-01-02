# 有界信息集问题与完整有限枚举 oracle：SOURCE_ONLY 合同

## 1. 本次交付

新增 information_partition.py、information_oracle.py、qualify_information_partition.py 和固定 INFORMATION_INPUTS.json。
原 finite_terminal_control.py（e794f2888901e088dd6d03d7b705d2129dd5a4b9）及 finite_terminal_reference.py 全字保留。
不修改或重放原 fully-observed/contact 七例；未导入或执行新候选、资格、模型、H、Rust或CI。

本功能解决声明信息集下的动作一致性；它不证明输入生产者真的有这些观察权限，也不把声明净终值当已结算费用/实测总体。

## 2. 实际 API

InformationProblem(tree, node_information) 是冻结dataclass。
tree仍是原Problem，先复用原admit检查完整有限树、正概率、唯一parent、原支持和算术域。
node_information是与原节点等长的tuple；Terminal必须对应None，Branch对应非空且不超过64字符的信息集ID。

InformationOracle(problem, max_policies, max_calls, max_policy_evaluations, journal) 一次性准入。
同一对象的所有后继查询共享一个原Arithmetic，256bit/250000受检算术门不重置。

四类查询：
- moment("mean_min")；
- moment("mean_max")；
- moment("second_max")；
- center(eta, scale)，eta为共同支持内的精确Fraction，1≤scale≤64。

返回普通dict，包括精确value、完整assignment、逐节点choices、完整law_return和选中枚举下标。
全部physical_information_admitted/physical_law_admitted保持False。
没有文件、网络、数据库、owner CAS、参数变更或CURRENT写入。

实例只支持串行、非重入使用；不宣称线程安全。外部不得修改所属journal、partition或Arithmetic再继续比较。
任一准入/查询失败将实例置FAILED；之后不会继续枚举或把部分结果当精确oracle。
未来contact接入必须使用同一已准入实例和同一Arithmetic，不能每个中心重建对象以规避总工作门。

## 3. 信息集准入

所有同一信息集成员必须有完全相同的动作标签集合；动作名字已由原admit要求唯一。
不同节点内部的动作顺序可以不同，新层按标签映射回各节点的动作下标，不能要求“同一数组下标”代替同一动作。

唯一parent树给每个节点唯一原历史。新层沿该历史保存此前的信息集ID与已选动作标签序列：
- 相同信息集不能在一条历史重复访问；
- 同一信息集成员的此前信息集/动作序列必须完全相同，即所声明历史模型的perfect recall；
- 动作可行集不一致、遗忘自身过去动作或重复访问均拒绝，不自动取交集、拆分或合并信息集。

这仍是对声明信息结构的验证，不验证真实producer对观测的定义、动作完备性、隐藏噪声或费用来源。

## 4. 完整枚举和预算

每个信息集选一个共同动作标签；按信息集首次出现顺序与标签排序完整枚举笛卡尔积。
policy_count为各信息集动作数之积，先算完整基数再开始任何策略求值。
每份赋值映射回全部成员节点，并复用原induced_law得到完整原子及矩。

硬上界：每个问题最多256份完整纯策略；每个oracle最多16次进入查询、总计1024份策略求值。
首次预算/参数拒绝可另留一个attempt，故call记录最多17条；失败后不再追加查询。
调用者必须显式给更低或相等的max_policies/max_calls/max_policy_evaluations。
每次查询先确认完整policy_count都放得进剩余策略工作预算；预算不够则整个查询不开始。
算术门仍可能在查询中间拒绝；此时保留已经进入的策略、原law/算术前缀和首错，不返回精确最值。

center复用原terminal_utility并加同一辅助常数；不调用旧bellman、solve或root。
moment和center都遍历同一准入策略类，不对不同目标临时改变信息集或可行动作。
平局按固定枚举顺序选第一项，不依赖dict的非声明顺序。

复杂度随完整策略数增长；这是明确指数规模的有限枚举，不声称大POMDP高效。

## 5. 固定新功能菜单

| 行 | 类型 | 关键辨别力 |
|---|---|---|
| HIDDEN_LABEL_ALIGNED | 成功 | 7节点隐藏状态，同信息集按标签统一；两个节点动作数组顺序相反 |
| VISIBLE_SINGLETON_INFORMATION | 成功 | 同一7节点树，仅改为可辨认单节点信息集 |
| ACTION_LABEL_MISMATCH | 准入拒绝 | 同组成员动作标签集合不同 |
| REPEATED_INFORMATION_VISIT | 准入拒绝 | 3节点同信息集重复访问，动作标签相同 |
| FORGOTTEN_OWN_ACTION | 准入拒绝 | 同组成员此前分别选择left/right，未重复访问信息集但违反perfect recall |
| POLICY_COUNT_CAP | 准入拒绝 | 全部结构合法，完整策略数2超过显式cap1 |
| WORK_CAP_AFTER_ONE_COMPLETE_CALL | 工作拒绝 | 先保留一次完整center，再因总策略预算不足拒绝下一moment |

前两行各请求三个矩和一个center；工作拒绝行仅请求center及一次预期拒绝moment。
预声明计数：7次constructor尝试、3返回/4拒绝；10次oracle尝试、9返回/1工作拒绝；26份完整策略求值。
独立reference对26份固定原子law求矩、8份中心求G；没有root或旧solver/Bellman调用。
所有数字是SOURCE_ONLY预期，不是已观察实际。

隐藏行的三矩均为1/2，center(eta=1/2,lambda=1)值15/32；
可辨认行的矩为0、1、1，center值31/32。
固定law/赋值/节点choices/原子均在输入中明确列出，资格会逐项比较，不只检查返回了一个通过布尔值。

原输入、返回或拒绝、所有candidate journal、独立reference和检查结果都先附到report再断言。
工作拒绝必须保留之前完整返回；不把拒绝行当成功最值。

## 6. 与实际运行的边界

本包没有运行任何新资格，也不包含复用旧运行身份的请求。
后续唯一owner应冻结本包源/输入/实际Python，使用现有完整typed保留机制保存report及原双流；新journal只新增普通dict/tuple/Fraction和原Problem等类型，不需要把新InformationProblem对象当未知返回对象保留。
构造输入的原Problem与node_information已在准入journal逐字结构保存。

本次固定菜单最多7个独立Arithmetic实例，因此候选硬算术总上界是7×250000；不能把每实例250000说成全菜单250000。
三次成功constructor的声明总策略预算分别8、16、2，合26；四次准入拒绝都在策略求值前。
资格/物理owner的CPU、内存、文件与完整输出上界仍需在首次执行前由root按此固定菜单绑定。
不得在未运行时把下文预期计数、source pins或静态公式称为PASS actual。
