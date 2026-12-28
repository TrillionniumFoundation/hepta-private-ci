# 递归 NDU 的费用位置保持：正确变换与精确参考

本稿补足费用迁移的实现接口，不重复已有 affine time-sharing 顶点命题。所有例子是冻结的有理数学输入，未修改原 FIT64 owner、clock、收费位置或任何模型。E=9/8等是精确semigroup参数，不声称对应已执行的owner时长。

## 1. 连续时间的精确变量变换

用B表示Brownian motion，避免与新的gross value W混淆。原过程满足
\[
dU_t=-f(t,S_t,U_t,Z_t)\,dt+Z_t\,dB_t,\qquad
U_T=R-C_T.
\]
设累积费用C适应于同一filtration，先取有限变差
\(dC_t=c_t\,dt\)，并定义 \(W_t=U_t+C_t\)。直接相加：
\[
dW_t=-\{f(t,S_t,W_t-C_t,Z_t)-c_t\}\,dt+Z_t\,dB_t,
\qquad W_T=R.
\]
所以正确driver是 \(f(t,S,W-C,Z)-c\)，不是 \(f(t,S,W,Z)-c\)。

若
\[
dC_t=c_t\,dt+k_t\,dB_t,
\]
则 \(Z^W_t=Z_t+k_t\)，因此正确driver进一步成为
\[
f(t,S_t,W_t-C_t,Z^W_t-k_t)-c_t.
\]
C仍是所需状态；不能只改terminal而遗忘driver的value或martingale输入。

这里假设所有过程、积分和原BSDE有定义。k非零的C一般不再是单调现金费用，这是合法semimartingale变量变换，不等于原物理计费账本带噪声。若f/c/k本身使用U或Z，其依赖也须一致替换。jump项须另做跳变和补偿的变换，不能仅搬用本Brownian公式。

原U值域若为[-4,0]，变换后W的自然域是[C-4,C]；只有W-C应送入原driver域。不能因为新terminal为R，就把新W未经平移塞进旧box或旧flow。

### 一个包含Z依赖的点值

取 \(f(u,z)=u(u+4)+z^2\)，
\[
W=-1,\ C=1/2,\ Z^W=3/4,\ k=1/4,\ c=1/8.
\]
则 \(U=-3/2,Z=1/2,f(U,Z)=-7/2\)，正确新driver为 \(-29/8\)。
若value与Z都不平移，错误结果是 \(-41/16\)；
若只平移value而漏Z，错误结果是 \(-53/16\)。
本次固定checker独立核这些分数和drift/diffusion相加恒等式，不运行随机过程。

## 2. 离散 late-reveal 递归

设节点已累积费用为C。边e到child实现额外费用 \(c_e\)，其原条件概率为p_e。
终端原net payoff为 \(U_\ell(C)=R_\ell-C\)。对service，
\[
U_n(C)=F\!\left(E_n,\sum_ep_eU_{\mathrm{child}(e)}(C+c_e)\right),
\]
其中
\[
F(E,y)=\frac{4Ey}{4+(1-E)y}.
\]
定义 \(W_n(C)=U_n(C)+C\)，则
\[
\boxed{\;
W_n(C)=C+F\!\left(E_n,\sum_ep_e
[W_{\mathrm{child}(e)}(C+c_e)-C-c_e]\right).
\;}
\]
终端为 \(W_\ell(C)=R_\ell\)。条件均值仍在flow之前。

证明由终端成立开始倒向归纳，将child的
\(U_{\mathrm{child}}(C+c_e)=W_{\mathrm{child}}(C+c_e)-(C+c_e)\)
逐边代入原递归即可。这是值的重新表达，原概率、真实paid费用和服务顺序均不变。

随机边费用不能丢掉child自变量中的C+c_e。即使W的terminal不显含费用，
interior W通常仍依赖C。缓存至少须区分(node,C)，不能只按node id缓存。
若C未被控制者观察，不能把它免费加入actor信息；应保留原联合belief或仅把该变量用在合法条件评估中。
本固定tree明确将边费用作为child处已实现的公开事件，未引入隐藏世界控制。

在同一可观察状态的共同C下，W=U+C保留动作排序。
若比较的候选初始C不同，不能忽略这个不同的平移而直接比较W。

## 3. 不能把费用移到旧flow外

记 \(D_y=4+(1-E)y\)，则在原分母均非零时，
\[
F(E,y-c)-(F(E,y)-c)
=c\left[1-\frac{16E}{D_yD_{y-c}}\right].
\]
证明：通分后，
\[
4E[(y-c)D_y-yD_{y-c}]=-16Ec,
\]
再加c。独立checker把完整通分多项式在E,y,c三个不定元上展开，余项必须是零多项式；
它不是仅拿有限数值点猜恒等式。在本参考域E∈[1,3]、y及y-c∈[-4,0]时，两分母为正。

E=1或c=0时差为0。一般非线性时不能保证为0，也不能把误差符号一概说成向上或向下：
它由该有限差商决定。测试不依赖浮点exp或近似log。

### 排序翻转的固定反例

取E=9/8：

| 动作 | gross | cost | 正确terminal-cost值 | 错误flow后扣费 |
|---|---:|---:|---:|---:|
| A | -1 | 1 | -36/17 | -23/11 |
| B | -224/113 | 0 | -21/10 | -21/10 |

正确口径B优于A，差3/170；错误口径A优于B，差1/110。
A的精确位置误差为-5/187。各数都是冻结的手推真值；
不能用被测函数本身生成expected值。

这说明错误迁移费用会改变实际优化问题。正确W递归则与原U严格等价；
它不是一种免费提高NDU的方法。

## 4. 双层随机费用、共享child与已发生费用

固定五个节点：root→left/right→good/bad。good/bad被两个parent共享，
所以这是一个可展开为树的有限DAG，评估状态仍需包含C。

- root E=9/8；left/right概率1/3、2/3；边费用1/4、1/2。
- left E=5/4；good/bad概率各1/2；边费用1/4、0。
- right E=4/3；good/bad概率1/4、3/4；边费用0、1/4。
- terminal gross：good=-1/2、bad=-1。

当C0=0，left/right原net值分别为-180/137、-400/217；
根conditional mean是-148660/89187，故
\[
U_0=W_0=-1337940/750661.
\]

当C0=1/4，left/right原net值分别为-220/139、-464/221；
根conditional mean是-59204/30719，故
\[
U_0=-177612/86851,\qquad W_0=-623597/347404.
\]
W0两种初始C并不相等，但每个相同(node,C)上下文都满足W=U+C。
bad这个同一terminal id出现两个不同C，good在两条路径上恰有同一C，提供真实cache命中。

两种初始C各独立运行net和shifted递归，共4次。
每次7个递归调用、6个唯一上下文、1次memo hit；合计28调用、24唯一返回、4命中。
每次3flow，共12flow；与另外3个identity调用的6flow和一个B值flow合计19。
并没有把memo命中报告成新唯一上下文。

## 5. 模块与固定资格

COST_LOCATION_REFERENCE.js提供：

- exact rational Mobius与costPositionIdentity；
- 验证有限DAG和合法概率/费用的compileTree；
- evaluate(tree,C,"net")与evaluate(tree,C,"shifted")，分别按两条递归计算；
- transformedDriver(f,args)，明确传W-C和Z_W-k；
- 完成返回计数、(node,C)缓存和失败时已完成trace。

checker使用自己的有理算术和polynomial展开，不调用reference evaluator。
它核固定手推值、动作排序、每条随机费用更新、完整条件均值、每节点平移、缓存上下文、
drift/diffusion恒等式和真实计数。有限图核验与一般归纳证明范围分开。

原型约束：输入分数≤64bits；中间≤1026bits、约分后≤512bits。
reference最多20000有理结果、200000 GCD、200000 guards、64flows、4tree evaluations、128节点调用；
本固定入口计划19flows、4tree、28节点调用、1driver点值。
节点≤32、边≤64、深度≤8、每个条件菜单≤4，零概率合法但仍保持固定声明图。
超帽、非法值域、非归一概率、环或不规范分数均失败，不截断、不修补输入。

独立checker另有20000有理结果、200000 guards/GCD、512/1026bits；
polynomial最多64项、总次数5、10000乘法配对。输出将分别列semantic assertions和内部guards，
避免将算术守卫数量冒作独立科学命题数量。

源码、PLAN、固定REQUEST在第一次入口前先seal。若失败，原结果与已完成前缀完整保留；
任何继任另行记录，不自动放大帽或改expected。没有H、模型、Reader、训练或原owner费用迁移。
