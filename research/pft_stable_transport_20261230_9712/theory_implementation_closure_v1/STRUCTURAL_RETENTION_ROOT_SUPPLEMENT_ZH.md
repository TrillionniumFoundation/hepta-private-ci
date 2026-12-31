# 结构保持与分布式求解：Root 补充及接口条件

## 审阅依据与结论

本补充绑定既有 minimax 主稿 f54e5b9591ab161fefc7f462a88c2d933437fb66 / blob b2ac400ce4df0073cf74e742cc6cc3764fd2da6e，及 PDHG 主稿 9355d04a20fb01f4f409273512d180acd25a046a / blob 01b6a1674c2948bf2ff047c8ccfb0a75af1eb894。两份原稿及两份独立终审均已全文读取。原主稿保持原字节；本目录保存审阅，以下补充须与原稿一同适用。

minimax 的结构振幅、凸优化、可达性、原/对偶、残差下界和 PDHG 的共同对偶、精确算子范数、严格步长与收敛证明成立于其已给条件。补充的作用是明确从数学对象接到序列、数据、分布式实现时不能省去的前提。

## 1. 序列 KL 必须保留初始分布

令父序列的共同初态/初始 prompt 分布为 \(\mu\)，候选为 \(\nu\)。固定相同词表、分词器、历史含义、温度与 EOS 吸收规则，长度上限为 T。用有限 logits 定义每个条件 token 分布 \(p_t(\cdot\mid h)\)、\(q_t(\cdot\mid h)\)。若 \(\mu\ll\nu\)，则对 joint path law 有
\[
D_{\rm KL}(P\|Q)=D_{\rm KL}(\mu\|\nu)
 +\sum_{t=1}^{T}\mathbb E_{P}
 D_{\rm KL}\!\left(p_t(\cdot\mid H_{t-1})\|q_t(\cdot\mid H_{t-1})\right).
\]
直接将 path 概率之比写为初始密度比乘各条件概率比，取 log 和父期望即可证明。EOS 后两个条件分布都在吸收 token 上，后续项为零。

若对所有父过程可能到达的前缀都有振幅预算 \(r_t(h)\)，则逐项界为 \(r_t(h)^2/(8\tau^2)\)。统一 \(r_t\le R_\nu(W)+\eta\) 时，原式 (27) 的正确一般式是
\[
D_{\rm KL}(P_{\le T}\|Q_{\le T})
\le D_{\rm KL}(\mu\|\nu)
 +\frac{T(R_\nu(W)+\eta)^2}{8\tau^2}.
\]
共同固定 prompt 或共同初始分布使首项为零。若 \(\mu\not\ll\nu\)，joint KL 可以无穷，不能只报后面的有限上界。反例：令 W=0、后续条件分布完全相同，但两个初始 prompt 支持不交；右端若误删初始项为零，真实 joint KL 却为无穷。这也说明固定比较 prompt 的条件 KL 与随机 prompt 的 joint KL 是两个对象。

小采样分布 KL 不保证 greedy 字符串、任务成功或 NDU 价值；这些目标须另外验收。

## 2. 逐坐标 raw 门与完整振幅门的精确关系

设真实未编辑 outside 非空且全为零位移。对原结构集合 \(\mathcal H\)，定义
\[
A_{\rm raw}(W)=\sup_{h\in\mathcal H}\max_{1\le j\le k}|w_j^\top h|,\qquad
R(W)=\sup_{h\in\mathcal H}\operatorname{osc}(0,w_1^\top h,\ldots,w_k^\top h).
\]
在每个 h 上，零项给每个 \(|w_j^\top h|\le\operatorname{osc}\)；任意两项之差绝对值至多两倍最大绝对值。取 supremum 得
\[
A_{\rm raw}\le R\le2A_{\rm raw}.
\]
两倍常数可达到：取两个编辑位移 a 与 −a，outside 为零。

因此 \(R(W)\le\varepsilon\) 足以通过整个结构域上的 raw \(\varepsilon\) 门，反向不成立。即使最优结构振幅 \(R_*>\varepsilon\)，也不能宣布 raw 门不可行；只有 \(R_*>2\varepsilon\) 才排除同一约束下、整个 \(\mathcal H\) 上的 raw 门。即便如此，若固定主体的实际可达集合严格更小，也不能进一步断言其实际 raw 门无解。

保护域与结构域应在接口里显式标记；不得把相同数值阈值套在不同半范数后比较失败。

## 3. 硬保护的降维和对偶残差范围

本文取 d≥1、k≥1；k=0 是无编辑变量的独立退化分支，应直接检查目标是否已满足。

令 K 的列为保护特征，N 的列是 \(\ker K^\top\) 的正交基。则
\[
WK=0\iff W=ZN^\top.
\]
这减少优化变量，但原 LayerNorm 的 d、\(\beta,\Gamma\)、\(P=I-\mathbf1\mathbf1^\top/d\) 不变。把 d 换为 N 的列数、或另建较小 P，会改变结构集合及优化目标。

残差下界只在目标/保护特征属于
\(U=\operatorname{span}(\{\beta\}\cup\operatorname{ran}(\Gamma P))\)
等已给条件下成立。\(M\) 为合法对偶原子组合，\(E=-YX^\top-M\)，且有严格正下界
\(R(W)\ge c\|W\Pi_U\|_F\)，才可用
\[
R_*\ge
\frac{\max(0,b)}{1+\|E\Pi_U\|_F/c}.
\]
b、c 取可靠下界，残差范数取可靠上界；原子成员资格、非负乘子及支持函数有效域必须独立验证。

不能忽略 U 外的真实约束：取 \(\beta=e_1,\Gamma=0,H=e_2\)，要求 \(w^\top H=1\)。权重 \(w=e_2\) 的结构风险为零。若把 \(E=-e_2\) 投到 U 后丢为零，再把 b=1 代入上式，会伪造下界1。原稿的特征范围条件恰好排除该错误。

## 4. 分布式 PDHG 的独立接口

所有目标 token 属于同一冻结的 k 个可编辑行；outside 非空且保持不变。目标 margin 常数由同一父版本、同一上下文的完整有限 logits 构造。目标在 outside 时须另立约束，不能套用把目标坐标自由编辑的投影。

公共标量 s 与矩阵 Y 在欧氏乘积内积中各计一次。多个 owner 的一致副本不重复计权。物理 feature 坐标分区必须完整、无重复；缺块不能作为零块。

全局对偶预算是所有 pair 共享的单一预算；独立给每个 pair 预算1会改变问题。精确 PDHG 结论采用精确投影、同步完整参与、共同版本、存在鞍点，以及 \(\tau\sigma\|L\|^2<1\)。固定非零投影误差、量化通信、陈旧消息或掉线须另给误差/调度定理。

## 5. 通信载荷与精度合同

k=3、M=44、pair 数 J=6 时，三个顺序 collective 共归约 \(4J+kM=156\) 个标量。按每标量 binary64，逻辑载荷为1248 B；14个owner树形归约再广播为32448 B/轮全网数值载荷。身份、头部、验证、启动、重传和最终检查尚须另计。

这里的8 B是实现精度模型。精确实数迭代中的平方根和投影值一般不能被固定64 bit无损编码；156个精确标量的理论算法与1248 B的实际程序不能直接等同。因此不能从理论的 \(O(1/N)\) restricted gap 推出某个未分析浮点实现的同一收敛常数或速度。

新增 uniform feature 误差项 \(\nu\|v_p\|\) 时，对偶域有三个分量：
\[
\sum_p\max(|s_p|,\|u_{p,1}\|,\|u_{p,2}\|)\le1.
\]
其欧氏半径至多 \(\sqrt3\)：每块平方和至多 \(3q_p^2\)，且 \(\sum q_p\le1\)。原双分量域的 \(\sqrt2\) 不能直接保留。投影先检查输入已在预算内；仅超预算分支才强制公共预算等号。此扩展的保守通信数为 \(5J+kM\)，仍为三个依赖轮次。

## 6. 同期有限实现的准确位置

另一个并行研究提交 d5062be761f0bda6b30b779f6c601c5d957ef37d 已报告一次三维、4096步 PDHG 有限实现：存储点 (0,−2,−1)，结构平方风险6，精确原/对偶 gap 上界约 \(1.36\times10^{-11}\)。该提交的 README、RESULT.json 与 PROCESS_STATUS.json 已读取。Root 本次没有重跑轨迹，也没有完成其全部程序源码审计，故不把这三份读取称为新的独立运行或完整复验。

该例的 owner 是同一进程内模拟，风险上界改善25%针对解析例，而非实际LLM token KL或多机速度。旧“无实际实现”的时间点描述仍保留在原审阅中；当前状态已更新为存在这一有限实现证据。真实d=128的结构候选、实际 \(\gamma,\beta\) 及其native误差域仍须按具体工件绑定。

## 来源

- 两份原理论及本目录的两个独立审阅给出本问题的完整公式和推导。Root 本补充中的序列链式分解、factor2关系及接口反例是逐式推导。
- Boyd 与 Vandenberghe，《Convex Optimization》，§4.4.2、§5.2.3。Root已读取SOCP和refined Slater相关段落，未声称全文重读：https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf 。
- Chambolle 与 Pock，作者2010技术稿，Algorithm1、Theorem1及相关§3.1能量式；用于核对已发表算法框架，未声称取得2011期刊全文：https://optimization-online.org/wp-content/uploads/2010/06/2646.pdf 。正式发表记录：https://doi.org/10.1007/s10851-010-0251-1 。

本补充无新模型、数组、求解器、资格、native或云执行。它明确证明与实现的合同，不替代当前真实数据的保持性、全模型实现或多运营商收益证据。

