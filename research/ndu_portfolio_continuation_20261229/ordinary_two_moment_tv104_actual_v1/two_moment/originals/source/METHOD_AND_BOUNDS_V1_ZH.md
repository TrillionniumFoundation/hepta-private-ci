# 两矩 stitched 核：有限实现与证明接口 V1

状态：SOURCE_ONLY_PENDING_INDEPENDENT_REVIEW。此包新增纯标准库源码，作者未做 AST、导入、测试、候选或参考执行。Runtime 是唯一实际执行者；旧 TV24、旧两矩论文、旧消费者均不修改。

## 1. 此实现恰好计算什么

数学合同为 ROOT 主稿 a57f5b8c9d481da26867a266d7a5a83cd9e99900 与分段补充 2820d4d5855bf5ff46791a3e7ce484a1ec2ab39c；独立理论审稿 9094c556602df74507d17b5b799c9651fd0fe4df 已交 ROOT。该理论审稿不是对此作者实现的独立源码接受。
给定一个声明在数据前冻结的 epoch，目录有 1<=R,J<=4096 个行和函数，0<alpha<=1 为分子、分母各至多 64 位的精确 Fraction。R、J 由完整有序身份 tuple 的长度导出。
epoch额外冻结必填 task_id、encoder_id、model_id、objective_id 声明；它们进入完整目录摘要和每个state/result的来源投影。单个状态绑定该 epoch 对象及一个 row/function 索引。观察为精确整数 u∈[0,D]，D=2^24；它代表 Z=u/D。一次 append 自行计算 u²，不接收由调用者另报的第二矩增量。
状态只保留 N、S1=sum(u)、S2=sum(u²)、最后事件编号与导入前缀标记，不保留无限历史。N<=2^40。事件编号为 0..2^64-1 的严格整数，相对于传入状态严格递增；不要求连续。
导入只核必要代数条件，不验证真实样本、来源、全局顺序或可实现的整数序列。N=1、S1=1、S2=2 即可通过必要矩条件，但不对应一个整数 u 的真实单观测；接口显式保持该限定。
本包没有执行输入函数、encoder、模型或 actor；全部身份只冻结声明，真实函数在观察前确定与访问可预测仍是外部前提。model_id应绑定完整预测生产器bundle，objective_id应区分模型概率报告融合的w、冻结模态偏好eta和另行建模的资源/反馈动作；核心不从字符串推断这些语义已经正确。

## 2. 不可变累计与必要一致性

N=0 必须 S1=S2=0 且 last_event_id=None；N>0 要求合法最后事件编号，且 last_event_id>=N-1，这是存在 N 个递增非负编号的必要条件。
核验 0<=S1<=ND、0<=S2<=D*S1、S1²<=N*S2。全局输入帽还给 S1<=2^64、S2<=2^88，先限幅再进行乘法，拒绝坏输入不会触发无界大数乘积。
append 从一个已验证状态产生新的对象。原对象的私有字段、原 epoch 和所有旧状态均不修改；类型、编号、计数或 checkpoint 拒绝也如此。计算和已发生的工作不回滚。
空状态建立的链标为 LOCAL_APPEND_TRANSITIONS；任意导入建立的链一直标为 IMPORTED_NECESSARY_ONLY，后续 append 不会升级它。记录同时保存 imported_prefix_N 和本地追加次数。
不可变前缀可以被调用者保留，这不授权重放、分叉或多条实际流共享一次置信预算。原始流的唯一顺序、反事实禁止及不可退款的调用账由外层承担。

## 3. 唯一 stitched 半径

N>0 时，j=N.bit_length()-1。目标 T=4RJ(j+1)(j+2)*alpha_den；从 alpha_num 逐次翻倍，直到第一次达到 T，得到最小 ell。源码最多允许 101 次翻倍，不按 N 或 R*J 枚举。
置 Dj=D*2^floor(j/2)，q=ceil_isqrt(ceil(8ellD²/2^(j mod 2)))。q 用一次 math.isqrt 后按平方不足加一，正 q 避免零分母。
lambda=q/Dj，原半径 b=(q²N+8ellDj²)/(8Dj*q*N)，返回 r=min(1,b)。所有量使用整数与 Fraction，没有浮点 log、sqrt 或舍入回 32 位。
对每个固定 j，Hoeffding 指数超鞅及 Ville 界给正负尾各不超过 exp(-ell)。由 2^ell*alpha_num>=4RJ(j+1)(j+2)*alpha_den 和 exp(-ell)<=2^-ell，两矩、两尾、R行、J函数、全部分段的并合失败概率至多 alpha。
该事件控制访问平均条件矩，覆盖所有实际访问次数；访问停止或某次数永不到达不产生虚构观察。前提是本 epoch 的真实数据流、冻结函数及可预测访问条件均成立。
此核心只选这一套 stitched 方案，没有免费取旧逐N方案与它的较小半径，也没有悄然增加第二份 alpha 事件。跨epoch的并集预算由外层累计各alpha，不需要事件独立；新对象或同名标签不支付这项预算。

## 4. 精确矩区间与 UNKNOWN

hat_mu=S1/(ND)，hat_nu=S2/(ND²)。必要代数条件保证 0<=hat_mu<=1、hat_mu²<=hat_nu<=hat_mu。
输出 [max(0,hat_mu-r),min(1,hat_mu+r)] 与 [max(0,hat_nu-r),min(1,hat_nu+r)]，端点都是精确 Fraction；未再次量化。
N=0 返回 UNKNOWN_NO_OBSERVATIONS，经验中心、半径、tilt、两条区间与 stitch 结果全部为 None；另外声明变量先验范围 [0,1]。不造中心 0、半径 1 或已观测矩。
数学上这是条件于假设的访问平均矩包围。future_moment_drift、cross_epoch_alpha_total 保持 None，绝不把未知漂移或累计失败支出填成 0。
此核尚不计算矩域极值中的连续平方根、F、h 逆、DAG 传播或 P256 接线。已有两矩极值定理是下一层依赖；本包不把任意函数置信区间冒充一个共同固定的连续策略律集合。

## 5. 整数宽度与严格端点

u=D 本身需 25 位；N=2^40 需 41 位。合法 S1=2^64、S2=2^88 分别需 65、89 位；S1²=N*S2=2^128 需 129 位。
j<=40，T<2^101，最小 ell<=101，最后翻倍左端<2^102。radicand<=808D²<2^58，q<=29D<2^29，Dj<=2^44（端点需45位）。
原半径分子<=1649*2^88<2^99，分母<=29*2^111<2^116。代码保存全部原分子/分母及最小 ell、q 的有关整数，不用 hash 替代数值。
hat_nu 的分母至多 2^88，r 的分母小于 2^116。直接相加的共同分母小于 2^204，未裁定的加法分子小于 2^205；交 [0,1] 后端点既约分子不超过分母。这是显式数学表达式的保守界，不是对 stdlib/hash 内部每个机器操作的测量。
work.max_admitted_input_bits 只统计已经通过入口检查的整数参数，不宣称观测全部中间量；129/205 位界来自本段证明。
现有 32 位通用 Fraction 消费者不会因此自动接受这些区间。未来 P256 扩展仍需独立准入与向外传播，不能截断输入。

## 6. 有限操作、留存与下一步

每次 public 调用要求新的 caller-owned work 字典和同步 checkpoint。所有实际 checkpoint 尝试、平方根调用、显式 Fraction 构造/加减、哈希更新及完成的 append 算术都有有限字段；这些是命名操作计数，不是全 Python 指令或 CPU 费用。
最后 checkpoint 在返回之前；它失败时 completed=False，原异常对象原样抛出，原 work 仍在调用者手中并尽力附到异常。已完成统计、stitch 和矩区间投影保留，不重算来制造失败原件。
单次最大 checkpoint 数：freeze_epoch 为 R+J+2<=8194；empty/import 各4；append 为6；非空 enclose 为 ell+6<=107，空 enclose 为4。
外层须累计多次调用的 work、实际时间和存储，提供统一截止及原件收束。核心不设置新时钟，不以独立 work 对象暗示全局预算已经共享；checkpoint 回调本身的时间由外层控制。
随附 8 个普通 unittest 行为组源码，共固定 51 个 public API 调用位置（25 次预期成功、24 次域/类型拒绝、2 次注入 checkpoint 异常），非空数值边界调用合计4次整数 isqrt 尝试。它不是新的通用资格或原件留存框架，尚未执行。
独审应先核源码及有限合同，再由 Runtime 决定已有监督入口下的一次具体绑定。实际统计覆盖、真实数据校准、自然任务净收益和 HIA 性能均未由本包取得。
