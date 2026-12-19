# 独立复核：新reset自由边界与平滑风险通道

日期：2026-12-08。对象是本轮新增`math_work/new_free_boundary`与
`weight_work/smooth_risk`；它们是明确的新Brownian神经控制合同，不是原
He–Xiong公式在reset过程上的无改动替换。

## 1. 两区域QVI与验证结论

独立核对了`new_free_boundary/README.md`的最优控制问题、两区域解与
verification。对active `dX=mu dt+sigma dW`、reward `qX`、成本`c>0`、
固定物理reset位置`a`及refractory `tau`，令
`k=(mu+sqrt(mu²+2r sigma²))/sigma²`、`delta=exp(-r tau)`，则
`h0=mu/r+1/k=sigma² k/(2r)>0`。

判别式`B=(1-delta)(a+h0)+rc/q`为正时，gap满足
`g+delta*(exp(-kg)-1)/k=B`。其导数`1-delta exp(-kg)>0`，因此唯一正解
存在，Lambert W主支产生该解。另一实支给非正gap，不属于此区。

`B≤0`只能发生在`tau>0`，恢复后立即再reset的区域，此时
`I=-c/(1-delta)`、`b=-rc/[q(1-delta)]-h0≥a`。
两个分支的`b`、`b_c`和`b_a`在`b=a`处相接。

两区通用value为
`U=I+q/(rk)[ky+exp(-ky)-1]`，`y=(x-b)+`。
continuation advantage `C=U-I≥0`，`U`和`C`为C1；
在stopping region生成算子残差为
`q(x-b)-q h0≤-q sigma² k/(2r)<0`。value matching为
`U(b)=-c+delta U(a)`，smooth fit为`U_x(b)=0`。

完整verification还使用了线性增长、U的下界、bounded U_x、无导数跳跃local-time项、
任意admissible策略下折现terminal expectation趋零。首次命中b策略处处取等号。
该论证包含非阈值策略；全局最优性不是从有限数值竞争者推出来的。

负漂移正gap时有持续发放率`1/(tau+g/(-mu))`。零漂移的周期均值无穷，
正漂移有逃逸概率，都不能一概当作持续正频率振荡器。释放即stop支频率为`1/tau`。
作者按此补齐了README与`rate_compiler.py`可行域。

## 2. 原始事件通道没有独立smooth fit

真实discounted event count为`J=H/[1-delta H(a)]`，
`H=exp(-k(x-b)+)`。它在b连续，但左导0、右导`-k/[1-delta H(a)]`。
包络关系`U_c=-J`成立；`U=qR-cJ`中的running occupation `R`可负。
因此不能把真实J叫作普通put，或声称Call与事件数两条算子都自动smooth-pasting。
这是数学限制，不是遗漏一个surrogate derivative可以解决的实现问题。

## 3. 独立执行的8合同数值复核

`review_free_boundary.py`不调用producer的Lambert求解或最优value公式作为oracle。
它独立从任意阈值的一周期线性reward resolvent和first-hit transform建立renewal value，
再以通用标量优化器比较附近可行threshold，检查QVI、单侧斜率、边界成本逆映射和参数导数。
涵盖正/负漂移、零refractory、`c=1e−8`、释放即stop和精确两支交点。

| 本复核检查 | 结果 |
|---|---:|
| 合同 | 8 |
| 固定policy独立定价与最优value最大差 | 3.0198e−14 |
| 数值竞争policy超出候选的最大差 | 8.7708e−15 |
| U左导与右导趋零 | 通过 |
| J右导趋向非零解析值 | 通过 |
| QVI continuation/stopping符号 | 通过 |
| cost→boundary→cost逆 | 通过 |

逐例数据与源码hash在`FREE_BOUNDARY_REVIEW.json`。参数有限差分保存三档步长：
精确分支接点为C1而一般非C2，跨支中心差分仅线性收敛；近零成本存在真实条件数放大。
没有把一个固定步长的差异误判成解析导数错误，也没有把有限试点当成全域最优证明。

## 4. 新平滑risk通道的构造成立，但合同必须明确

后续`smooth_risk`改用
`psi=2H-H²`、`A=1/[1-delta psi(a)]`、`R_s=A psi`，并声明running source
`g_s=A(r+sigma² k²)H²`及每reset单位正payoff。

独立代数核对：`(L-r)H²=(r+sigma² k²)H²`，所以
`(L-r)R_s+g_s=0`；边界条件`R_s(b)=1+delta R_s(a)`、`R_s'(b)=0`成立。
constant stopping extension使R_s为C1。这是指定policy的“running risk+event”价值，
不是纯first-hit probability。R_s自身在stop区的continuation residual为
`+A sigma² k²`，不能将其单独称最大化该正reward的最优value。

对`lambda≥0`，`W=U-lambda R_s`确实是一个共同QVI的最优解，reward改为
`qx-lambda g_s`，event cost同时改为`c+lambda`。其obstacle为
`C+lambda(R_s(b)-R_s(x))≥0`，stop residual为
`base residual-lambda A sigma² k²<0`。故两个C1通道可以构造，但代价是明确设计了
这个source/reward合同。source依赖预先给定的base b；此处没有解决任意外部任务reward。

代码抽查也通过：k对drift/volatility/discount导数，R_s对b/reset/delay导数，
以及未正确归一化source的negative control均与代数一致。独立积分oracle使用真实
first-hit density和killed Green函数，renewal分母采用`1-delta H(a)`而非重复代入psi，
不存在用被验证闭式自证的循环。作者45个积分点、882个FD、39个shared-QVI案例未由本复核重复计数。

## 5. 继续构造联立网络时的边界

同generator、固定物理grid+age law上的C和R_s对移动b为C1，可直接组合隐式局部或
多cell控制器。正refractory给出统一分母下界，使有限gain收缩域可证。
但“value在b为C1”本身不能替代真实概率状态随moving boundary演化的transition与adjoint。
原子质量跨boundary、物理reset位置和refractory clock需要在state传播层再次正确处理。
尚未整合的原网络训练结果也不能归到新QVI网络名下。
