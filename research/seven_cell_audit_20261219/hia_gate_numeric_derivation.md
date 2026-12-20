# HIA MEM Q12：数值误差与配对改善门

## 1. 范围和固定实现

这是独立的可执行研究，不改已有 confirmation、FRESH_GATE 或产品代码，不把事务原子性当作策略质量。没有读取 confirmation 数据选择这里的参数。枚举由位宽、合法输入域、舍入余数和证明反例决定。

实现固定在 `e86862f626c57ae1cd24dfe3188af4d6605a54fe`，其产品 base 为 `e20ab931d1ebe5c4facf218a1e08df998b90c58c`；原 native compiler 为 `ef784f65c50bcc3c72ffffbb715caadcf0f96b44`。依据是该提交的：

- [Rust model / owner 输出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e86862f626c57ae1cd24dfe3188af4d6605a54fe/codex-rs/hepta-neuron/src/memory_model.rs)：常数、artifact parser、`predict_q12`、`NeuronModelPort::execute`。
- [Rust native 边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e86862f626c57ae1cd24dfe3188af4d6605a54fe/codex-rs/hepta-neuron/src/memory_model_native.rs)：三阶段顺序、范围、隐藏状态保存及 bitset 检查。
- [dot](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e86862f626c57ae1cd24dfe3188af4d6605a54fe/hia/memory_cell_q12_dot.hepta)、[clip](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e86862f626c57ae1cd24dfe3188af4d6605a54fe/hia/memory_cell_q12_clip.hepta)、[logits](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e86862f626c57ae1cd24dfe3188af4d6605a54fe/hia/memory_cell_q12_logits.hepta) 及同目录 `memory_cell_q12_staged.buffer_contract.json`。

检查程序锁定的三个 `.hepta` SHA 与 `native-next-use/native-evidence-v3r2/native-lintfix-v1/build.json` 完全相同，同时锁定该次实际构建的三个 namespaced `.so`。本次直接调用既有二进制做算术检查，未重编译，也不是新增完整 Rust 门、正式服务请求或生产 gate 接入。

## 2. 精确规则与可表示域

令 `Q=4096`，`n∈[1,512]`，`h∈[1,1024]`，真实 bit 数 `b∈[1,32]`。矩阵和 bias 都是 `int16`，即整数 `[-32768,32767]`，按 C 行优先、末行 bias、little endian 解码。第一层整数参数记为 `W_ij,B_j`，第二层为 `V_jk,C_k`。

owner 接收 Q24 整数 `q_i∈[-Q²,Q²]`，并计算：

\[
F_i=\lfloor(q_i+Q/2)/Q\rfloor,\qquad A_j=QB_j+\sum_iF_iW_{ij},
\]
\[
H_j=\operatorname{clip}_{[-Q,Q]}\!\left(\left\lfloor\frac{A_j+Q/2}{Q}\right\rfloor\right),\qquad L_k=QC_k+\sum_jH_jV_{jk}.
\]

`L_k` 是 signed i64 Q24，实数 logit 为 `L_k/Q²`。负数半 tie 也朝正无穷：`A=-2048` 给 `H=0`；这是 floor(x+1/2)，不是 ties-to-even 或向零截断。bit 使用 `L_k>=0`，零属于 1。owner 的实际 drive 是 `clip(L_k/Q²,-8,8)`，补宽到 `max(b,5)`，prediction 全零；补零槽位不是额外类别。

HIA 内部用 `O=2^40` 的正偏置和 checked u64 加减，显式解码 int16 符号；clip 阶段以无符号右移实现上述 floor。因为 `O/Q` 是整数，偏置平移不改变舍入。隐藏负值以低 16 bit 编码存于 u64；logits 最后去掉偏置，负数写为二补码 i64。

设 `P=Q·32768=2^27`。每个前缀和都满足：

| 位置 | 绝对值上界 |
|---|---:|
| 第一层不含 bias 的 dot | `512P = 68,719,476,736` |
| 第一层含 bias | `513P = 68,853,694,464` |
| 第二层含 bias | `1025P = 137,573,171,200` |

三角不等式同样约束每个部分和。`f5` 对两种符号分支都先做加减，二者也不越过相应前缀的绝对和界。因此 `O-1025P>0`、`O+1025P+2048<2^64`；Rust 的 signed 值和舍入加法远小于 `2^63`。没有算术饱和或 wrap；hidden/drive 的 clip 是模型语义。最大 dot 源 buffer 恰为 `2·512·1024=1,048,576` bytes；完整 artifact 另有 header、bias、第二层，不能误限为整个模型 1 MiB。

这些界以 parser 的 shape、int16 和 feature 范围验证为前提。非法输入不靠 clip 修复：三阶段契约规定 `0xffffffff` 且拒绝前不改 mutable buffers。当前 native 检查覆盖边界拒绝及部分极值，不是对全部机器码的形式化证明。

## 3. 明确定义参考模型

先比较**同一个已量化 artifact**。解码权重 `w=W/Q, β=B/Q, v=V/Q, c=C/Q`，连续参考为

\[
a_j=\operatorname{clip}_{[-1,1]}(\beta_j+\sum_iw_{ij}x_i),\qquad z_k=c_k+\sum_jv_{jk}a_j.
\]

两个输入参考不能混用：

1. **已 Q12 输入参考**：`x_i=F_i/Q`。唯一近似是 hidden 舍入。clip 是 1-Lipschitz，且端点在量化格点上，所以 `|H_j/Q-a_j|≤1/(2Q)`，饱和区域仍成立。
2. **owner Q24 输入参考**：`x_i=q_i/Q²`。还包含 `|F_i/Q-x_i|≤1/(2Q)`，但不包含更早的原始特征到 Q24 编码误差。

对第二种参考，定义冻结权重的确定性界

\[
d_j=\min\!\left(2,\frac{1+\sum_i|w_{ij}|}{2Q}\right),\qquad E_k=\sum_j|v_{jk}|d_j.
\]

由输入差的加权三角不等式、hidden clip 的非扩张性、半 ULP 舍入和两端均在 `[-1,1]`，可得 `|H_j/Q-a_j|≤d_j`；再对第二层线性组合求和，得到 **`|L_k/Q²-z_k|≤E_k`**。对第一种参考，将 `d_j` 换为 `1/(2Q)`。

整个合法 artifact 域的保守统一上界是：第一种 `E_k≤1`；第二种 `E_k≤4097`。这些不是已经证明可达的最大误差；数字较大来自范数放大，不是溢出。若比较同一 owner clip 后的参考，则

\[
|\operatorname{clip}_8(L_k/Q^2)-\operatorname{clip}_8(z_k)|\le e_k:=\min(16,E_k).
\]

不能用固定 `1e-12` 代替模型相关的数值预算。全域保守界可使 gate 无检出能力；应在读取 fresh panel 前，从实际 source/candidate artifact 分别计算更紧的权重范数界，或直接用目标部署算子评价两个端点。

如果拿**未 clip 的参考**与 owner drive 比较，须另加 `(abs(z_k)-8)_+`。例如合法参数 `n=h=b=1,F=0,W=0,B=-Q,V=-32768,C=32767` 产生精确 raw logit `16-1/Q`，drive 为 8；差 `8-1/Q` 不属于 hidden 舍入误差。也不能把 affine 模型当作同一 hard-tanh 参考：`F=Q,W=2Q,B=C=0,V=Q` 的 affine logit 为 2，实际 hard-tanh 为 1，无需任何舍入误差。这只否定直接导出同参数的等价性，不否定另行参数化或新算子 profile。

任意原始浮点训练模型不能凭 `int16` 自动获得半 ULP 导出界。实数 8 到合法最大权重 `32767/Q` 的最小差已是 `1/Q`。若另行认证输入误差 `η_xi`、第一层参数误差 `η_wij,η_βj`、第二层误差 `η_vjk,η_ck`，且参考输入幅度至多 1，则可用

\[
d_j'=\min\left(2,\sum_i|w^{q}_{ij}|\eta_{xi}+\sum_i\eta_{wij}+\eta_{\beta j}+\frac1{2Q}\right),\quad E_k'=\sum_j|v^{q}_{jk}|d_j'+\sum_j\eta_{vjk}+\eta_{ck}.
\]

第二项分别用 `|x_i|≤1`、`|a_j|≤1`；展开式选择量化权重乘输入/hidden 差，因此不遗漏交叉项。没有导出和输入证书时，结论只限于上述同 artifact 参考。

## 4. 从 logit 到 NLL：区分目标

**标量 binary NLL**：`ℓ(z,y)=log(1+exp(z))-yz`，`y∈{0,1}`。导数 `σ(z)-y∈[-1,1]`，故 `|ℓ(z+δ,y)-ℓ(z,y)|≤|δ|`。若预先声明截断损失 `min(B,ℓ)`，还可取 `min(B,|δ|)`。若目标是 b 个独立 bit 的平均 NLL，界为 `ε=(1/b)Σ_k min(B,e_k)`；这是按 bit 分数平均，不是 softmax。相同 clip 目标下，未经 NLL 截断的 binary loss 本身也小于 9，因为 `|z|≤8` 且 `log(1+e^8)<9`。

**一般 b 维 softmax NLL**另有界：`ℓ(z,y)=log Σ_k exp(z_k)-z_y`。从每个坐标的上下包络可得 `|LSE(z+δ)-LSE(z)|≤max_k|δ_k|`，所以

\[
|\ell(z+\delta,y)-\ell(z,y)|\le |\delta_y|+\max_k|\delta_k|\le2\|\delta\|_\infty.
\]

只有坐标界 `e_k` 时，取 `ε≤e_y+max_k e_k`；标签未知时可预先取 `2 max_k e_k`，截断后再与 B 取小。不能套标量常数 1。两类反例：从 `(7,-7)` 到 `(7+1/Q,-7-1/Q)`，标签为第二类，每坐标改动 `1/Q`，NLL 增加严格介于 `1/Q` 和 `2/Q`。此处仅证明一般 softmax 情况，未给 MEM 添加 softmax 解释。

bit 0/1 错误不是 Lipschitz 损失。只在 `|z_k|>E_k` 时可由此保证符号不变；`F=1,W=-2048,B=0,V=Q,C=0` 的参考 logit 为 `-1/(2Q)`，实际值为零，bit 从 0 变成 1。

## 5. 配对 FRESH_GATE 的两端裕量

沿用 [FRESH_GATE_DERIVATION.md](FRESH_GATE_DERIVATION.md) 的封存、条件独立 episode、有限 M 项同时比较和错误预算。设评分实现为 A，欲保证的目标实现为 T；对每个冻结模型 j，已经证明**全声明输入域**上 `|ℓ_A(j,Z)-ℓ_T(j,Z)|≤ε_j`。评分损失 A 必须有界于 `[0,B]`，不能用只在面板上测得的平均误差替代总体统一界。两边的 objective、标签、归一化和 clip 口径也要固定一致，任何改变须另计误差。于是逐样本有

\[
\ell_T(j,Z)-\ell_T(0,Z)\le\ell_A(j,Z)-\ell_A(0,Z)+\varepsilon_j+\varepsilon_0.
\]

设 `Δhat_A^upper` 是实际面板均值差的**认证上界**，`r^upper≥B sqrt(2 log(M/α)/n)`，固定成本差为 `λ(c_j-c_0)`。采用规则为

\[
\boxed{\widehat\Delta_A^{upper}+r^{upper}+\varepsilon_j+\varepsilon_0+\lambda(c_j-c_0)\le-m.}
\]

在原 Hoeffding 联合事件内，对全部冻结候选同时有 `R_T(j)+λc_j≤R_T(0)+λc_0-m`。证明只需将确定性的两端不等式取期望，再接原来的统计上界；不增加错误概率，也不允许重用旧面板。参考→定点和定点→参考两个方向都成立，因为端点误差是绝对值界；用于 Hoeffding 的那个评分实现必须满足对应有界合同。旧任务 guard 同理，需加 candidate 与该 guard 自己的原参考端点误差。

若 NLL/均值/置信半径用未经认证的浮点函数算出，不能把它们当精确值：须另行认证两个 NLL 端点及 reduction 的误差，并加到 `Δhat_A^upper`，半径向上取界。本检查的反例用 Fraction 级数区间直接包住 NLL，比较在有理数上完成；Decimal 仅向外显示结果。它没有实现通用生产 NLL、置信半径或成本测量器，也不给以前 raw NLL 的描述性实验追加风险保证。

同一合法单隐藏 bit 反例说明一端不足：输入 `F=1`；source 为 `W=-2048,V=-Q`，candidate 为 `W=2048,V=Q`；都用 `B=0,C=-32768,y=1`。两者连续参考 logit 都是 `-8+1/(2Q)`，没有参考收益；实际分别为 `-8` 和 `-8+1/Q`。各端误差为 `1/(2Q)`，实际 NLL 改善幅度大于单端界。只加 candidate 裕量会误报**连续参考目标的改善**，加两端则 HOLD。若合同目标就是 native NLL，这个改善本身是真实部署收益，不能笼统认定舍入带来的收益无效。检查中的零统计半径仅隔离确定性反例，不是一项有限样本风险实验。

若 gate 直接评价与目标完全相同的整数部署算子，无需再为“参考→量化”收取裕量；仍须认证 NLL/统计计算并固定整个执行 profile。这里仅覆盖 MEM 局部数值目标，不能自动当作下游 PRED/GRU 状态、联合轨迹或全局 NDU 的误差界。

## 6. 精确验证与复现

[hia_gate_numeric_check.py](hia_gate_numeric_check.py) 只使用 Python 标准库及上述既有 Linux x86-64 GNU `.so`。源码先格式化，再把源码、本文、六份固定上游源码、三个 binary 和 FRESH 推导的 SHA 写入独立 evidence 的 `freeze-v1.json`，最后执行。每次结果使用新文件；运行前后检查全部冻结字节，失败写入结果并保留原始 stdout/stderr。实际次数、时间、失败和源 SHA 见 [hia_gate_numeric_result_v1.json](hia_gate_numeric_result_v1.json)。

范围包括全部 4096 舍入余数在正负、饱和边界附近的整数核对，全部 65536 个 int16 权重在输入负极值/零/正极值的实际 dot 与 logits 调用，最大 n/h 的极值、Q24 误差传播网格、非法范围拒绝、双端反例、softmax 反例，以及有界分数格点上的两端 gate 不等式。Q24 部分是 16,385 个代表余数/边界输入，不是遍历全部 33,554,433 个有效输入。周期性舍入和三角不等式负责全域证明，有限枚举不冒充所有模型参数空间穷举。

NLL 区间用 `x=|z|≤16`：令 `S=Σ_(k=0)^48 x^k/k!`，则 `exp(x)∈[S,S+(x^49/49!)/(1-x/50)]`，因为后续项比不大于 `x/50<1`。倒数给出 `exp(-x)` 区间。对 `t∈[0,1]`，令 `w=t/(2+t)`，用 `log(1+t)=2Σ_(k≥0)w^(2k+1)/(2k+1)`；前 24 项之后的尾上界为 `2w^49/[49(1-w²)]`。正项、单调性与有理数四则运算给出严格包络，没有把浮点近似或高精度位数当作证明。

从工作区根目录执行以下命令；异地重建时先从固定提交取得六个源码并核 pin、从原归档取得三个 binary，再为新路径创建同结构的冻结 manifest。原冻结结果不能覆盖。

```sh
python3 hepta-private-ci/research/seven_cell_audit_20261219/hia_gate_numeric_check.py \
  --sources hia_gate_numeric_evidence_v1/inputs \
  --libraries native-next-use/native-evidence-v3r2/native-lintfix-v1 \
  --freeze hia_gate_numeric_evidence_v1/freeze-v1.json \
  --result hia_gate_numeric_evidence_v1/replay-unique-name.json
```

**尚未闭合的接入条件**：生产 VERIFY 还未消费新裕量或认证 NLL；完整可复现 profile、输入/权重导出证书、下游误差组合、fresh panel 提供者、原有 Cell/Circuit 授权和实际成本合同仍须各自满足。本研究不修改它们，也不将局部证明升级为全七类 HIA、普通 Agentd 接入或 RSI 证明。
