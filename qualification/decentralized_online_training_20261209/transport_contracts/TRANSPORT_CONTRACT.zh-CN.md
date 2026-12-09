# Cell 坐标迁移与编辑组合：可证明的合同及边界

日期：2026-12-09。本文件是源码审阅和精确代数推导，不是新模型 benchmark；配套六项 Fraction 见证均为零模型、零训练调用。

## 1. 统一维度约定，再谈跨模型迁移

令源 Cell 的输入、输出按行存为 X_A、Y_A；目标为 X_B、Y_B。权重 W 和更新 Δ 均按 output × input 存储。行特征对齐矩阵满足 X_B≈X_A T_in、Y_B≈Y_A T_out，因此 T_in 的 shape 是 d_in,A × d_in,B，T_out 是 d_out,A × d_out,B。

在这一约定下，合法的更新迁移是：

\[
\Delta_B=T_{out}^{\mathsf T}\Delta_A T_{in}.
\]

当两个映射均具有正交行，即 T_in T_inᵀ=I、T_out T_outᵀ=I 时，直接展开 trace 可得 ‖Δ_B‖_F²=‖Δ_A‖_F²，且 T_out Δ_B T_inᵀ=Δ_A。因而在精确对齐的校准特征上，X_B Δ_Bᵀ Y_Bᵀ=X_A Δ_Aᵀ Y_Aᵀ。

这里的正交行条件是充分条件，不是双边保范数的无条件必要条件：例如 T_in=2I、T_out=I/2 的相反尺度会抵消。若只要求双边映射对所有更新保范数，一般可允许 T_out T_outᵀ=cI、T_in T_inᵀ=c⁻¹I；不能把分别保范数与整体保范数混淆。

宽到窄时不可能保留全部源坐标的正交行。源更新若完全落在被投影丢掉的方向，目标更新就可以为零。配套见证给出了 3→2 的完整丢失例子。由此应分别记录共同子空间上的误差与丢弃更新的范数，不能只报告矩阵乘法成功或单一 norm 数值。

这些维度也对应当前官方 Theseus 实现 `_transport_weight` 的 `t_out.T @ delta_weight @ t_in`（特殊 proj 存储方向另处理）。所读 arXiv HTML v3 的 Eq.10 与 Algorithm 1 在其前文声明的矩阵维度下写了相反的转置；这里按完整维度推导及固定实现核对，不据该显示公式直接生成 Hepta 代码。这是有范围的文档/公式一致性发现，不是对论文实际 benchmark 的否定。

源码固定为 [1160d9f](https://github.com/apanariello4/merge-and-rebase/blob/1160d9f89edd58e19455f53bd621aa152d0486f7/src/merge_and_rebase/rebase/methods/_shared.py)，Git blob `14555d64387951637e7ed91cce6a1417371c66e5`；[论文 HTML v3](https://arxiv.org/html/2602.12952v3#S3)。

## 2. 对齐误差如何传到功能签名

记 E_in=X_B−X_A T_in，E_out=Y_B−Y_A T_out，并保留前述正交行与正确迁移条件。代入并展开，目标与源的双线性签名差为：

\[
(X_A T_{in})\Delta_B^{\mathsf T}E_{out}^{\mathsf T}
+E_{in}\Delta_B^{\mathsf T}(Y_A T_{out})^{\mathsf T}
+E_{in}\Delta_B^{\mathsf T}E_{out}^{\mathsf T}.
\]

因此其 Frobenius 范数不超过：

\[
\|\Delta_B\|_2\left(
\|X_A T_{in}\|_2\|E_{out}\|_F
+\|E_{in}\|_F\|Y_A T_{out}\|_2
+\|E_{in}\|_F\|E_{out}\|_2
\right).
\]

这是本次自行展开的矩阵范数界。它约束的是给定特征与固定更新的模块签名，没有把 Transformer 后续非线性、不同 token 对齐或未观察输入消掉。当校准矩阵不满列秩、存在未覆盖的非零方向时，其零空间仍可容纳任意大的面板外差异；脚本给出了校准响应相同而另一个方向响应相差 100 的精确例子。满列秩的固定线性问题不能套用这个反例。后续模块的 Lipschitz 界、模型稳定性和真实任务留出需要另外提供。

## 3. TFTV 的算术属性与执行身份

固定模块和输入均值后，TFTV 可写作 Δ(s)=s qᵀ，其中 s 是使用者给定的已规范化方向，q 由权重 SVD 与均值决定。因此在固定 q、组合时不重新归一化的条件下，Δ(βs₁+γs₂)=βΔ(s₁)+γΔ(s₂)。不同任务各自估计输入均值时 q 可能改变；论文 v3 已明确说明其组合只有近似线性。整网收益也不能由这个参数空间等式直接相加。

另一个部署细节是 SVD 在重复奇异值子空间的基不唯一。取 W=I₂、均值 μ=(1,0)、s=(1,0)，采用 sign(0)=+1。合法基 V=I 得到 q=(1,1)；另一个合法正交基列为 (3/5,4/5)、(−4/5,3/5)，则 q=(7/5,1/5)。两种编辑都满足相同 Frobenius 范数与非负均值方向，却不是同一个权重更新。这里没有声称实际 LLM 恰好发生了此例；它说明重放合同必须固定 SVD 实现/分解结果或直接固定部署 delta 字节，不能只以 W、μ、s 的高层名字承诺跨设备相同编辑。

已核官方脚本确实将 sign(0) 显式置为 +1，因此本发现不是遗漏该约定造成的反例。[TFTV v3](https://arxiv.org/html/2609.09054v3)；[固定代码 2584a316](https://github.com/gabjp/training-free-task-vectors/blob/2584a316a111a4fe2cbf8b38b27d4f661f655af9/training-free-task-vectors.py)，blob `e46386cb8fff774db6cc52de747d8e4c2e3351ad`。

## 4. Hepta 的实际接口要求

能力迁移包应绑定源/目标模型身份、层及 input/output 方向、特征坐标、token 对应、校准数据许可与范围、对齐残差、更新范数和最终参数字节。若接口允许从宽到窄迁移，必须把丢弃子空间作为显式结果。数值门和语义门都通过后，才把该包作为联合 Circuit 的候选。

HIA 可以表达这些 shape、资源生命周期和声明条件，并在受支持的算术 profile 中验证执行性质。它不会从一个矩阵类型凭空证明隐空间意义相同；来自外部模型的均值、校准范围和标签仍然是需要证据的输入。

BiCo 的双侧对齐另有输出梯度采集，不能标记为全程无 backward。对仅可调用 API 的教师，以上访问内部权重/激活的方法没有直接入口，应先用可见行为和任务结果训练自有学生表示，再评价所形成的迁移包。[BiCo 原文及其限制](https://arxiv.org/html/2605.28444v1#A8)。
