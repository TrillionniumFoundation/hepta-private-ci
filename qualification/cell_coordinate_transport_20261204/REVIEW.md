# 表示坐标运输附录：独立审查

结论：**PASS**，针对 `PROOF.zh.md` SHA-256 `c7577fd4d7b2f5cc372072dea63ca49b8f134563b42f3fc40aff90aee6ab20fd`。作者 `verify.py` SHA-256 `f4858d2bcc3cb2fa72ce9c8691b5f8f2f8fec50cf37c7de753033a8a4f62ca4e`。审查者 `/root/chain_audit`，2026-12-04。

我独立推导了主恒等式、完整目标等价、近似误差界，并用另一组含常数 bias 的二维解析例子计算验证；没有导入或重跑作者脚本，没有 solver 库、训练、native 或 GPU 调用。小型 Fraction 检查 CPU 约 0.00060 秒，见 `REVIEW.json`。

## 1. 度量变换方向正确

原损失对 W 的一阶条件为

`W(S+P)=B+W0P`。

S 是原始样本 outer products 的和，半正定；P 对称正定，所以 S+P 正定，唯一极小点存在。可逆坐标变化 z'=Tz 要求 readout 按右乘 T^-1 变换。

若 D=W−W0，则 D'=DT^-1。要使每个候选的 prior penalty 都相同，必须有

`T^-1 P' T^-T = P`，即 `P'=TPT^T`。

这里不能把表示向量的 metric 变换习惯直接套到 weight penalty 上而写反。带入数据统计与 parent 后，分子变成 `(B+W0P)T^T`，分母变成 `T(S+P)T^T`；相消后得到 `W*'=W*T^-1`。完整目标、唯一最优点和任意探针预测的等价都有代数依据，不依赖几个测试例子的通过。

若引入 sample weights，保持相同的非负权重就仍有相同推导；不能把平均损失与样本数不同的 SUM 损失混用而保留未经调整的 ridge。

## 2. bias 与各向同性 prior 的条件

把常数 bias 纳入 `z_aug=[φ(x);1]` 后，合法的 affine feature 变换具有末行 `[0,…,0,1]`。平移项位于最后一列，会给 P' 引入交叉项，因此它通常无法被当前单个 scalar ridge 参数表示。

当 P=λI 且要求同一 λ 时，P'=λI 当且仅当 TT^T=I。若不含 bias、允许改变 scalar λ，统一缩放乘正交变换也可保持 scalar metric 形式；但在生产的常数 bias 保持条件下，末行单位长度排除了非单位的统一缩放。因此附录对当前含 bias profile 的“适当正交变化”限制成立。

我采用一个与作者两标准基样本不同的真实增广-bias 反例：单样本 z=(1,1)，y=1，P=I，W0=0。原解为 `(1/3,1/3)`，预测 2/3。T=diag(2,1) 后：

| 设置 | 新权重 | 新样本 z'=(2,1) 的预测 |
|---|---|---:|
| 正确 P'=diag(4,1) | `(1/6,1/3)` | 2/3 |
| 错保留 P'=I | `(1/3,1/6)` | 5/6 |

这说明各向同性错误不仅存在于不带 bias 的理想例子，也存在于生产 augmented feature 形状。

再取 bias-preserving affine T=`[[2,1/2],[0,1]]`，P'=`[[17/4,1/2],[1/2,1]]`，正确新权重 `(1/6,1/4)`，新样本 `(5/2,1)` 的预测仍为 2/3。我直接展开 residual 平方与 quadratic prior，对三个任意候选权重计算完整目标相等，未复用作者的矩阵 inverse/fit/objective 函数。

另外以非零 parent `(1/5,-2/7)` 和 P=diag(2,3) 检查 parent 也必须运输：原解 `(191/385,-34/385)`，正确新解 `(191/770,-327/1540)`，两侧预测同为 157/385。

## 3. 合并数据项和 prior 去重

不同 Cell 的 S/B 先各自运输到同一 canonical coordinates 再求和，等于把已运输的原始样本 pooled 后重新构造统计。这个恒等式只涉及数据项；同一 canonical parent prior 应加入一次。

在上述单样本例子中，把 P=I 误加两次会把权重从 `(1/3,1/3)` 改成 `(1/4,1/4)`，预测由 2/3 改成 1/2。它不是 harmless duplicate bookkeeping。

这种 pooled equivalence 不产生样本独立性、跨用户收益、来源授权或去重证明。两个不同 row id 仍可能指向重标识的同一事件；附录明确没有用代数恒等式扩张这些事实主张。

## 4. 近似误差公式的修订已闭合

初稿的执行误差项未明确区分旧侧 mathematical score 与 native score，也未显式拆开构造 WT^-1 的误差与 Q24 quantization。我已提出此点，作者修订后的第 57–61 行现已清楚：

- `W_c=WT^-1` 指数学上精确值；
- 运输计算每系数误差为 η_a；
- Q24 最近舍入额外误差 q=2^-25，须无溢出；
- 新执行误差为 δ_new,a；若旧侧也是真实执行 score，另加 δ_old,a。

设最终冻结系数为 `W_c+ΔW`，每个第 a 行系数的 `|ΔW|≤η_a+q`，新特征 `z'=Tz+e`。精确展开就是

`(W_c+ΔW)z'−Wz = W_c e + ΔW z'`。

逐行 Hölder 不等式给出修订后的界：

`||W_c[a,:]||1 ε + (η_a+q)||z'||1 + δ_new,a`，必要时再加旧侧执行误差。

因此没有漏掉“系数误差乘实际新特征”的交叉效应；它已包含在 `ΔW z'`，无需额外再重复计费一个 ΔW·e 项。margin 大于两个动作误差上界之和时 argmax 保持，要求 legal mask 相同，且是严格大于。平局边界、abstention threshold、后续 nonlinear pipeline 或完整 Circuit 均未自动得到保证。

Q24 例子中的 η/δ=0 只因检查在精确有理数模型里计算；没有把零误差推给生产的 F64 solver、Q24 execution 或编码器。

## 5. 与现有生产代码的对接边界

独立阅读当前本地对应源码：

- `cell_head_ridge_statistics_core.rs:98–121` 显式追加 Q24 常数 1，累积 d+1 维 Gram/RHS。
- `:266–301` 给所有 d+1 个 diagonal 加同一个 `plan.ridge`，RHS 加同一 parent weights/bias 的 prior，然后调用 solver。
- `:307–323` 使用有限范围检查、Q24 rounding 和 maximum-parameter-delta gate，之后才构造新 generation。
- `cell_head_action_only_source_set.rs:27–35,60–79` 要求共同 parent/binding/feature ABI/route/action semantics/target recipe，并保留 source/row 范围；不会接纳任意外部矩阵作为合法来源。
- `:114–121,146–155` 先合并 data moments，最后由一次 fit 加 common prior。

所以附录不能通过直接把变换矩阵 S'/B' 塞入旧私有统计对象来成为生产功能。一般非正交运输需要新的 metric 表示、映射/encoder 身份合同、数值与范围证书，以及合法构造/采用路径。即使正交运输数学上保持 scalar ridge，也没有现成的生产 identity-transfer API。本附录已明确不修改或声称存在该 API。

## 6. 可以与不可以由此主张的结论

可以主张：在全域已知且验证的可逆线性/affine 坐标关系下，readout、原始充分统计、parent 和正则度量可以无训练地共同运输；有正确误差与 margin 证书时，可进一步证明指定 score/argmax 保留。

不能主张：有限配对样本拟合出的 T 已适用于未来全部输入；不同 foundation models 的 latent spaces 已对齐；任意 encoder update 无需重新学习；通信、编码、统计运输、验证和部署没有成本；当前 Cell 已拥有这种生产 API。当前附录没有作这些扩张。

本次所列固定版本无剩余数学或源码范围阻断问题。
