# Q3 四 profile 的 HIA Q32 端点 kernel：冻结合同与界证明

状态：PREPARED_NOT_ADMITTED_NOT_EXECUTED。只构造Core JSON、独立BigInt预期与本文；不修改Q3接受门、权重、费用、profile或原保存trace。
Core43bb6ff5b2cb49fa4f6348d141b04a8a8c694b95；workload705465c5faf54c4958562835b425197c3a851314。
当前issued Core artifact SHA3f273509a0c488fd98889cb446a795f03cd30a9b05b7832f5eb45151429fea65，完整831 LF行已正常hia_read，原文Git057c4874d37f9a42ae0bf749680987f18ae1dd97。
catalog61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8。本次只读completed、next_cursor=null；没有unknown重试或新执行请求。

## 1. 精确导出接口与域

Core选hepta.hia.program.v1；两个独立标量export，无调用、循环、浮点、owner、内存读写或分配。
affine_u_q32(xm:i64,xp:i64,right_fee:i64,left_fee:i64,profile:i64,upper:bool) -> i64。
affine_z_q32(xm:i64,xp:i64) -> i64。每个export恰一个标量返回，effects仅trap。
xm/xp为负/正创新分支的Q32 continuation endpoint原整数；fees为Q32 utility费用，profile是枚举整数。
guard为 |xm|,|xp|≤B=2^40，0≤right_fee,left_fee≤F=2^32，0≤profile≤3；Z只检查两个endpoint。
guard全由有符号比较/布尔and组成，先分支再减费/乘加；不对输入做abs或neg，i64最小值也先到bounds trap。
upper须为真正bool；非法类型属接口/admission输入拒绝范围，不伪造为本文数学域trap用例。
每block显式传全部使用的值，跨block不隐式引用；每函数SSA定义名唯一。纯JSON引用检查不替代正式Core verifier。

## 2. 四profile推导

固定Δ=1/64秒、ΔW=±1/8、两chance各1/2；running rate为0。β为0或1每秒，κ为0或1/4每平方根秒。
原隐式步U=(Eξ+ΔκZ)/(1+βΔ)，Z=E[ξΔW]/Δ=4(ξp−ξm)，ξ=v−right_fee。
ell=1+κΔW为1或(31/32,33/32)，非负且均值1；d=(1+βΔ)^−1为1或64/65。
共同右端费用在Z抵消，在U先被ell加权/折现。left_fee在步左侧另扣，不应加入右端再折现。

| profile | (β,κ) | wm | wp | denom |
|---|---|---:|---:|---:|
| 0 | (0,0) | 1 | 1 | 2 |
| 1 | (0,1/4) | 31 | 33 | 64 |
| 2 | (1,0) | 32 | 32 | 65 |
| 3 | (1,1/4) | 31 | 33 | 65 |

令N=wm(xm−right_fee)+wp(xp−right_fee)，D=denom。
Uraw：upper=false返回floor(N/D)−left_fee；upper=true返回ceil(N/D)−left_fee。
Core按当前grammar用trunc0 div和有符号rem：q=trunc0(N/D)，r=N−Dq；floor=q−1[r<0]，ceil=q+1[r>0]。D恒正，无除零或signed-min/−1。
Zraw=4(xp−xm)，无额外舍入。区间调用：U下界用两lo、上界两hi；Z下界用(xm_hi,xp_lo)，上界用(xm_lo,xp_hi)。
不能用两个lo构造Z下界，也不把新left_fee重复减入Z。

## 3. i64界与外向包含

A=B+F=1,103,806,595,072；右费调整值在[−A,B]，单乘项绝对值≤33A。
正权重和≤64，故|N|≤64A=70,643,622,084,608=2^46+2^38<2^47。
权重和≤D，精确N/D在[−A,B]；A、B为整数，floor/ceil仍在此范围。再减left_fee，Uraw在[−B−2F,B]，绝对值≤1,108,101,562,368<2^41。
|rem|<D≤65。两种舍入候选在select前都会计算，但q与最多±1调整远离i64极值；所有sub/mul/add/div/rem均checked。
Z差绝对值≤2B=2^41，乘4后≤2^43。合法域内所有中间量与返回值均有充分i64余量；非法域在这些运算前trap。
这是依据声明Core整数语义及具体源顺序的数学界，不是已经验证机器码的通用refinement结论。
若真实continuation在两Q32区间内，fees精确且同一作用时点，正系数保证U端点包含；floor/ceil每侧增加严格小于2^−32的外包余量。
原raw区间宽δm、δp时，U输出raw宽度<(wmδm+wpδp)/D+2；整数费用平移不增宽。Z输出raw宽度恰4(δm+δp)。
Core不验证输入区间覆盖真实continuation，不授予critic、连续离散化、owner、评分或后端误差上界。

## 4. 冻结512-case workload

严格schema hepta.hia.agent.workload.v1；repetitions=1、warmup_iterations=0；case仅function/arguments/expected。
完整Q3保存trace bde659fce2104c6f545df18b628a7ae7e765ea66：2,151,122 B，SHA bc522600a775e047ad1a3d13fa0bd67991d4c470f074141f64112a297f78dd3e，4795 JSONL行。
预选顺序：reference/baseline_train、candidate_train、reference/baseline_eval、retained_eval；各tree_index=0,1；profile=0,1,2,3；node=0,4,8；action=0。
实际键完全吻合，恰96条generation_step，不按值/符号/改善筛选。每条依次Ulo/Uhi/Zlo/Zhi共384case；right_fee由保存分数精确乘2^32，left_fee=0，匹配原generation_step边界。
384 expected由独立BigInt有理floor/ceil或整数差构造，并与保存U_q32/Z_q32逐项同值。没有运行HIA解释器或候选Core来生成expected。
BigInt oracle的floor为n≥0时n/d、n<0时−((−n+d−1)/d)，ceil=−floor(−n/d)；另核整数夹逼不等式，不读取Core程序作为输入。
再固定128例：8组U合法×4profile×2方向=64；12组U非法×2方向=24；24个Z合法pair；16个Z非法pair。
合法组含零、正负非整除、正tilt、两端±B、两fee上限、左右费区分；非法组含每个域界外1、负fee、profile∈{−1,4}及i64 extrema。
合512：472 returned、40 trapped。U共280、Z共232。非法类型/无效JSON不混入数学域trap。
参数/expected保为JSON整数token，含−9223372036854775808、9223372036854775807；未经JS Number舍入再序列化。
SELECTION_AND_ORACLE.json绑定96行原文SHA、512case顺序/来源、实际BigInt规则与边界向量；不是第二份Core或评分规则。

## 5. 调用与实际验收边界

原H2 root启动费10/64在随机actor/STOP混合外支付；trace generation_step的384例全部left_fee=0。额外合法边界验证此参数的左侧平移，不能授权每条生成分支重复扣root费。
STOP取当时值，不推进这个正Δ步；随机STOP/不同duration的整个actor混合不是单一同Δ BSDE步。本kernel仅覆盖声明的两个chance的一个generation条件步。
两函数静态共6block/68条primitive op；成功U路径56条op及2个terminator，成功Z路径12条op及2个terminator。语法计数不是VM tick、native时间或RSS界。
后续仅由ROOT正常Core admission、encoding及固定512-case VM/native决定实际结果。本包无执行请求、候选/程序ID、encoded机器码或预填成功；不完整保留真实failed/unknown前缀，不删case/另加替代case。
当前目标仅direct Linux x86_64 scalar。已发行unsigned单函数refinement profile不覆盖本signed双函数，不能借它声称普遍机器正确、跨平台等价、性能优势或adopt。
有限workload全通过至多支持该版本/环境/这些输入的一致性；不能单凭SHA、admission或有限检查推出所有i64输入的后端正确。
原Q3 train/dev正负结果、CE∧B、原affine Rust接口/源码均不改。本包不执行head/codec/critic/FFI/模型，不证明一般g动态最优、共享NN最优或授予实际权限。

ROOT后续正常Session的执行资源另存实际请求/回执，不由本静态包扩配。本包只记录ROOT声明的每context上限：max_candidates=1、max_model_tokens=0、max_total_wall_ms=900000、max_native_wall_ms=120000、max_memory_bytes=268435456；这些不是已发生CPU/RSS或成功值，外部cost仍unknown/null，不作adopt或优化收益结论。
