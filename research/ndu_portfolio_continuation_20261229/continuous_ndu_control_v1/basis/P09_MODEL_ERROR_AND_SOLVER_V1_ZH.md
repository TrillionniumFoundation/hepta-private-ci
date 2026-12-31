# 有限信息树向外求值器与条件模型误差

状态：SOURCE_ONLY。此模块只求解已冻结、有限、全历史的控制树，尚无实际数值资格。它没有 owner、媒体、模型、native 或训练能力。三成员真实控制器的 setup 存计划语义保持独立。本稿以 CAUSAL_INFORMATION_TREE_NDU_V2_ZH.md 的定理为基础，不修改旧八槽 census 的时间或目标。

## 1. 精确输入与有限工作

输入由不可变 Problem、Node、Action、Branch 构成。root 为节点0；每个非 root 历史恰有一个入边，禁止把不同历史合并为 DAG。所有叶子具有同一 horizon，范围0至4；最多127节点、64动作、每节点4动作、每动作8后继。概率为分子分母至多64bit的非负精确有理数，每动作精确和为1，包括零概率分支。全树检查可达性和时钟，不以编号顺序代替拓扑条件。

合法动作集合是外部定义的控制问题的一部分。该模块不证明它与真实 owner 预算、动态硬约束或七类 cell 的能力一致。每一节点费用必须条件已知；随机或缺失费用拒绝，不填零。已知终端区间先与[-4,0]相交，费用与[0,1/32]相交，空交拒绝。

不变参数直接逐字复用 finite_census_interval_v2 的 interval_fixed.py 与 elementary.py。没有重写成理想十进制的rho、lambda、beta。原80项cosh、128项log、256bit格、160bit逆区间宽度及128步逆迭代门保持。

## 2. 完整[-4,0]的风险备份

旧 census.moments/risk_backup 的支持域仅[-1,0]，因此不调用它们。对于每一候选动作，分别在孩子区间 lower 向量和 upper 向量上计算风险，向量每一分量都在[-4,0]。

以相同精确有理概率求均值和二阶矩的向外区间。均值与[-4,0]、二阶矩与[0,16]相交。方差由
\[
v_{\min}=\max(0,s_{2,\min}-(\mu^2)_{\max}),\qquad
v_{\max}=\min(4,s_{2,\max}-(\mu^2)_{\min})
\]
得到；4是长度为4的支持区间的方差上界。负均值平方使用原 square 算子的正确端点方向。

对风险表达式使用向外平方根和原精确beta。矩区间可能含不一致的组合，但真实风险由单调性位于[-4,0]，故与这个区间取交保持包含。lower向量的风险下端减费用上端；upper向量的风险上端减费用下端。整个目标区间落在[-4-1/32,0]，由不变盒条件有合法逆像。原 inverse 自身仍执行 image-domain 门与工作门；任何未达到宽度要求的执行抛错，不标正常返回。

一次 action backup 调用一次 inverse；其输出与[-4,0]取交。选择最大 lower 的动作，按输入顺序处理平局。所有孩子使用同一已构造策略，所以父节点 lower 属于可取得策略；所有动作 upper 的最大值支配最优值。这不是把事后最优输出拼成在线策略。

单次完整 solve 至多64次inverse、128次risk-point、1024项概率累加。inverse 内部工作界直接乘原逐次上界；这不是实际CPU秒数或整体内存证明，实际资格需另冻结全调用次数和资源。

## 3. 条件概率误差的显式界

令p、q为同一有限后继集合上的两个概率向量，所有孩子值v在[-M,0]。定义
\[
d_{\mathrm{TV}}(p,q)=\tfrac12\sum_j|p_j-q_j|.
\]
因为p-q的总质量为0，任意取值范围长度不超过A的函数f满足
\[
|E_p f-E_q f|\le A\,d_{\mathrm{TV}}(p,q).
\]
这给 \(|\mu_p-\mu_q|\le M d_{\mathrm{TV}}\)。

利用方差的最小化表示
\[
\operatorname{Var}_p(v)=\min_{c\in[-M,0]}E_p(v-c)^2
\]
且每个固定c的函数(v-c)^2在[0,M²]，有
\[
|\operatorname{Var}_p(v)-\operatorname{Var}_q(v)|
\le M^2d_{\mathrm{TV}}(p,q).
\]
证明可在q的均值处比较Var_p-Var_q，再对调p、q。因sqrt(1+s)对s≥0为1/2-Lipschitz，
\[
|\Phi_p(v)-\Phi_q(v)|
\le \left(M+\frac{\beta M^2}{2}\right)d_{\mathrm{TV}}(p,q).
\]
两树采用同一递归、相同历史和合法动作集，费用c、c_hat均在[0,R]，因此单节点模型误差满足
\[
|B_{p,c}(v)-B_{q,\widehat c}(v)|
\le C\left[\left(M+\frac{\beta M^2}{2}\right)d_{\mathrm{TV}}(p,q)
+|c-\widehat c|\right].
\]
中间所比较的完整备份和孩子向量都在原不变盒，不能省略该条件。

## 4. 从模型误差到所选策略的真实 regret

如果每层所有历史、所有动作都具有已经证明的界
\(d_{\mathrm{TV}}\le\varepsilon_{p,n}\)、\(|c-\widehat c|\le\varepsilon_{c,n}\)，以及终端sup误差\(\varepsilon_T\)，则对任何同一个可行反馈策略都有
\[
E_n\le C E_{n+1}
+C\left[\left(M+\frac{\beta M^2}{2}\right)\varepsilon_{p,n}
+\varepsilon_{c,n}\right],\qquad E_T\le\varepsilon_T.
\]
两者值都在[-M,0]时可以将每层上界收紧为min(M,E_n)。有限动作最大值保留同一界，故该界也覆盖两个树的最优值之差。

在估计树中，向外算法给出所选完整策略pi的lower L和最优值upper U。真实树的同一pi仍必须合法，才有
\[
0\le V^*_{\mathrm{true}}-V^\pi_{\mathrm{true}}
\le (U-L)+2E_0.
\]
同样可以与已知M取min。源码 model_error_bound 只用向外算术传播外部给定的有效误差界；transferred_regret 只实施上述公式。

这里的TV、费用和终端界不是训练loss、经验均方误差或样本数量自动给出的。当前新30资料尚不能识别自然总体的全条件law和随机失败law；这些数值仍不能凭空填写。若动作可行集合、观察时钟或费用结算不同，上述迁移结论不适用，需要新对齐证明。

## 5. 资格与真实集成

下一步资格需独立验证：全盒风险、不同观察后的反馈选择、有限策略穷举、宽终端区间裁剪、零概率分支、条件费用区间、模型误差界传播和非法树拒绝。比较用的独立高精度参考不能被称为向外数学证明；它与本源码包含性论证、工作计数和实际运行记录分别保存。

此处不读取新30未来帧，不改变原计划选择，不计任何新质量、W或净效用结果。接入真实逐步生成还需要每时刻可观察输入、owner准入、动作状态转移和不可回放的费用归属；源码 solver 的返回策略不是这些执行权限。
