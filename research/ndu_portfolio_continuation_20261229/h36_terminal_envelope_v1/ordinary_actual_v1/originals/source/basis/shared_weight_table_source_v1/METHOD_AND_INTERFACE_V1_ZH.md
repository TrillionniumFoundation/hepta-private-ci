# 同目标权重族的一次 N32 构表接口 V1

状态 SOURCE_ONLY：0 AST/import/fixture/原h1/求值/测试/provider/ref。
新增 h36_weight_table_v1 七个生产模块；两父包的所有原件原样保留。
Terminal167=2e54921a7a4b09a851fb4337feb500dee98d1261，N32-167=d8ed70a6093fe2e5bbcd1fc6ef8e04f916e675af。
沿原确定成功 H36 图、同目标 I/S 记录及原 P256/费用合同，只补共享构表与无损接线。

## 1. 最小公共接口

prepare_recorded_family、new_cover、split_cell、prune_cell直接复用原名义类型及原函数。
prepare_shared_table(family, expected_family_digest=..., work=..., trace=...) -> SharedTableSession。
evaluate_point(session, weights, expected_session_digest=..., work=..., trace=...) -> 原 PointEvidence。
sample_cell(session, state, index, weights, work=..., trace=...) -> 原 CoverState。
旧 h36_weight_terminal_v1 默认 sample/evaluate 不替换，调用者显式选择新命名空间。
每个点仍独立完整扫描图并产生完整政策，不以表缓存替代点求值。

Session 只能由内部构造；不接收 caller Grid、任意 JSON 票据或可调 N。
每次核同一 PreparedFamily/Journal/Work 对象及原 (limit,deadline,started)，固定 N32/profile。
expected session digest、原 binding bytes、task/owner/source/model/target/fee/paid-face 字段保留。
Python 私有 token 只约束普通 API，不是恶意调用者认证、并发隔离或真实文件认证。
Runtime 必须外部绑定完整冻结源；常量/摘要不证明执行文件或自然校准。

## 2. 一次构表与失败

先将 shared_table.intent.json 完整原字加入同一 Journal，再进行任何 h1。
intent 后失败或成功都不允许同 Journal 再构表；重复调用在原 h1 前拒绝。
intent 前失败不虚报已开始构表。Journal 是原内存日志，外部持久化由调用者承担。
本版本不建立 durable owner、重启恢复授权或免费重试。

固定33个真实原 causal_information_tree_v1 horizon=1 Problem/Solution。
沿旧 _atomic 的200064预留、原参数、绝对deadline及累计f/e/tree计数，不reset。
完整输入/结果/before/after/delta/primary/secondary/阶段留存，未用手写逆函数绕旧调用。
grid数值fee只把rhs分解为合法terminal/fee；physical_owner_actions=0。
原真实H36服务费用独立保留，数值构表不冒充owner动作或折抵物理费。
session末核11项实际计数等于before加33份delta，tree.solves实际增加33。
以后每点记录真实before/after/delta，末门要求11项不增加；预期0不写成观测。
晚检查失败保留provisional/local return与原异常，returned不得改写为成功。

## 3. 一张表用于全部已准入权重

原exact Fraction完整paid face/epsilon/128bit分子分母和共同分母门保持。
原reader逐元素重算同目标F32记录；Gram、raw terminal、一次tick floor保持。
四个I/S完成mask只改变terminal，不改变h、原费用或状态转移图。
每个完整raw和tick terminal均先核[-4,0]，不靠裁剪掩盖越界。
因此原inverse table对所有已准入w和所有真实剩余槽适用。

S=2^256，T=10^10，g=h^{-1}，h(u)=(1+rho)u+lambda log cosh(u)。
父N32已审grid在[-129/32,0]，保留原数值区间、单调结点、弦/曲率外包围。
新点直接复用原端点索引、shift、除129余数与向外floor/ceil；
不丢弃p=1的原h1区间风险步骤，不添加浮点近似。

每点完整2478节点、7844 service、2415 TAIL。
service的table结果与旧affine结果在同一已完成child.value上求交，
使用同一点的完整child政策版本；不能混用另一w的孩子。
TAIL逐真实剩余WAIT槽反向组合，图内37968 WAIT、完整图45812 query。
current tail_mode独立按binding.slot再加至多36 query，不以node.layer替代实际时钟。
原_path逐槽核原合法动作/费用/child_version，保全完整政策。
下界是声明图可行政策；真实owner额外约束仍须整条核验才可称实际owner lower。

## 4. 误差与同族Cover接线

父结点门eta<=2^128、max_jump<step及曲率整数E沿用。
terminal宽<=1、fee宽<=1和每query端点舍入沿父统一递推：
tick width <=1+36(eta+E+3)。
n=36-binding.slot，Cn_upper取原minus[n].power.hi，且0<=Cn_upper<=S。
raw_lower=tick_lower；raw_upper=min(0,tick_upper+ceil(Cn_upper/T))。
只补一次完整terminal floor，不按mask或时隙重复收费。
代码核raw width<S/1000。所有pair/gap raw单位除S解释，不是费用ticks。
它是声明图数值包络，不是自然校准或真实策略regret。

PointEvidence沿原私有签发门产生；旧Cover的Lipschitz _upper与同点完整政策可继续使用。
新sample只替换内部point后端，旧event/head/commit-last语义不变。
旧/new共用4次point尝试、64次cover事件、32cells，失败尝试不退；
不能给每个后端单独4次额度。原default接口仍原样。
PreparedFamily、Session、PointEvidence均execution_permission=DENY_ALL。

## 5. 无损共享原件

fee按每node WAIT pair再原service pairs排列，共10322×66=681252字节，只存一次。
signed big-endian33端点在原Interval/int/位宽/域门后编码。
每point node保存value pair、compiled terminal pair、selected:u8、version32、
policy_raw长度:u16及完整原字；每action保存raw_lower/raw_upper/value三pair。
其他node/action字段先逐项核等于同family topology/fee及同点child，再用精确引用。
故没有删除label/fee/child/child_version/wait_slots，固定字段共享存储。
currentTAIL独立三pair/真实slot/完整policy在result另存。
metadata reader逐字段重组比较实际对象，属于普通字节检查，不是数值oracle。

全部query_bounds、连续query_index、a-/a+/q-/q+与74个P/S行完整保留。
numeric.json是新明确layout schema，不能当旧JSON rows读取。
旧Cover不解析numeric_record旧结构，使用原PointEvidence数值/政策，因此兼容。
原policy_raw的512硬门和complete bytes保持，hash不替代原字。

## 6. Work与留存

所有stage经原WeightMeter或TableMeter，共享同一个Work、截止和异常类型。
先留实际局部结果再过末check；失败时实际rhs、query/编码prefix、raw与异常保留。
encode预留写入与最终bytes复制；hash按已知实际字节收；
query原2*bytes+4*count以及转交Journal的hash分别计入。
表复用不等于零成本，每点扫描/查询/记录均收费。

完整账见SOURCE_WORK_AND_CAPACITY_V1.json及WORK_BITS_RETENTION_V1_ZH.md。
fresh prepare+table+2point+3cover<=88174833/100M；先前units原样累计。
三点最坏119133361>100M，四次是尝试帽而非完成保证。
全新四点Journal<=103件45776896B；
混用旧大JSON点时<=103件66158592B<原64MiB，所有原门不改。
这些是原字界，不是heap、ZIP或完整传输输入界。

## 7. 普通范围

ordinary8复用原synthetic saved-word fixture，一次33原h1和两个完整点；当前没有执行。
完整h1/grid stdout与两点完整Journal内存断言分开声明，
full_point_journal_delivered=false；不能冒称两点完整科学归档。
没有模型、decoder、controller、owner或自然收益。
两个父来源接受不能替代新共享版本实际；完整输入/ZIP/短墙钟由Runtime后续精确绑定。
旧2MiB input、4MiB expanded、20/5/45秒、AS512MiB未被本包默默放宽。
