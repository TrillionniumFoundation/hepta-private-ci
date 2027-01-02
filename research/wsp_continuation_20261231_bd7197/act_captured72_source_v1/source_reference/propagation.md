# PRICE 编辑的 Brier 上界与 ACT 传播

## 数学域

源码ACT输入为固定pooled h的768维加raw PRICE摘要：top1、top1−top2、entropy/log K、K/255。以下限定有限logits、K>=2、K固定、所有选项有效的理想softmax；浮点、clamp和mask另行验证。

记p=softmax(z)、C=I−11ᵀ/K、dz=z'−z，
d2=||C dz||₂，dinf=inf_c||dz−c1||∞=(max dz−min dz)/2。
公共平移不影响理想softmax，不因此改写实际算术路径。

## 固定消费者的最大Brier变化

J=diag(p)−ppᵀ对称，每行绝对值和2p_i(1−p_i)<=1/2，故||J||₂<=1/2、||J||∞<=1/2。沿logit线段积分并消去公共平移得

$$
\|p'-p\|_2\le d_2/2,\qquad \|p'-p\|_\infty\le d_\infty/2.
$$

固定q=ell+b p，ell>=0、sum ell=1−b、0<=b<=1，故q在单纯形。对任意onehot y，

$$
|\|q'-y\|_2^2-\|q-y\|_2^2|
\le2\sqrt2\,\|q'-q\|_2\le\sqrt2\,b\,d_2.
$$

证明用平方差内积及||q−y||₂<=sqrt2。多行均值用各行上界平均。此为最大可能改善上界，不给实际改善方向。

若原消费者先除以常数D，须核验概率域并使用有效b=w/D；浮点归一化不能直接视为精确常数。实现Brier对该数学值的绝对误差e_B、e_B'须另加到差界。五类argmax排除不推出Brier恒定。

## raw PRICE摘要的全局连续性

排序的每个次序统计量在输入无穷范数下1-Lipschitz。因此top1和top2各改变至多dinf/2，gap至多dinf。

令H=−sum p log p。softmax下p>0，直接微分得

$$
\partial H/\partial z_i=-p_i(\log p_i+H),\quad
\|\nabla_z H\|_1\le2H\le2\log K .
$$

沿线段积分并用公共平移不变性，归一化entropy改变至多2dinf。K/255不变，所以四维摘要u满足

$$
\|u'-u\|_2\le\frac{\sqrt{21}}2\,d_\infty .
$$

这个界不需人为假设最小概率。实际clamp、mask或可变K须单独处理。

## 冻结ACT参数时的传播

固定pooled h和ACT参数，W_conf为第一层对应四摘要的256×4矩阵，a为最终两个输出行之差。若逐坐标激活为L_G-Lipschitz，动作logit差D=z_act,0−z_act,1满足

$$
|D'-D|\le\|a\|_2 L_G\|W_{\rm conf}\|_{\rm op}
\frac{\sqrt{21}}2\,d_\infty .
$$

对精确GELU=x Phi(x)，|GELU'|<=1+1/sqrt(2 pi e)<1.25，可保守取L_G=1.25。证明使用Phi<=1与max|x|phi(x)=1/sqrt(2pi e)。若实际tanh近似或不同数值实现，应重新绑定，不能把数学导数界当成浮点误差界。算子范数可用经过核验的Frobenius上界替代。

令原二分类consumer温度满足0<T<∞，其阈值、有效mask和K保持固定。理想ACT条件为p0>=5/6且|D|<=10T，即D∈[T log5,10T]。若基线D加传播与数值误差所得区间完全不相交，则排除ACT；实际F64比较仍需向外数值界或原函数验收。区间相交不证明网络可达，也不授予订单权限。

## 原 parent 预算球上的 scorer3 预筛

设当前 child 的共享 scorer3 行为 w_c，原 parent 行为 w_p，理想编辑为 w_c+delta；其余头固定且已占用预算后，允许域为 ||delta−c||₂<=R，其中 c=w_p−w_c，R>=0 必须来自原 parent 的各头与总预算交集。R²<0 表示空域，不可截成0；不得将child当成新的预算原点。

对一行具有K选项的固定post-GELU矩阵H，理想logit扰动H delta满足

$$
 d_2\le\|CHc\|_2+R\|CH\|_{\rm op},\qquad
 d_\infty\le d_2.
$$

第二式取中心化CH delta的最大绝对值作可用公共平移界，因此较保守但有效。可分别优化pairwise差获得更紧dinf界。将此上界代入Brier与ACT公式，只能排除超过可达上界的预注册目标，不能排除任意微小Brier改善。

实际计算采用原嵌套F32的base(H)+B(AH)，不能用BA合并等价代替。若实际新旧logit差与理想H delta之间逐坐标误差不超过epsilon，则可用d2_bound+sqrt(K) epsilon与dinf_bound+epsilon；误差须同时覆盖基线与候选路径及所用缓存精度。若用于排除整个允许编辑族，epsilon与Brier、summary、ACT机器误差上界须对整个原parent允许域一致成立；仅对某候选验证的误差只能排除该候选。该误差尚未在真实Pocket缓存上计算。

## 实施意义与当前结论

这给出一个同时约束PRICE目标和ACT副作用的解析预筛：先从已冻结的H与四摘要权重计算经验证的范数，再用原parent预算推出最大Brier变化与ACT logit区间。若训练需求超出解析上界，可在运行优化器前报告不可达；若仍可达，则继续真实consumer验证，不能据上界给候选效果签字。

ACT参数冻结只能保证参数字节不变，PRICE输出改变会改变ACT摘要，通常也会改变ACT输出。因此真实评分和预算比较应计入这条数据通路。分离反向梯度的detach不会冻结前向数值。

本文件为纯数学推导与源级接口分析：实际cache读取、矩阵范数计算、候选选择/写入、模型或head调用、训练、RNG、订单均为0。没有测得Pocket上的数值排除或Brier增益。

## 固定消费者在整个单纯形上的Brier范围

对真实label k、q=ell+b p，保持前述ell、b约束，允许p遍历完整概率单纯形。最小Brier为

$$ B_{min,k}=(1-ell_k-b)^2+\sum_{j\ne k}ell_j^2. $$

证明可将任意p_j(j≠k)的质量转向k：q_k<=1，减少错误类概率和补足正确类概率均不增loss；故p=e_k达到最小。Brier是p的凸函数，最大值在某个顶点取得，与最小值的差为

$$ B_{max,k}-B_{min,k}=2b\left(1-ell_k+\max_{j\ne k}ell_j\right). $$

因此任意两个理想logit向量的Brier差，还可截断到该固定consumer范围。对有限logits，softmax严格在单纯形内部，顶点通常只作为极限；实际神经网络预算域可能更小。多行均值使用各行固定label对应范围的平均，涉及label时须遵守训练/保护/最终保留集角色。该公式本身未读取任何label或计算真实行下界。机器误差仍按前述要求单独加入。
