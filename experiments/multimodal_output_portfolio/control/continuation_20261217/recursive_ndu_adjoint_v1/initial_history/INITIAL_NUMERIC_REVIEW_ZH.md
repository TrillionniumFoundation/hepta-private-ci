# Recursive NDU adjoint：首次源码的独立数学与静态审阅
状态：STATIC_NUMERIC_DOMAIN_ISSUES。本文不执行 adjoint、验证器、模型或任何 exp/log/优化。
## 1. 实际审阅对象
源码：258fca370aaff1d25c67a1b7a2171e7db66b2bcc，195行7595B，SHA256 1259910708acad1a3a667177bc125ea4de7950a98ddd8616b0403888b538c1bc。
验证器：49766290976c27c77ea3a68abcd3c075d55df00a，95行5336B，SHA256 583f093a530eb3a39cecc8152bfaab89351a9a217d9f815efe85c593591881fa。
保存结果：bfda92f503bf8960ccc2f1e7d97e160b6c35e5dd，204行4720B，SHA256 01c45fb42297691b1f95c2d196dcb28f40087dd204accde8d070c0ae9e43d56b。
三份本地原字以只读标准库获取，读前后 stat 相同。上述 Git 是独立计算的内容身份；本 peer 不把仅算出的对象号冒称已由自己上传该原件。
ROOT 报告原唯一功能验证 chunk2e5c88 exit0；本 peer 没有独立取得该正常终态原字。保存 JSON 的两源码 SHA 与读到源码完全一致。
## 2. 局部解析导数
令 W=Σw_i>0，q_i=w_i/W，m=Σq_i x_i，v=Σq_i x_i²−m²，B=m−αv。
令 a=1+Δβ，b=Δγ，h(Y)=aY+bY³=B，D=h'(Y)=a+3bY²≥1。以下为理想实数有限图的导数；不是对逐位浮点舍入程序求导。
在 x∈[0,1]、α∈[0,1/2]、β,γ,Δ≥0 下，0≤v≤m(1−m)，0≤B≤m≤1，唯一解 0≤Y≤m。这些保证 h 的单调和隐函数可用。
∂Y/∂x_i = q_i[1−2α(x_i−m)]/D。它非负，总和 1/D≤1；源 child_gradient 的符号与系数一致。
定义 A_i=x_i−αx_i²+2αmx_i，barA=Σq_i A_i。则
∂Y/∂w_i=(A_i−barA)/(WD)，∂Y/∂logit_i=q_i(A_i−barA)/D。
前式包含归一化 W 的导数，后式包含 softmax Jacobian。Σ_i logit-gradient=0，Σ_i w_i weight-gradient=0，整体缩放 w 不改变值。
源中 alpha、beta、cubic、dt 四导数分别为 −v/D、−ΔY/D、−ΔY³/D、−(βY+γY³)/D，均与隐函数微分一致。
参数域边界只主张可行方向的一侧导数；不能在 α=0/1/2 或 β/γ/Δ=0 时默称有双侧可行邻域。
w_i=0 时 weight-gradient 是保持 W>0 的单侧可行扩展。任何有限理想 logits 的 softmax 都严格正；零 q 的 logit 式应解释为固定支持的极限，不是假装存在一组有限 logits 恰好产生该零值。
softmax 的有限 F64 输入也可能发生下溢为零；当前返回式不是这种机器下溢/舍入映射的逐点导数。
## 3. DAG 与共享参数
迭代 DFS 的 expanded 栈帧在全部后继完成后才把该节点放入 order；灰色重遇是实际祖先环，完成节点跳过。共同子节点在 order 中只有一次。
逆 order 使所有父节点先处理。对每一条边单独执行 adjoint[child] += adjoint[parent]×局部 child 导数，因此重复 child 和多个父节点的用途都累加。
复用节点必须表示同一公开 continuation 问题，且在所求参数邻域中具有同一个条件 law、profile、值函数及其导数。仅某一点 value/h/features 相同不足以合法合并不同 hidden-J posterior。
对共享 θ，最终导数是所有 terminal_gradient×∂θ terminal、每节点 weight 或 logit-gradient×对应 Jacobian、每节点 profile-gradient×profile Jacobian 的总和。
weight 与 logit 两种 law 参数化应选与 caller 一致的一种，不能把同一依赖链算两遍。若一个 Profile 参数在多个节点共用，也要跨这些节点求和。
本程序只输出分节点导数，不提供模型参数 Jacobian，不把共享参数自动拆成逐节点独立可选控制。保存验证器的手工收缩符合其明示的一个 θ 计算图。
## 4. Hidden J 与归一化
对完整公开历史 h，必须先构造 joint weights w_{j,l}(θ)=ρ_j(θ)P_j(h,l;θ)，再对该历史的 reach W_h(θ) 归一化。
局部 weight-gradient 正好含 ∂W_h；若 reach 本身也是父经济节点的权重，父节点该项还必须通过父的 law 导数进入链式法则。
冻结 posterior、只对 child 值求导，或者忽略 J prior/action/reach 的变化，都不是原递归目标的完整导数。库不会替 caller 自动构造这些 posterior。
同一 public node 的全信息分组必须固定；隐藏 J 与首 continuation 才揭示 J 的图不可互换。不得按 private J 先算非线性值，再把它当成 hidden-J 值。
## 5. 发现的两个数值域问题（没有运行反例）
N1：允许的极小正 rhs 不受 96 次、初始 [0,1] 二分的相对精度覆盖。
取 children=(2^-200)，weights=(1)，Profile(alpha=0,beta=0,cubic=1,dt=1)。rhs=2^-200、a=b=1，真根满足 0<Y<2^-200。
原代码 high=max(1,rhs/a)=1，前96个 mid 依次为2^-1,…,2^-96，均大于真根；全部令 high=mid、low=0，最终返回2^-97。
这些二进制数及比较均在普通 binary64 范围内；无需执行即可确定该路径。结果甚至违反实数性质 Y≤m，而不仅是一个相对误差报告。
显式 rhs=0 分支只解决严格零，不能覆盖这个正数。建议用 rhs/a 设置尺度、明确浮点邻接/残差择值与完全下溢行为；不能据当前12个中等数值例宣布所有准入输入正确。
N2：有限输入不保证有限原 weight 梯度。
默认 profile，children=(0,1)，weights=(2^-1074,2^-1074)。W=2^-1073，q=(1/2,1/2)，D=1，A−barA=(-1/2,1/2)。
真实 weight 导数是 ±2^1072，超出有限 binary64；当前代码没有结果 finite 门。此处数学导数正确，但其数值 API 必须拒绝不可表示结果或明确返回失败。
反过来，大 W 与大 D 的乘积可能溢出，虽最终比值仍是可表示的 subnormal，先乘 WD 会静默把该导数变成0。应采用有界指数缩放除法并检查最终结果。
ROOT 已收到并认可两项，将保留原 source/validation 身份并独立修正、另存修后验证；本 peer 没有修改作者源码或执行反例。
## 6. 保存验证到底覆盖什么
独立只读 JSON 核了17项身份/结构/范围：12组共享 θ fixture×2步长，24个已保存误差，最大2.923651945541117e−11；最大已保存 implicit residual为1.1102230246251565e−16。
8个拒绝例名称与验证源码一致；报告明确 model_training_runs=0、actual_integer_policy_differentiated=false、information_structure_equivalence_established_by_this_test=false。
上述核查不重新计算有限差分，也不把 JSON complete 自身当数学证明。局部公式和 DAG 累加另由本 peer 手推。
验证器覆盖 leaf、各节点 logit 与 root alpha 的一个共享 θ；未单独有限差分覆盖 beta/cubic/dt，未覆盖极小正 rhs、subnormal/巨大权重、所有多父 DAG。
无需为本 peer 擅自扩展测试；ROOT 修复后如补最小相关 fixture，应作为新实际结果保存，不能改写原12例的历史范围。
## 7. 实际训练边界
整数 Hamilton counts、离散 codec、公开别名改变都不是这里的光滑 law 变量。把本式直接乘 softmax/共享 NN Jacobian不能自动得到真实量化树目标的梯度。
在所有离散输出与配额不变的参数单元内，真实保存目标可局部常值；在边界可不光滑。此 adjoint 是明示固定可微图的参考，未来候选仍须 fresh 完整 law、原 floor 与目标门。
本函数没有品质约束乘子、优化器或全策略 Bellman 求解，没有新的一般 g/HJB、shared NN 全局最优或连续总体保证。
终值已含费用时，内部节点不能再扣同一笔；dt 是本离散公式的数学参数，不能未经定义替换成计算 wall time。
结论：解析链式法则及固定 DAG 接口在声明的实数域内成立；首次源码的宽数值准入域存在 N1/N2，暂不能给整个数值实现无阻断结论。等待作者修后小差分及新保存结果，原记录保留。
