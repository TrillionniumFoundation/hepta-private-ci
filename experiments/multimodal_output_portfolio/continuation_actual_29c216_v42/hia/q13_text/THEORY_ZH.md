# Q13 文本 residual 的整块 forward / VJP

## 数学对象与实际用途

本片处理现存 `text_block.py` 的四个原缺字位置、94 个 ASCII 类、16 个实际 composed feature。原 owner 共有 6016 个 weight 和 376 个 bias，即 6392 个参数。原 `h2_raw.candidate_raw_pullback` 的文本支路先计算完整原 head 的 feature cotangent，再加 residual 的 additional_features。本片的 `h2_text_callsite.py` 位于这同一个合并位置，但必须显式选择坐标解释，不伪造旧 `BlockTape`，不把新梯度写回旧 F64 owner。

这里只接受恰好四个原 selected positions、固定 beta=1、feature 在 [-1,1]、weight/bias 在 [-4,4]。这些是新范围限制，拒绝不是 fallback。原 beta∈(0,1] 与少于四位置的泛化未实现。原 head 值在 host 中只加一次；bias 是原 residual bias，**不是**旧 Q13 composed 实验的 head+bias 合并常数。

设 Q=8192，X_j,W_rj,b_r 是 Q13 整数；对应实变量为 x=X/Q、w=W/Q、b=b/Q。r=94·slot+class，0≤r<376。新 native forward 输出

\[
R_r=Qb_r+\sum_{j=0}^{15}W_{rj}X_j,
\qquad r_r=R_r/Q^2.
\]

它是冻结量化词处的精确实仿射 residual。原 complete head 的对应 logit 在 host 做一次原 head+r；未选位置原字保留。没有新 target、codec 或训练调用。

## 精确 VJP 与 seed

对实 seed u_r=U_r/Q，reverse Core 输出三个 Q26 整数块：

\[
\bar X_j^{\rm out}=\sum_r W_{rj}U_r,
\quad \bar W_{rj}^{\rm out}=X_jU_r,
\quad \bar b_r^{\rm out}=QU_r.
\]

把这些输出除以 Q²，恰是实仿射映射对 x、w、b 的 VJP。输出坐标不是整数编码的导数：例如对编码整数 W 的导数还会多一个 1/Q，这不属于本接口。它不微分 nearest-even 量化、IEEE 运算、firstmax/codec 或离散位置。默认 `exact_q13` 对不可精确表示的 selected cotangent 拒绝；调用方不能据默认接口声称任意原 NDU seed 已支持。

`explicitly_project_q13` 是另一项显式近似。它先保留完整原 seed 和逐项有理误差，然后将选中 seed 投影到 Q13。返回 `head_output_bar` 必须同时用于原 fixed-head 支路，不能让 native residual 用投影 seed、base head 却继续用原 seed。所给实际调用方函数已经在合并处保持这一点。它还明确返回 `original_F64_owner_gradient_claimed=False`；没有 straight-through 承诺。

## 有限整数安全证明

定义 |X|≤2^13、|W|,|b|≤2^15、|U|≤2^33（real seed≤2^20）。每个合法 forward 部分和有

\[
|Qb+\sum_{j<k}W_jX_j|\le (4+4k)Q^2\le68Q^2<2^{33}.
\]

reverse 的任意累积 feature 部分和有

\[
\left|\sum_{r<k}W_{rj}U_r\right|\le376\,2^{48}<2^{57}.
\]

单个 weight/bias 输出绝对值≤2^46。所有计算均严格落在 signed-i64。地址由固定有界计数器乘8构造；最大的合法 output 下标6407，对应51264字节总长度。每个输入的范围和全部三个长度在第一次输出写入前核完。长度错误、权重/feature/seed超界走已有 checked trap；不能把其输入当成合法公式点。

每个 Core 使用八个基本块。验证权重循环6016次，验证 input 循环392次；主外循环376次，每次内循环16次。reverse 另有16次 output feature 清零。计数器严格单调到固定上界，没有数据依赖终止条件。此为源码的有限循环证明，不是已取得的官方 Core 或机器证明。

两 readbuf 与 mutbuf 在既有 borrowed-byte wrapper 中独立分配，wrapper 拒绝 mutable 地址范围与其它非空范围重叠，并检查 extent/null/address-wrap。数学证明依赖完整输入字节和有效独立存储；真实 OS/ABI/加载器假设仍沿官方 profile。

## 量化及 F64 materialization

`quantize_f64` 用每个原 binary64 的 `as_integer_ratio()` 做精确有理 nearest-even；避免先以 F64 乘8192改变 tie 判断。每个 signed error 保留 numerator/denominator，原 F64LE 字也保留。若 ε=1/(2Q)，采用边界保持的量化后 |w_hat|≤4，单 residual 的实数误差满足

\[
|\hat b-b+\sum_j(\hat w_j\hat x_j-w_jx_j)|
\le \epsilon+16(\epsilon\cdot1+4\epsilon)=81\epsilon.
\]

这只约束 affine residual。host 原 head 相加的实际 F64 舍入、后继模型/softmax/收益影响另计，不能推出字节正确率或全图 utility 的误差。

reverse 原整数输出全部保留。forward Q26 residual 的整数大小小于2^53，转换为 F64 可精确；reverse feature 累和可能超过2^53，所以 `decode_q26` 不宣称总是精确，逐分量保留 exact integer 与 F64 materialization 的精确有理误差。使用 F64 additional_features 后的上游 full-state 误差没有在本片给出全图保证。

若使用投影 seed，记 δu=hat u−u。在量化实仿射点，有 |δbbar_r|≤ε，|δWbar_rj|≤ε，|δxbar_j|≤4·376·ε。再叠加已保存的 F64 materialization 误差。原 fixed-head 支路则需其实际权重范数才可把 δu 传播到 feature；不能用16维 residual 的界覆盖它。

## 16维与400维的边界

原 feature x 与量化 feature hat x 是两个数值点。`feature_coordinate_mode` 是必填参数；`separate_coordinates` 模式只分别返回原head的bar_x和native residual的bar_hat_x，`features=None`。不能把二者相加叫量化程序的精确反向。调用方只有显式选择 `frozen_offset_local_surrogate` 时才合并。该模式在当前点x0固定δ=hat x0−x0，定义局部连续函数 H(x)+R_hatW,hatb(x+δ)；其在x0的feature导数确是两项之和。这是明确的新局部代理目标，不是round(x)的导数、也不是原F64目标的导数。实际δ的两套原字随返回保留。把它用于训练仍需单列新目标与后继实际评价，不能靠这里的导数承诺自然质量。

本片 additional_features 形状1×16。实际下一层 `readout.pullback` 要把它与其他模态 feature seeds 合并，再进入 boundary8/active320/age64/escape8 的400维 `State`。initial/input pullback 与 encoder projection 的链也仍在 host。原 modal_native_adapter 返回的392个零只是局部 ψ 系数支路，不能据此把400维 child carry 丢掉。

当前完整 NDU 的有限-law统计/敏感性由独立 Rust worker 执行；C0非线性 driver、四模态生成、CE与大部分反向在 Python/NumPy。新增两个整数 kernel 不能被称为全部 F64 forward/VJP、全状态原生或端到端训练原生。
