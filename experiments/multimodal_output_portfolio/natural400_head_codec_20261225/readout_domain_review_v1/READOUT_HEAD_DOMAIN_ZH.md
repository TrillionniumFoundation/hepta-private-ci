# Full400 readout 到四模态 head 的准入域：精确实数界与浮点边界

## 结论与范围

当前两个冻结模块的准入域不能直接视为包含关系。readout 对每个 cell 的质量允许最多 \(2\cdot10^{-14}\) 的负值，并允许总质量偏离 1；head 却把全部 16 个特征统一限制为 \(|f|\le 1+2\cdot10^{-9}\)。即使先在实算术下解释这些容差，后八个 moment 特征的可达上界也是
\[
  1+2\delta+48\epsilon
  =1.00000000200096,\qquad
  \delta=10^{-9},\quad\epsilon=2\cdot10^{-14}.
\]
原 head 的实数阈值少 \(48\epsilon=9.6\cdot10^{-13}\)。这是接口范围问题，不是梯度差分误差，不应改 FD 的步长或阈值解决。

本说明只读冻结源码并给出证明。没有 import 数值模块、运行构造、重新执行 28 或 25 项资格，也没有改变其原字节。第 2 节给出理想实数多面体的 sharp 界；第 4 节明确区分实际 F64 准入的 computed sum、存储权重和运算舍入。后者的条件包络不能冒充当前全部底层数值实现已经获得独立 IEEE 资格。

## 1. 对应的真实源码

原 interface packet 为 Git blob
30816b315d40fb688b4c1d1271c356a9b4be082d。本次完整读回：

- natural400_readout.py：3691 B，SHA256 5fe22d6e5ac0e063e6438e1fe96603457ca87334a9964cc129686204e5e3f86a；
- qvi_batch.py：15187 B，SHA256 40bb9a0d9de91a45b35a3cefd34e43e1b31c93cf9036fe9a6a2bbbad7331c7ca；
- natural400_common.py：1156 B，SHA256 93cfa8cc2da4a19aeeab2a8f9c4025a518aa79a8c5a5f62ce426c0ec10875e97。

head 当前原文为 natural400_heads.py：4196 B，SHA256
5e38f2c8270d3a8a84257f40c154cfccca7f2d834f3814a295b1bcb80e52bdeb，
完整包含于新文档修订 packet d9fbbcfee8d74ec8e5dda8492a8126e021d85092。该 Python 文件与旧候选逐字相同。

每个 cell 有 40 个 active、8 个 age 和 1 个 escape 质量，共 **49** 个。负值检查同时包括 escape，不能把它当成天然非负的例外。源码依次计算
\[
 \widehat T=\operatorname{fl}\bigl(
       \operatorname{fl}(\mathrm{sum}(A)+\mathrm{sum}(G))+E\bigr),
 \qquad |\widehat T-1|\le\widehat\delta.
\]
前 8 个输出是 boundary 的仿射缩放；后 8 个输出是下式的缩放：
\[
 M=\sum_{j=0}^{39}\alpha_j A_j+
       \sum_{k=0}^{7}\beta_k G_k+E,\quad
 \alpha_j=\frac{j+1/2}{40},\quad
 \beta_k=\frac{k+1/2}{8},\quad F=2M-1.
\]
代码实际使用已存储的 F64 权重及 NumPy 计算，不是自动使用上式的精确有理数。

## 2. 理想实数准入域的 sharp 界

先明确本节模型：\(\alpha,\beta,\epsilon,\delta\) 是写出的精确实数，所有求和为实数求和；设 \(m_i\ge-\epsilon\)，\(T=\sum_{i=1}^{49}m_i\in[1-\delta,1+\delta]\)，且 \(1-\delta+49\epsilon\ge0\)（本 profile 满足）。权重向量 \(w\) 具有
\[
 \min_i w_i=1/80,\quad\max_iw_i=1,\quad
 \sum_iw_i=20+4+1=25.
\]
令 \(v_i=m_i+\epsilon\ge0\)，则
\[
 \sum_i v_i=T+49\epsilon,\qquad
 M=\sum_iw_iv_i-25\epsilon.
\]
这是固定总质量的非负单纯形上的线性函数，故其两端都可达：
\[
 \frac{T}{80}-\frac{1951}{80}\epsilon
       \le M\le T+24\epsilon.
\]
下端把全部 \(v\) 放在第一个 active 槽；上端把全部 \(v\) 放在 escape。其余 48 槽各取 \(-\epsilon\)。因此完整区间为
\[
 \boxed{\frac{1-\delta}{80}-\frac{1951}{80}\epsilon
        \le M\le 1+\delta+24\epsilon,}
 \tag{1}
\]
以及
\[
 \boxed{-\frac{39}{40}-\frac{\delta}{40}
              -\frac{1951}{40}\epsilon
        \le F\le 1+2\delta+48\epsilon.}
 \tag{2}
\]
这里的 1951 是 \(25\cdot80-49\)，不是另加的数值安全系数。

代入声明的十进制精确常数，下端为
\(-0.9750000000259755\)，上端为 \(1.00000000200096\)。
这个范围的正负两侧并不对称；绝对值阈值的真正压力在正上端。

boundary 的理想实数关系为
\[
 B=2(b-\mathrm{LOW})/\mathrm{SPAN}-1.
\]
若 \(\mathrm{SPAN}=\mathrm{HIGH}-\mathrm{LOW}=0.4\) 为精确数且
\(b\in[\mathrm{LOW}-\beta,\mathrm{HIGH}+\beta]\)，则
\[
 -1-2\beta/\mathrm{SPAN}\le B\le1+2\beta/\mathrm{SPAN};
\]
\(\beta=2\cdot10^{-14}\) 给出 \(\pm(1+10^{-13})\)。
实际 F64 的 HIGH、LOW、SPAN 不能未经说明代入这个十进制恒等式；精确机器端点见第 4 节。

## 3. 可检查的反例规格，尚未执行

取精确 dyadic 常数
\[
 a=2^{-46},\qquad \ell=17592\,2^{-44},
\]
令 40 个 active 与 8 个 age 全取 \(-a\)，escape 取
\(1+\ell+48a\)，boundary 取 \(-1/4\)。这些值都是有限、精确可表示的 binary64 数。它们满足
\[
 0<a<\epsilon,\quad 0<\ell<\delta,\quad T=1+\ell.
\]
理想特征恰为
\[
 F=1+2\ell+48a
   =1+35196\,2^{-44}>1+2\cdot10^{-9}.
\]
最后的不等式可直接乘 \(2^{44}\) 检查：
\(35196>35184.372088832\)。反例处在 mass/negative 容差内，且 head 上界缺口远大于一个末位浮点间距。

这只是预先给出的原字构造和代数推论，本文不把它写作“实际执行已拒绝”的记录。若未来用它做接口资格，应分别保存实际 state 验证、readout 返回和 head 拒绝，并在固定 F64 环境下先规定断言。不得以重跑已通过的 28/25 矩阵替代这项新组合边界检查。

## 4. 实际 F64 域不能省略的三层

### 4.1 精确存储字层

令 \(\widehat\epsilon,\widehat\delta\) 是源码常数对应 F64 字的精确有理值。令
\(\bar w_i\) 是 readout 已存储的权重字的精确有理值，
\[
 \bar w_{\min}=\min_i\bar w_i,\quad
 \bar W=\sum_i\bar w_i.
\]
escape 权重是精确 1，age 权重也是 dyadic；active 权重一般经过除以 40 的舍入。因此不能把 \(\bar W=25\) 当成未经验证的字级事实。

若能证明实际存储质量的精确和 \(T\in[T_L,T_U]\)，完全相同的单纯形推导给出精确字级线性量的 sharp 包络
\[
 M_L=\bar w_{\min}(T_L+49\widehat\epsilon)
                      -\widehat\epsilon\bar W,\qquad
 M_U=T_U+49\widehat\epsilon-\widehat\epsilon\bar W.
 \tag{3}
\]
这里仍未包括 dot 运算本身的舍入。

### 4.2 一项明确的充分 IEEE 包络

下面是可用于新 profile 的**条件定理**，不是当前 NumPy/BLAS 后端已被证明的事实。假设：

1. binary64 round-to-nearest；每个非溢出基本加乘满足 usual relative bound \(u=2^{-53}\)，逐步绝对下溢项用 \(\eta=2^{-1074}\) 保守覆盖；
2. mass reduction 为原 49 项的加法树，不重复或改变项，至多 48 个有效加法；moment 两个 dot 加组合符合至多 98 个有效舍入操作的误差包络，FMA 或更高精度积累可以采用不差于此的证明；
3. 全部需用的中间值有限；只读环境身份不能替代这些算术假设。

定义
\[
 \gamma_k=\frac{ku}{1-ku},\qquad
 \zeta_k=\frac{k\eta}{1-ku}.
\]
设 \(S=\sum_i|m_i|\)。负质量门给出
\(S\le T+98\widehat\epsilon\)。对 mass reduction，
\[
 |\widehat T-T|\le\gamma_{48}S+\zeta_{48}.
\]
通过原 mass 门时 \(\widehat T\) 在 1 附近，最后减 1 可由 Sterbenz 条件精确解释。因此可取
\[
 T_U=\frac{1+\widehat\delta+
               98\gamma_{48}\widehat\epsilon+\zeta_{48}}
                 {1-\gamma_{48}},\qquad
 T_L=\frac{1-\widehat\delta-
               98\gamma_{48}\widehat\epsilon-\zeta_{48}}
                 {1+\gamma_{48}}.
 \tag{4}
\]
将 (4) 代入 (3)，再定义
\[
 E_M=\gamma_{98}(T_U+98\widehat\epsilon)+\zeta_{98}.
\]
因 \(0<\bar w_i\le1\)，它保守覆盖 weighted dot 的绝对误差。
令 \(\operatorname{down},\operatorname{up}\) 是对精确有理端点的向下/向上 binary64 舍入；最终充分区间是
\[
 \boxed{
 \operatorname{down}(2(M_L-E_M)-1)
 \ \le\ F_{\mathrm{machine}}\ \le\
 \operatorname{up}(2(M_U+E_M)-1).}
 \tag{5}
\]
在该有界范围内乘 2 不溢出且是精确二进制缩放，最后减法由端点外向舍入覆盖。式 (5) 是保守包络，不宣称枚举了所有 IEEE 可达输出的最紧极值。它明确计入 \(\widehat T\neq T\)、\(\bar W\neq25\) 和 dot 舍入；不把某个临时“多放一点 tol”冒充推导。

若实际后端不满足上述操作包络，必须先证明其替代包络或在新的组合接口中使用可验证的数值核心。不能仅引用 NumPy 的 dtype 名字便声称 (5) 已覆盖任意实现。本文不选择一个未经执行资格的十进制常数写回旧源码。

### 4.3 boundary 的字级单调端点

设实际比较端点为
\[
 b_-=\operatorname{fl}(\mathrm{LOW}-\widehat\beta),\qquad
 b_+=\operatorname{fl}(\mathrm{HIGH}+\widehat\beta),
\]
SPAN 是源码实际存储的正 F64 字。令 \(\Phi(b)\) 严格遵循
“2*(b-LOW)/SPAN-1” 的操作顺序。在固定普通 IEEE 舍入语义下各操作对 \(b\) 单调，故机器 boundary 输出的极值就是
\[
                 \Phi(b_-),\qquad\Phi(b_+).
 \tag{6}
\]
这避免了把 \(\mathrm{HIGH}-\mathrm{LOW}\) 的精确实数差与存储的 SPAN 偷换。式 (6) 可以在未来用精确有理的逐操作舍入 oracle 生成；本次没有执行该 oracle。

## 5. 真实 QVI 的非负不变量及其限度

对于实算术的 **cold start**：

- deposition 的 B3 权重在 \(0\le t\le1\) 非负，归一后和为 1；初始 age/escape 为 0；
- step 明确拒绝负 right/left/stay。之后 active 更新是旧 active 的非负传输加旧 age0 与新 deposition 的乘积；
- 左端 loss 进入最后 age，age 向前移，右端 loss 进入永久 escape，释放的 age0 以同一份质量回到 active；
- 因此每步非负且总质量守恒。boundary 的更新是保持区间的凸组合，前提是原参数/状态通过原有物理门。

这证明的是具体冷启动、正确 stencil 与实际 FIFO 顺序的实数不变量，不包含通过 rollout 的 state 参数注入任意容差允许状态的情形。

F64 下还必须分开两件事。已经非负且有限的量相乘/相加不会凭空产生负有限值；B3 两个中间多项式在实数上至少为 1，另两个为非负幂，因而在已证明的普通有界舍入误差下也可保持非负。然而，浮点 B3 归一以及反复加乘不会自动保持精确总质量 1，也没有在本文给出任意长轨迹的累计舍入定理。实际 validate 接受的是容差，而非精确守恒等式。

更关键的是，readout 的公开域明确比这个冷启动可达集合宽。不能拿“实际轨迹通常非负”来证明整个旧 readout 域都能进入旧 head。旧 28 项的成功和新的 25 项 head/codec 资格也不是该全域包含关系的证明。

## 6. 最小组合修复建议（新 profile，尚未实施）

首选保留两个旧资格版本，新增一个明确的 **state-to-head composition entry**：

1. 输入是原 full400 state 和 head owner；新入口调用现有 readout 生成并拥有原字 feature 与 tape，而不是把调用者自填的 16 维数组当成物理 readout。
2. 在新版本中把 head 的实际仿射/tanh 运算提成私有的已准入 helper；运算顺序、所有参数/输出字、analytic VJP 保持原公式。原公开 forward(owner,features) 继续保留旧域门；新 composition 入口按新声明的 readout 来源域进入 helper。不得提供“skip check”公共布尔开关。
3. 若该新入口仍要求显式 feature box，就分别给 boundary 与 moment 分量使用 (5)/(6) 或经过独立证明的后端等价包络。所有界由已绑定的常数/存储权重/算术契约生成并向外舍入，不能直接把实数 (2) 当成机器界。
4. 另一种更窄但明确的合同是只接受已经证明的非负冷启动可达状态，并另核机器质量/输出范围；这必须声明是新域限制，不能称旧 readout 全域被覆盖。
5. 不修改 state 质量，不 clip/归一化 feature，不重定义旧 head 参数，不调整 FD 阈值。readout 与 head 的 provenance/tape 需要同时绑定，实际 readout 调用和任何拒绝都计费保留。

这里“私有 helper”是新显式接口的实现分层建议，不是声称 Python 对象可提供对抗性不可伪造保证。内容 seal 检查属于当前研究输入/原件身份合同；新的 composed 入口必须由自身实际调用 readout 得到返回，不能因为调用者填了同名 Tape 字段就推定来源。

实数域 (2) 很小且有界；固定参数盒 \(|W|,|b|\le4\) 下每个 raw head 值满足
\[
 |z|\le4+4\sum_{j=1}^{16}|f_j|.
\]
因此这个接口修复不要求改变 head 的非线性或引入数值上无界的特征输入。浮点 finite-return 门仍应保留；拒绝不得伪装成零调用或自然媒体成功。

这份建议是后续版本的最小工程合同，不属于本次已经冻结的 25/28 资格。其实际实现、源冻结和任何新边界资格必须另行留下身份与首次结果。
