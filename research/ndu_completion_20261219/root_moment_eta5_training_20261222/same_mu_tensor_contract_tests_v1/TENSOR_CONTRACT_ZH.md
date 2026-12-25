# 同 μ 约束的最小 Tensor 合同与固定资格

## 1. 不变的问题和新增实现

本包承接已发表 same_mu_robust_training_design_v1（ref 29f122b9737f3fcc13534880e932488f11a42631）。主目标仍是原 1078 个训练输入的 uniform root moment，η=5、FEE=5e−6。原 512 训练子集按真实 ID 映射；不使用已观察 USPS 选择种子、预算、λ 或 proposal。

实现分三层：selected_metrics 在原已选依赖图上加 pixel 与物理指标统计；full_metrics 在每批原全树评分上增加 pixel；same_mu_contract 形成旧 λ 的 loss 和下一批 dual。原 model.py、公共 shape 修订后的 selected_leaf.py 及旧 raw/CV/mean/full-root 实验不变。没有新训练或实际硬门结论。

定义每个 context 的四列
v_x=(M_x,−Q_x,P_x,C_x/18000)，固定基线 v_x^0。
质量列取负号；cost 列只作正单位缩放，不是 exp 加权的物理成本。叶 reward 仍 Q_leaf−FEE*c_leaf，固定 c_leaf 的梯度通过 p 保留。

## 2. 权重与旧 dual

N=1078，m=512，ε=1/512。令 λ∈R_+^{m×4}，Σλ≤1。对第 j 列：
b_i^j=(1−ε)(Σ_h λ_h^j)/m+ελ_i^j。
这是 Σ_h λ_h^j[(1−ε)mean_C(d^j)+εd_h^j] 的精确系数展开，d=v−v^0。

抽样前固定 λ 和 context proposal ρ。原 uniform batch 对应 ρ_x=1/N；可选整数 proposal 为 count/2^20 且 count≥ceil(2^20/(8N))。正确的单样本 loss 是
[M_X/N+1_C(X) b_X·(vhat_X−v_X^0)]/ρ_X。
其条件期望等于原 uniform-root 加完整相对约束惩罚。没有把 C512 的均值当成 P1078 的主目标，也没有自归一化 importance 权重。

本批无偏点增量估计为
dhat_i=Σ_{b:X_b=i}(vhat_b−v_i^0)/(Bρ_i)，
ahat_i=(1−ε)mean_C(dhat)+εdhat_i。
重复 ID 必须 scatter-add；没抽到的点不能把其真实增量宣称为零，它这里只是稀疏无偏估计的一次实现。

对于固定全支持叶 proposal，每路线独立抽样、各路线先取自身样本均值再求和。p 与 reward 保留梯度，proposal 与基线/λ 停梯度。有限和下加权抵消证明值和梯度条件无偏；F64 实际图的舍入误差没有因此消失。共享 prefix 和多指标相关性不能当作独立方差相加。

## 3. 可执行顺序及其认证边界

Contract 复制 baseline 和 ID 映射；begin 复制旧 λ 与 proposal 并形成 Prepared；随后 caller 抽样，bind 真实 batch IDs，form 生成 loss/保存 detach dual 统计，next_dual 最后形成下一批 λ。一个未关闭 ticket 不能被第二个 begin 覆盖；错误 ticket 不可继续；返回的诊断表不与内部 dual 统计共享可写存储。

API 能检查其调用顺序，不能认证调用前外部已经发生过什么。未来训练 caller 必须逐字采用“begin → 取得本批 indices/leaf words → selected forward → form → backward/Adam → next_dual”的源接线；不能先观察本批噪声再传入伪称历史的 λ/proposal。当前资格没有该训练 caller，也不把纯 Tensor 对象称为统计历史的安全边界。

更新保持此前预定 step=1/512、cap=1。理想算法对 λ+ahat/512 作非负 ℓ1 球的 Euclidean 投影。实现排序/cumsum 求阈值；若保存 F64 的和略大于1，仅作记录在案的向内乘法修正，并再次严格检查保存 sum≤1。该机器修正不被称为实数精确投影或收敛证明。

当前 primal loss 始终用旧快照。next_dual 即使在旧 loss.backward 前返回，也不会改写该 loss 的系数；未来训练仍按上面的固定顺序调用。有限 λcap 不是硬约束证明，负的 Lagrangian loss 合法，不能对它取 log。

## 4. Pixel 不是 quality 的代用品

原 quality=1_correct×(1−pixel)。错误 token 的 quality 为0，不能据此还原 pixel 或其梯度。selected_metrics 从同一个已生成 image 和同一个 target 重算原标准化平方差；没有额外 generator、encoder 或 actor forward。原 reward 计算保留，新增重复 pixel 算术全部登记。

完整评分的 STOP/T 共享原 image0，I/IT 共享原 image_i，TI 使用原 image_ti；展开仍为10/100/100/10/100叶，所有物理概率、固定 cost 和 target 对齐。full_metrics 每批只构造一次原 tree/action law。初始和终点评分必须实际付费，不能因为历史实验曾评分就把新 arm 的 baseline forward 记为0。

full_metrics 初始结果应在 no_grad 下取得并复制冻结，以 cohort 的明确 ID 提取512×4表；资格中的 full_metrics 允许 AD，仅用于和独立全图梯度比较。表是保存 F64 baseline，非理想函数或认证 q+ baseline；相对该表的无偏性不自动消除基线误差。

## 5. 明确的有限工作

selected 原线性账本仍为每批 B[5792+Σ_r n_r c_r]，c_r=(288,3776,8704,5504,8704)，五路各一为32768B；moment 显式 exp 数为 D=BΣ_r n_r。
新增统计严格登记263D+969B个 add/sub/mul/div/reduction 标量槽，80事件。B≤64、每路线 n≤100，最大8478016。该数不冒充比较、复制、softmax/tanh内部指令或 backward MAC。

full_metrics 的一批原线性费用为646432B、显式 moment exp=320B；统计登记34808B+320，44事件。其中仅独立 pixel 项的新增算术为31932B；完整统计账包含同批已有 M/Q/cost 的算术，不再声称全部是相对旧评分的增量。全树失败前先预约该批最坏线性数，返回标志区分完成与中途失败。

每个 Tensor step 的 scalar 帽131072、validated值65536、index项16384、clone字节262144、sort项2048。生产形状下，按各函数登记式，即使有向内修正，一步实际登记不超过37631（一般 context proposal）或36553（原 uniform）。完整 begin→next_dual 至多106928复制字节。原实际样本分布和 CPU 原语费用仍须运行时记录。

预定600×64五路一叶若后来独立获准，线性训练1258291200、初末全1078评分1393707392，合计2651998592。新增 selected 统计87705600；初末完整 metric统计75056928，其中新增 pixel68845392。dual、复制、验证、AD、Adam、I/O、实际 wall/CPU 另列，不从这些 forward 数推断速度或科学收益。

## 6. 资格与非保证

本包固定16方法、21指定拒绝、60 Work，预计5479808 model forward MAC、1930显式 model moment exp，另2个合成 Torch exp和2个 math.exp oracle，12次reverse、0optimizer/训练。已写正常/拒绝预期，尚未运行；旧13 JS、12/8/10资格只覆盖其原源，不能替代本包。

测试直接检查：N3/C2且ID重排的29687/6144梯度；非均匀ρ精确加权；重复ID；旧/新λ错序；same-batch noisy max真导数1/512而平均选中导数0；两个最坏值之差−1/4096与同μ差的support+1/4096；λcap仍违约、合法负loss；baseline停梯度及副本；物理cost穿过概率；完整320叶四指标与全部18参数梯度；错误token的pixel梯度−1/32而quality梯度0；预算前拒与partial账。

这些测试不验证真实训练512 ID表、baseline数值、600步收敛、总体分布、F64/q+误差桥、δ/B或新参数的九门。最终必须付费完整评分和原物理 evaluator：同μ moment/ratio、quality/pixel/MAC支持及原 strict root/Armijo条件分别保留。不以 minibatch 或 dual 状态给未来点发证。
