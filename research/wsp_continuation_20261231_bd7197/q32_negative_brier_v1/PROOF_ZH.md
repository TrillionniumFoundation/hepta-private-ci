# Negative-Brier Q32 递推：投影不触发与线性折扣误差

## 1. 来源及问题边界

本附注逐字绑定 SOURCE_ORIGINS.json 中四份源：Trader consumer tree eced352d7d83c416aa7d100f54cc584ce1593eb8 的 deployed_source/learn/laya_cell/native.py、native_reference/native_main.rs、native_reference/legacy_recursive.rs，以及 private-ci commit 78fdb0cf8537e3a84fc6e0a849707559c80881e8 的 codex-rs/hepta-ndu/src/fixed.rs。原字均随包保留，组件不导入或执行它们。

Python predictive_utility 的入口要求 1≤N≤512、有限 loss 且 0≤loss≤浮点字面量 2.00001；构造 instant=-loss/N 和非负时间差的一小时指数 discount。Rust reference utility 入口把有限数乘 2^32 后 ties-even 舍入，终端取零、上下界取 ±8。legacy_recursive.rs 逆序执行整数乘法、加 instant、clamp；fixed.rs 使用带符号的 magnitude/quotient/remainder ties-even。

来源中还存在不能省略的集成边界。Python proposal 发 op="laya_proposal" 与 layers/base_id；所给 reference native_main.rs 的 dispatcher 是 op="proposal" 与固定 562 个 baseline/candidate 整数。这四份源足以定位这里研究的 utility 算术，不能单凭它们声称当前完整 proposal 协议和部署 binary 已闭合。Rust reference 的历史 digest 标签还包含 huber/return-divided-by-100bps，而所给 Python producer 实际传负 Brier；文字标签本身不改变公式，也不证明任务语义一致。

本附注首先给出明确整数输入域上的全域证明；随后说明从 binary64/JSON 入口进入该域的条件。有限 checker 只验证固定病例及本机 Python 入口端点，不是 Rust、HIA、SDK、模型或真实数据的执行资格。原 Rust 的非零 digest、sequence、事件唯一性等验证规则未由这个算术组件代行。

## 2. 整数域与投影不触发

设

\[
Q=2^{32},\quad \overline L=\frac{100001}{50000}=2.00002,\quad
B_N=\left\lceil\frac{\overline LQ}{N}\right\rceil,\quad 1\le N\le512.
\]

输入满足 \(-B_N\le I_i\le0\)、\(0\le D_i\le Q\)，所有量为整数。终端 \(W_N=0\)，递推为

\[
W_i=\operatorname{clamp}_{[-8Q,8Q]}
 \left(I_i+\operatorname{RNE}(D_iW_{i+1}/Q)\right).
\]

RNE 是最近整数、恰半取偶；负数也先作绝对值的 ties-even，再恢复符号，与绑定 fixed.rs 相同。

**负整数收缩引理。** 若整数 \(w\le0\)、\(0\le D\le Q\)，则

\[
w\le \operatorname{RNE}(Dw/Q)\le0,\qquad
|\operatorname{RNE}(Dw/Q)|\le |w|.
\]

理由是 \(Dw/Q\in[w,0]\)。区间两个端点都是整数，最近整数舍入不可能越过它们。该结论不需要在幅度包络里额外累加半个整数。

逆序归纳得

\[
-(N-i)B_N\le W_i\le0.
\]

基点 \(W_N=0\)。若后继已在 \([-(N-i-1)B_N,0]\)，引理保持 continuation 在相同包络，添加 \(I_i\in[-B_N,0]\) 后落在所述区间。又由 ceiling 的严格界，

\[
NB_N<\overline LQ+N\le\overline LQ+512<3Q<8Q.
\]

因此每一步 raw sum 已严格位于 clamp 界内，投影计数恒为零。这里对全部满足整数域的输入成立，不仅是即将核验的 24 条路径。

结果幅度小于 \(3Q<2^{34}\)，远小于 signed i64 界。乘积 \(|D_iW_{i+1}|<3Q^2<2^{66}\)，远小于 signed i128 界；中间加法同样落在上述小幅度区间。Rust 的浮点转 i64 行为不在本整数引理内；入口条件在第 4 节单列。

## 3. 对精确线性折扣和的误差

令 \(d_i=D_i/Q\)、\(u_i=W_i/Q\)，在相同的**已量化整数输入**上定义精确有理递推

\[
v_N=0,\qquad v_i=I_i/Q+d_iv_{i+1}.
\]

它等于完整的线性折扣和

\[
v_i=\sum_{k=i}^{N-1}\left(\prod_{j=i}^{k-1}d_j\right)I_k/Q.
\]

由于投影不触发，唯一新增误差来自每步 continuation 乘法的最近整数舍入。写

\[
\delta_i=
 \operatorname{RNE}(D_iW_{i+1}/Q)/Q-d_i u_{i+1},
 \qquad |\delta_i|\le\frac1{2Q}.
\]

最后一步后继恰为零，所以 \(\delta_{N-1}=0\)。设 \(e_i=u_i-v_i\)，有

\[
e_i=\delta_i+d_ie_{i+1}.
\]

逆序展开，并用 \(0\le d_i\le1\)，得到每个位置的界

\[
|e_i|
 \le\frac1{2Q}\sum_{k=i}^{N-2}\prod_{j=i}^{k-1}d_j
 \le\frac{\max(0,N-i-1)}{2Q}.
\]

空乘积等于 1，空和等于 0。特别地，

\[
|u_0-v_0|
 \le\frac1{2Q}\sum_{i=0}^{N-2}\prod_{j<i}d_j
 \le\frac{N-1}{2Q}
 \le\frac{511}{8589934592}.
\]

checker 在每个状态保存精确 Fraction 值、带符号误差、加权界和均匀界，并逐状态核对误差递推。此界不包含原 loss、discount 的量化误差，也不包含把真实时间过程替换成给定折扣序列的建模误差。只有另外给出这些误差及其传播条件，才能扩展成未量化目标的总误差。

## 4. 从 Python 最大 loss 入口进入包络的条件

记精确十进制 \(L_0=200001/100000=2.00001\)，binary64 unit roundoff \(u=2^{-53}\)。在通常的正确最近舍入 binary64 字面量和除法条件下，入口上限的 binary64 值 \(L_{64}\) 满足 \(L_{64}\le L_0(1+u)\)，最大端点除法满足

\[
\operatorname{fl}(L_{64}/N)
 \le L_0(1+u)^2/N < \overline L/N.
\]

这里 N≤512，最大端点除法处于正常数范围。对于所有更小的有限非负 binary64 loss，使用正确舍入除法的单调性即可受这个端点控制；无需错误地假设所有小输入都不是次正规数。

若乘 \(Q\) 是精确的二次幂尺度变换，JSON 运输后由 Rust 解析回相同的 binary64 数，且 Rust q 使用源中 ties-even，则舍入单调性与整数上端点给出 \(-B_N\le I_i\le0\)。已由 Rust 入口验证的 discount binary64∈[0,1] 同理量化为 \(D_i\in[0,Q]\)。

本机 checker 预定只检查 512 个最大 loss 端点：记录 binary64 字、Python JSON 往返字、精确主机有理值与 Python ties-even 量化结果。它不会调用 Rust serde_json、libm 的 exp、部署 binary 或真实 native port，不能把这 512 次观察升级成这些未测组件的全域性质。sys.float_info 的格式核验也不是完整 FENV/libm/编译器正确性证明。

Python producer 的最后一个 discount 为 1。24 条整数病例为了覆盖允许的 reference 算术域，对每条路径使用固定 D 模式，包含最后一项；最后 continuation 为零，因此该项不影响结果。不能声称这些全部原始 discount 数组都由所给 producer 逐字产生。

## 5. 与全局均值–方差 NDU 的目标区别

取 N=1、discount=1。三条确定性路径的整数 instant 分别为 \(-Q,0,-2Q\)，量化精确且投影不触发。

把第一条组成 law A：\(G=-1\) 恒定；把后两条组成 law B：\(G=0\) 与 \(G=-2\) 各占一半。于是

\[
E[G_A]=E[G_B]=-1,\qquad
\operatorname{Var}(G_A)=0,\quad \operatorname{Var}(G_B)=1.
\]

这两 law 的期望标量 Q32 utility 都为 -1。若另外定义完整 law 的全局目标

\[
\Phi=m-\beta\Delta\left(\sqrt{1+\operatorname{Var}(G)/\Delta}-1\right)
\]

并取 \(\beta=\Delta=1\)，则 \(\Phi_A=-1\)，\(\Phi_B=-\sqrt2<-1\)。严格不等式只需 \(2>1\)，不需要数值求根。

因此这个逐路径线性折扣递推不能单凭自身的期望标量区分这两种风险。此处没有声称任何实际 checkpoint 实现了这两个 law，也没有禁止另取完整分布、充分矩或另一个风险算子计算全局 NDU；区别在所计算的目标，而不是名称。

## 6. Receipt、proposal 与权重编辑

绑定 Python 源在候选已经选定后，把 utility_id 作为 modulator_digest 传入 proposal；reference proposal 同样接收已有 baseline/candidate 和 digest，构造其差分并要求独立接受。所给路径没有用本次标量 utility 搜索动作、生成权重候选或优化完整收益分布。

同样，legacy_recursive.rs 明确要求上游认证来源、合法动作与 outcome observer。传入的 digest 不会自行证明这些事实。本组件只保存来源身份、数学与有限核验原件，不授予参数事务接受权、交易权限或生产采用。

## 7. 可执行组件的范围

源和有限病例在首个测试前冻结。唯一实际执行权属于 Root；当前只做源码保存与 AST 检查。预定 512 个 N 包络、512 个主机最大端点、24 条固定路径、6 个 signed tie 与 3 条反例路径；不择样、不使用 RNG、不更改门槛来迎合结果。

预定 Q32 步数为 \(4(1+2+3+7+64+512)+3=2359\)。额外 6 个 tie 使独立 round(Fraction(product,Q)) 比较数为 2365；512 个主机 float round 另计，不能混入这 2365。整个 Fraction 运算数量没有全面逐操作计量，报告不会把这一个比较计数冒称全部算术成本。有限组件成功也不能替代这份全域证明的前提或部署资格。
