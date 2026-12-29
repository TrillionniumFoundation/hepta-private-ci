# 固定隐藏 law 向量承诺：实施合同

状态：证明及可直接实现的算法接口；尚未编写或调用新科学模块／资格入口。旧 nominal promise 与 robust 源不改动。科学源须独审、完整发布，再第一次资格。

## 1. 类型及身份

| 类型 | 必需字段 |
|---|---|
| FixedLawFamily | 有序唯一 law_ids、各完整 law 身份、根 active_ids、固定精确 nominal initial weights |
| History | 可见历史及父 action/event 身份、推导的 active_ids、名义历史质量或显式零质量扩展、固定偏好状态 |
| Continue | 共用 action_id、local work、有序事件、每个 active law 的概率行、可见分支成本因子、全部可能 child |
| Stop | 共用 action_id、local work、每个 active law 的 terminal moment、完整名义条件 terminal utility及来源 |
| VectorRecord | family/history/action身份、有序 law_ids、精确矩向量、名义utility、最大work、全部child见证 |
| VectorPromise | 同family/profile/history、精确active_ids、各分量上限、remaining work |
| Selection | 完整共用记录及逐分量检查；无解与资源失败分开 |

候选有限上限：K≤4、二元事件、depth≤4、nodes≤31、actions≤3、records≤20000、Fraction分子/分母≤4096bits。不是既有资格结果；正式源冻结时最终确认。

## 2. 第一名义kernel调用前检查

从根沿拓扑推导active集合，不信任独立child mask。每个父active law要有精确和为1的概率行。inactive law不参与该历史，首实现宜拒绝多余坐标。child存在当且仅当父active law中至少一个给事件正概率；child标签必须等于推导有序子集。

正概率θ项必须读同名θ的child值；零概率项不读取缺失坐标。禁止按数组位置误配不同law、循环／合并／不可达历史、law专属私有动作和遗漏名义零但风险可能child。law/费用/终端/预算/资源先验均在kernel前检查。

## 3. 精确组合和完整枚举

backup_vector(parent_ids, probability_rows, costs, children)：

    for theta in parent_ids:
        total = Fraction(0)
        for event in ordered_events:
            p = probability_rows[theta][event]
            if p > 0:
                require theta in children[event].law_ids
                total += p * costs[event] * children[event].moment(theta)
        require positive_and_within_rational_limit(total)
        return_coordinate(theta, total)

不跨θ取局部最大。work取全部非空active child的最大值；child从父集合收缩，故不含跨law虚构路径。

每个可行STOP生成一条记录。继续动作对每个required child递归枚举cap B-w，再取child记录笛卡尔积，组合完整向量、名义utility、work和见证。某个required child无解则该动作不能生成记录。root逐坐标筛选后取名义utility最高、精确数值平局固定序号最小。记录上限耗尽明确失败，不能返回部分frontier误称最优；首实现不做浮点支配剪枝。

## 4. 完整名义law、执行与重规划

保存精确 qθ(h)=αθLθ(h)。qsum>0时按当前q条件化，子qθ'=qθpθ(e|h,a)。不能每层重用initial α，不能平均各θ已非线性递归的utility。

terminal需完整名义条件目标／输出law，或由独立原子构造验证来源的固定terminal value；外部矩向量不自动确定一般NDU terminal。qsum=0但active非空时需固定bookkeeping extension，正支持必须包含在active child中，不能称其为真实posterior。

拟复用weighted_implicit_feedback.py，SHA
12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd。
保留原child box、固定系数、当前费位置、零事件合同；不重跑原scalar资格。风险矩可能大于1，不能当作该utility box中的数值。

follow_visible返回完整child见证及其vector promise/remaining work。active空的实际事件是law-contract violation，不能临时造child或重新置满Θ。

replan绑定同family/profile/history，保留全部active θ，逐坐标满足携带阈值与work，把合法child承诺继续传递。不能把根基线阈值复制到child。名义utility不降还需要固定条件law/偏好和单调kernel，以及新局部utility不低于原见证；风险通过本身不意味着名义utility通过。

## 5. 后续独立资格设计

尚未执行，确切矩阵/计数/阈值待完整源码后预注册。

独立oracle使用每个固定θ的完整有限atom table，Y与潜在观测在请求内固定。未执行观测只积分，不收费。逐θ在完整原子上执行共用策略，求Fraction净矩与最大实际work；不用生产backup_vector。名义oracle将初始α加权原子先合成一个joint table，再条件化递归。

覆盖单law退化、相同支持、active收缩、部分共享支持、名义零但风险可能、不同分支费用、稀有正概率。必须保留以下负例：

- worstM (1/10,9/10)→(1/5,4/5)不能替代逐law检查。
- 00/11两个固定law不能拼出01。
- 两个STOP不能为隐藏θ各选不同动作。
- 平均各law terminal CE不是混合law terminal CE。
- law坐标换序、删去仍可能law、重新引入已排除law。
- C=2、根承诺1/2、child承诺1/4时，child不能改用1/2并按根阈值验收。
- 真正替换合法child见证后逐law根矩仍受保护；非法拼接的失败保留。

完整发布及首次释放前科学运行数为0。第一次结果／失败、源、原子、全部策略、逐项前缀和真实计算成本都须保留。

## 6. 与现有切片的区别

沿用nominal promise 9733331d821574d7f718f61cf384b88b87ac04c9的完整策略/scalar promise思路。robust候选c94ec7488aa793fccf8c6cfeed8e81b7692184d734aea163e5b4953327907d23做局部区间矩形外包；本片保留固定完整law标签及跨历史active关系。

新增合同是逐law风险向量、可见共用见证、固定初始混合的条件化和携带向量的重规划保持。没有概率学习、真实模型训练收益、自然媒体效果或硬件加速结论。

