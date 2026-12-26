# HJB/QVI 独立数学与有限源码审阅

状态：独立源码／数学审阅完成；在下述明确范围内未见尚未关闭的确定缺陷。候选执行 0，模型 0，H 0，宿主写入 0，ref 写入 0。

## 结论范围

本审阅针对作者提交的标量、有限期限、有限 Poisson 标记、固定 forward／过滤／目标 profile。已经全文阅读初稿、首份最终稿、两个新 JavaScript 文件、原精确有理运算依赖、训练／推理合同、下一 PEN 实验说明及来源／资格计划。仅进行静态字节、精确 diff 和数学手核；未调用任何候选函数，也未重跑旧资格。

本审阅定位了三项原始误差／终端问题，并在修订中补出一项随机时长联合运输反例。最终主文 1882887590b861696479db730d31b6d06d659adf（34606 B／140c5f12d084b7fd74a966b4044fb39163618fb1d362365bd959d393fb11c6f9）及合同 18c4972e2dfa8f724a73b081b69560d6e722ddd3 已对应修复。结论是这些明示条件下的数学／源码闭合，不是新候选已运行、实际 PEN 已满足全部条件，或一般神经 QVI 已求解。

## 已核成立的条件性数学部分

### 1. 标量跳 BSDE 比较与停止拼接

已核 (3) 的每个标记线性化系数 gamma >= -1，和伴随过程每跳乘 1 + gamma >= 0 的对应关系。有限强度和有界线性化系数支持有限时段二次矩／局部化论证。Brownian 与 Poisson 协变差分别抵消 z／u 线性项；终端差和 driver 差非负时得到非严格比较。gamma = -1 允许伴随归零，因此不能升格为严格比较。

该结论要求完整表示、适应／可预测系数、固定同一过滤和 driver；未声称任意扩大的过滤都仍由所列 W、N 表示。固定 profile 的停止 tower 来自解的限制和唯一拼接，不是对不同目标／不同模型的任意混用。

自然 reset 的变换 u = J(y + q) - y、Ftilde = f(y,z,u) + sum lambda (u-q) 与实际价值跳 q 分开。其 q 导数为 (f_u + lambda) J' - lambda，因此 J 非减及原跳比较条件保证变换后的比较条件。实际资源费用仍由状态账单独承担。

### 2. 联合噪声、暂停时钟与 verification

共享扩散必须保留完整 Sigma Sigma^T 的交叉块。只有具体 one-hot／冻结 profile 的交叉协方差确为零，才可省掉相应块。对一般 z-dependent driver，仅相同协方差不够，还须保留噪声坐标与 z 变换。

Itô 中 dv = -Ftilde dt - k dt + martingale、k = -H >= 0 的符号正确。对继续段和预先有限次数的显式边界反向比较，可得 classical supersolution 上界；达到条件逐处相等时才得到该固定控制合同内的最优值。光滑解、可测达到者、粘性比较与 state constraint 没有由此自动获得。

paused PEN 的实际 continuation、全局 deadline、局部时钟、已付费输出及剩余资源分开保留。完整 filtered segment law 充分性比端点 law／相同 count 更强；标签不能作为当前可观察 state 的替身。

### 3. 显式离散 backup 与 CFL

逐项核对 (13) 的导数：
- y_j 的系数包含直接均值、f_y、回归 z 以及所有 u 对均值的负贡献；
- w_r 的系数是 h (lambda_r + averaged f_u_r) J'_r。

(15) 是全盒充分门；它同时限制负 y 斜率、z 回归影响与跳强度。中心化 E[m] = 0 在 row-sum 中消去 z 方向，因此 (16) 的 1 + h L_eff 可以成立；未将每步 O(sqrt(h)) 的绝对敏感度直接累加并误称时间稳定。正插值与动作 max 保序，clip 只有在目标域内不触发才不改变原问题。

反例 f(u) = -2u、lambda = 1、h = 1/4 给负 jump-continuation 系数，确实说明 Lipschitz 不足以推出比较。h -> 0 一致性还需要边界／命中 law、非局部半松弛一致性、稳定性、比较及实际离散解，不由内部 Taylor 展开自动获得。

### 4. 资源、utility 锚定及真实 PEN 范围

原根 same-mu 条件与条件资源承诺、逐路径余额是不同对象。根权重集合不具任意条件 pasting 封闭性，不能把每时刻独立 inf 当作原根问题。

自由移动终端或 driver 常数会改变报告 NDU 而不改善输出；同一移动 critic 的 TD 自洽不是外部质量保证。固定外部目标、统一费用单位、整域误差外包及同一目标下的新旧比较是必要条件。外部改进下界必须扣新旧误差，并另过资源门。

当前固定 F32 PEN point 没有已证的 Brownian／Poisson 连续缩放族。固定 point 费用和固定 roundoff 不能直接满足 h c、o(h) 等要求。八个既有输入和有限 DP／trace 的证据不能证明连续 QVI 极限、真实任务最优或未观测输入的统计保证。

## 四个可定位修订点及保留反例

### F1：自然 Poisson reset 的校准误差

初稿的误差界若把 epsilon_f 当原 f 的差、又用确定 N 计所有 reset，会漏掉自然事件。f=0、G=0、lambda=1、J_cal(w)=w+delta、J_0(w)=w、无可预测边界时，根差为 T delta，不能报 0。

首份最终稿已明确 epsilon_f 是完整 Ftilde 差；固定 lambda／R 下，epsilon_raw + sum lambda (1+Gamma) epsilon_natural 是其充分上界。该修订正确，改变事件强度／forward／状态变换仍需额外误差。

### F2：正时长 head 与边界遗漏误差

首份最终稿声明 beta_e，却未在 (17) 中列入；N 仅称零时边界，遗漏 paid head 完成的 J_E 倍率。f=0、单个正时长 head、J_E(w)=2w、终端误差 1 时真实误差 2，不能用零时边界 N=0 得到 1。

最终修订已显列 beta_e，并把 N 设为所有预先有界次数的显式 J 应用上界，包含正／随机时长 paid head 的成功结束；不声称随机完成时刻必可预测。自然 Poisson 的作用留在 Ftilde／L_eff。一般 (17a) 显式保留 kappa_B 与 L_E 的组合；路径版 (18) 要求可加 d_e 上界，未知则不能套全局 T。合同 node_error、paid_head_error、误差单位及 N 的语义已同步。beta 若在 terminal 单位，须先经对应运输，或作为已运输到 head 输出单位的 beta_head；不能漏乘应有稳定因子。

### F3：成功 Emit 与 failure／deadline 互斥终端

首份最终稿 (9) 只写 B_head[J_E(v)]，若没有明确覆盖规则，会把成功 J_E 应用到失败 G。f=0、确定失败、G_fail=0、J_E(w)=w+1 时，这会错误给 1。

最终式 (9) 用可测、互斥且完备的 E/F/D/O 事件定义停止终端；只有成功应用 J_E(v)，failure／deadline／其他强制终态直接使用原 G。原 t=T 不启动 Emit、强制终止优先、失败费用和 partial state 留存均保持，不按成功条件重新归一化。

### F4：随机 head 的两个独立 supremum

中间稿 55f1ee4a2d25370bca770aa3e434fd7254d1a4d6 的新增随机时长条件仍允许分别最大化局部误差和 child 运输。独立反例已保存为 RANDOM_HEAD_SUP_COUNTEREXAMPLE_ZH.md，blob c324af5ddcc0718601b7cce94818d0a1f876c22e，2566 B／d28644a72be7fb89884a61393de19f9ed3583e53dbbda5365df185208a2e2ad2。

该有限 Poisson profile 满足原比较门 gamma∈[-1,0]、L_eff=0、T=1。sigma∈{1/4,3/4}，允许运输给 sup E[sigma]=3/4、sup E[1-sigma]=1/2。单调数值 head Bhat=B+3/4 满足原标量局部误差门，却使根误差为5/4，大于声称的T epsilon=1；每条实际路径总时长仍恰为1。

最终新增 (18a) 直接要求同一 Gamma 运输完整 child 误差和本段 driver-rate 缺陷。将 Gamma 按 L_eff 折扣后，对 Gamma_tilde(s)(T-s) 分部积分，得到同一 Gamma 下的剩余时间与积分联合界；取 supremum 后仍成立。一般数值 backup 不自动具有此联合门；只知道两个标量界时退回 (17a)。新合同明确相同限制。本项已在最终主文和合同关闭，不靠删除反例或改变 JS 预期。

## 有限 JavaScript 参考与 witness

完整静读 finite_jump_backup.js、qvi_fixed_witnesses.js 和不变 ndu_exact_arithmetic.js；未调用函数。

两点 centered profile p=(1/2,1/2)、m=(-r,+r)、C=r^2 的均值／回归／自然跳计算与正文导数吻合。固定 4 次参考尝试 = 2 返回 + 2 指定拒绝；8 records、29 assertions 的名字／计数与 WITNESS_PLAN 相合。手核值包括：
- mixed_jump 值 3/4，partials (3/8,1/2,1/8)，CFL 1/4，row sum 1；
- reset slope 2 时 row sum 9/8，共同 shift 1/8 导致差 9/64；
- 跳比较拒绝与 CFL 拒绝各保留明确的负系数反例；
- 共享／相反／独立 Gaussian 的闭式 CE 分别 -1/4、0、-1/8；
- 四步误差 16421/131072，后接倍率 2 与误差 1/128 得 16933/65536。

Gaussian 终端不有界，作者已明确它只是闭式相关性例，不能作为有界终端定理的实例。源码不做 exp、log、模型、采样或浮点 utility 计算。原有理库逐 primitive 计费；固定对象／循环是结构范围，未伪装为算术工作。wall timer 未实现且实际 counters／wall time 未填；本审阅不将手核预期作为执行结果。

## 未覆盖及未取得

没有独立重读全部论文、NF 原稿、生产 PEN point 的完整实现或宿主 runtime。SOURCE_BINDINGS 的来源声明不等于本审阅全读了其中每一个原件。下一 PEN 实验文档的工作量按其明示有限 profile 审核，未据此新认证物理用时／能耗。

未取得新 driver 实现、真实任务 G／标签合同、整域校准界、物理价格、连续族、统计 holdout、实际 witness 计数或任何运行成功。未知保持未知，不以源码审阅替代 Root 的独立实际资格。

## 最终字节与交付核验

最终作者索引 9d1cb2723c3a5295d2d717b61029a061b4f11cb8，MF 3a7f9724e30e2fdd1d4240cf2ed091569267aa10；11 payload／118376 B，加索引与 MF 共13件／129541 B，成员与全部 bytes／SHA／行数一致。

初稿到首份最终稿3 hunks +6/−6，以及父44250aa／ffb9e45到最终正文／合同11 hunks +78/−29，均独立正反零模糊重构。中间未执行的55f1ee4正文／87752f3合同及11 hunks +71/−29也保留并核同，不把其随机时长缺口抹去。两新JS、原有理依赖及29断言计划逐字不变。

本轮共22个不同对象／287113 B进行了完整首末读取、独立 UTF-8 bytes／SHA256核对，全部相同。详细对象清单见 READ_IDENTITIES.json，精确差分与手核值见 STATIC_REVIEW.json。未读取的文献／来源只保留指针，不算入22件已读范围。

最终结论：本次定位的问题均已由明确增加条件或修正公式关闭；在已全文审阅的条件性数学和有限源码范围内，没有尚未关闭的确定阻断。新 witness 仍未由本审阅执行；外部标签／目标校准、完整物理价、连续近似族和真实求解最优性仍未取得。
