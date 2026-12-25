# 最小参考核、固定 checks 与执行边界

SOURCE_ONLY。本包先冻结理论，再编写三个纯 JS 文件；作者没有 parse/eval/import/运行它们，没有 H、host、模型或 Git ref 改动。Root 运行后才产生 actual。

## 调用及输入

按全文读取的顺序连接 ndu_exact_arithmetic_v1.js、finite_ndu_control_v1.js、finite_ndu_checks_v1.js。文件只声明函数，没有 import、文件、网络、计时器、随机数和启动时副作用。
- makeNduRationalV1(reducedLimits)：有理算术和工作账；只允许降低帽。
- makeFiniteNduControlV1(makeNduRationalV1).execute(request, reducedLimits)：一次请求，返回 complete 或 rejected。
- runFiniteNduChecksV1(makeFiniteNduControlV1, makeNduRationalV1)：固定20例。未预期失败保存本例 observations、已有 records、first_error，剩余 not_run。不得由失败资格进入实际任务。
每请求新工作账；不读生产表、不重跑旧crate或已接受枚举实验。

有理数是规范字符串：整数"0"/"-1"或既约"3/4"，分母正；拒绝负零、"/1"、前导零、非有限数。输入整数≤256bit；计算整数≤4096bit。所有输出数值保持有理字符串，不经F64。

step payload 为 bounds=[lower,upper]、budget_units、action。
action 严格字段：id、kind(emit/refine)、h、noise_dimension(0/1)、variance_floor、require_full_span、atoms。
step atom 严格字段：p,m,r,beta,gamma,relu,cost_units,y。relu项为v,w,b，最多2项。正law质量恰1，increment恰中心化；维数1要求Sigma达到严格正floor；维数0要求m=gamma=floor=0。没有指定噪声不等于结果确定：require_full_span=false仍保存正交残差。

solve payload 为 model、enumerate。
model字段：schema="hepta.finite-recursive-ndu.model.v1"、scope="synthetic_complete_finite_law"、objective_id、parameter_epoch、law_id、bounds、root、nodes。
node字段：id/rank/budget_units/actions。model atom用next/terminal代替y：
- emit：next=null、terminal是登记终端值；不把候选head冒充fresh Emit。
- refine：terminal=null、next是后继索引；rank下降，后继budget逐原子等于父budget−cost。
含非法动作的目录整体拒绝；不删除坏分支，也不以期望资源代替pathwise门。caller先提供完整合法目录。ID只是合成标签，不具有实际身份认证能力。
DP按输入动作顺序破平局，输出各动作值/选择、选中策略的完整physical p期望成本与最大路径成本。enumerate=true只穷举≤256个确定state maps；资格树的state就是完整history。一般合并状态的充分性仍须证明。旧 generation_control 还要求每一步可立即 Emit；本核只对显式 finite DAG 的全部正支可终止目录作证明，不宣称两个实现的合法集或 F64/有理概率归一化完全相同。

q32_path_arithmetic只复核乘积舍入/clip：lower_raw/upper_raw/terminal_raw为signed-i64规范字符串；events有instant_raw/discount_raw。1..512步、discount∈[0,2^32]，instant/terminal在bounds内。不接替原Rust的digest、sequence、权限或上下文准入。

## 完整回归及工作账

step同时输出下一值mean/z/正交残差与整个F=y+h f的z_F/正交残差，及projection correction、raw/clip、全部斜率括号、Lipschitz上界和physical expected cost。两套残差的均值/交矩都精确验0。require_full_span还要求结构n=d+1及两套残差全0。

主要运算前预约，失败保存已发生计数。integer_ops指该接口二元+,-,*,/,%调用，不冒充宿主指令数；gcd、比较、有理操作、输入、states/actions/atoms/ReLU另列。符号/字串/结构检查有固定长度/循环帽，不声称这份逻辑账就是实际神经MAC或壁钟费用。

每请求：integer_ops2,000,000；gcd_steps1,000,000；rational_ops250,000；comparisons250,000；input_rationals4096；
states/actions各8192；atoms32768；neural_units65536；q32_products512；policies256。
整数乘法按位长和前置拒绝，加减按max位长+1前置拒绝。可保守拒绝抵消后本会较小的结果，不截断。精确数学存在性不意味着所有边界输入都在工作帽内完成；超帽是rejected，不是utility=0。
结构：≤16states、≤3actions/state、≤4atoms/action、≤2ReLU/atom；rank≤4；整数资源0..64；名字≤64 ASCII。最多2402输入有理数。失败保存phase/completed_states/已完成动作数及work；这些是已执行前缀，未完成状态不称成功。

## 固定20例及独立手算

| Case | 固定预期 |
|---|---|
| C01 affine单支 | y1,r1/4,beta1/2得3/4；physical cost2 |
| C02 Z通路 | p1/2,m±1,gamma1/2,y=(0,1)得3/4；cost(1,3)期望2，不用utility权重得到的5/2 |
| C03 非线性ReLU | h1/2,ReLU(y−1/2)得5/8；L3/2，不称非扩张 |
| C04 两种Z | f=y时z1/2而z_F1 |
| C05 正交残差 | 3等权得mean1/3、Sigma2/3、z0、residual=(-1/3,2/3,-1/3) |
| C06 坐标变换 | m及gamma放大2，z减半，值仍3/4 |
| C07 clip顺序 | clip E=1；两Q32逐路径平均3/4 |
| C08/C09 ties-even | 正半格向偶0；负3/2格向偶−2；误差各半格 |
| C10 原GV001算术 | raw=[5755256177,4509715661,4294967296]，未重跑Rust |
| C11 控制及8maps | 最大7/4，DP=[1,1,1]，physical期望3、最大4 |
| C12 弱一致 | 根值都1；DP选child1，另一个根最优map却选child0 |
| C13 | f=2z拒nonmonotone_driver |
| C14 | 方差0拒covariance_floor |
| C15 | 未中心化拒increment_not_centered |
| C16 | 假冒完整表示拒representation_incomplete |
| C17 | 正分支超budget，虽期望可承受仍拒pathwise_budget |
| C18 | 后继budget错误拒successor_budget_binding |
| C19 | 零integer_ops帽在首次操作前拒work_limit_integer_ops |
| C20 | 2/4非既约拒rational_not_canonical |

预定12正常case、8指定拒例，22次API=14complete+8rejected。C07两个Q32调用包括在内。
主要工作向量手算：actions44、atoms56、states33、policies10、q32_products6、neural_units2。其它算术计数待首次真实执行，不预填。
资格另有两个固定小BigInt手算（clip均值、负导数反例），不在kernel工作账中，源码明确列出。没有隐藏模型或旧资格。

## 接入顺序与剩余缺口

源码/pins→Root单次pure-JS资格→完整保存成功或失败输出/work→再决定生产独立driver profile。没有自动启用路径。
实际接入另核同epoch完整law、充分状态、费用、终端评价与整盒driver比较/误差界。r与cost在本参考里是不同注册字段；二者真实收费映射由生产profile另验，不因同时存在就证明同单位或没有漏费。
现有η5库改善、同μ门、Q32路径资格和有限case都不能替代该证据。没有连续FBSDE、神经训练或真实encoder的新增成功结论。
