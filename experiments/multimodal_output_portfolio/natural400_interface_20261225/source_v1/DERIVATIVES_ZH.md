# natural400 接口导数与资格范围

本候选只有源码和环境元数据。四个根代理模块逐字保留，尚不包含数值资格结果。

## 输入映射

固定 N=2，四组 768 维向量 z 与四个输入侧缺失比例 c：

\[
s_{nm}=\tanh(W_mz_{nm}+a_m),\quad
j_n=(s_{n1},\ldots,s_{n4},c_n),\quad
x_n=\tanh(Fj_n+d).
\]

W/a/F/d 形状分别为 (4,4,768)/(4,4)/(5,20)/(5,)，共 12,409 参数。缺失比例直接接入融合层。输出余切给出
\[
\bar f=\bar x\odot\tanh'(Fj+d),\quad
\bar j=F^\top\bar f,\quad
\bar r_m=\bar j_m\odot\tanh'(W_mz_m+a_m).
\]
故 \(\bar F=\sum_n\bar f_nj_n^\top,\bar d=\sum_n\bar f_n\)，
\(\bar W_m=\sum_n\bar r_{nm}z_{nm}^\top,\bar a_m=\sum_n\bar r_{nm}\)，
\(\bar z_{nm}=W_m^\top\bar r_{nm}\)，missing 余切为 joined_bar 最后四维。
原模块用 \(4e^{-2|u|}/(1+e^{-2|u|})^2\) 实现 tanh 导数。

六检查为 stem_w/b、fusion_w/b、embedding tangent、missing。embedding 方向投影至各单位球的切空间，双侧采用
\(z_\pm=\operatorname{rowunit}(z\pm h v)\)；实数单位 z 和切向 v 下，retraction 的零点导数等于 v。F64 只主张固定容差资格，不主张精确实数归一或全局 IEEE 导数。missing 在固定内部 fixture 上双侧扰动，不裁剪。

## 全 400 状态读出

每观察 b/A/G/E 分别为 8/320/64/8 字。16 特征为
\[
o_i^b=2(b_i-\mathrm{LOW})/\mathrm{SPAN}-1,\quad
o_i^m=2(\sum_j A_{ij}(j+1/2)/40+\sum_k G_{ik}(k+1/2)/8+E_i)-1.
\]
对应 ambient VJP：
\[
\bar b=2\bar o^b/\mathrm{SPAN},\quad
\bar A_{ij}=2\bar o_i^m(j+1/2)/40,\quad
\bar G_{ik}=2\bar o_i^m(k+1/2)/8,\quad \bar E=2\bar o^m.
\]
读出消费四组状态，但 400→16 是有损映射，不可逆。四检查为内部 boundary 方向、逐 cell active 零和、age 零和，以及 escape 方向配同 cell active 的均匀反向质量补偿。没有剪切或重归一概率；原状态 mass tolerance 仍为 1e-9。余切不要求非负或质量为 1。

## 完整 16 tick 链

\[
s_0=\mathrm{Init}(p,x,A_0),\ s_{t+1}=T_p(s_t,x),\
L=\langle\ell,\mathrm{Readout}(s_{16})\rangle .
\]

p 为原 76 body 参数，A0 为 8×6 adapter。读出四组余切按 boundary/active/age/escape 顺序传入 q.State。q.pullback 接收该 terminal 和全零 (17,2,8) 额外 boundary credit。零 credit 表示没有另外的逐时刻 loss，不能解释为省略 terminal readout。

动态反传返回 body_bar、逐 tick held_bar 与完整初态余切。随后恰好一次 initial_pullback，合并
\[
\bar p=\bar p_{\mathrm{dyn}}+\bar p_{\mathrm{initial}},\quad
\bar x=\sum_{t=0}^{15}\bar x_t+\bar x_{\mathrm{initial}}.
\]
再沿原输入 tape 做一次输入反传。原 q.pullback 不包含 initial deposit 导数，因此 initial_pullback 不能省略或重复。五链检查为 body、adapter、stem_w、fusion_w、embedding tangent。

## 固定数值门与费用

15 方向共用 h=2^-13：
\[
|d_{\rm AD}-[L(+h)-L(-h)]/(2h)|
\le 10^{-8}+2\cdot10^{-5}\max(|d_{\rm AD}|,|d_{\rm FD}|).
\]
先保存完整实际数组、六比较标量与错误，再断言。完整成功应有 input forward/pullback=24/2、readout forward/pullback=20/2、rollout/initial_state/step=11/11/176、qvi pullback/initial_pullback=1/1。输入 owner/state_words 构造为 13/20，目标 reduction 30，解析分量 reduction 6+4×4+5=27。13拒绝和2合法替换构造单独计数。

176 是 N=2 batched tick 调用；352 sample-ticks 与 2816 cell-ticks 仅为派生乘积。所有 NumPy 算术并非逐 FLOP 计量。setup 单列模块导入和 fixture build。观察器只在原 qvi 的 initial_state/step 周围记录并各调用捕获原函数一次，finally 恢复，不改数学模块原字。

## 身份和有限范围

13拒绝固定包括 F32/shape/missing/norm/nonfinite/非法target keyword、破坏权重/输入tape、内容不同合法owner、mass defect/negative mass/boundary、内容不同合法readout state。内容 seal 不是秘密认证或实例唯一性；同字节独立对象不在拒绝承诺内。target=None 只触发签名错误，没有读取目标值。

fixture 是固定正弦的未训练合成参数、向量与余切，没有旧 bank、媒体、foundation encoder、codec、NDU/CE训练目标、参数更新、Rust/HIA执行。15方向不是 12,533 参数的全坐标证明。运行时间包含 fsync、完整 trace 与观察器，不是部署 latency benchmark。任何首次失败保留已付前缀，不调阈值、不缩 tick、不自动重跑。
