# 全256维 PRICE 保护下必要预算界：首阶段证明与范围

本阶段只做一次32×32精确PRICE消元、40×40 Schur矩阵、两个参考投影中心，以及两参考×三个任务×40行的必要预算下界。没有QP、LP、活动面、分类候选、参数字、模型、decoder、BP或新标签。

## 1. 原数据与方向

原phase-A的STRUCTURE、ANCHORS、RESULT、source和protocol，以及root独立原坐标audit的source/protocol/result与原NOOP结果，作为九份逐字输入固定。root审计已经从原F32缓存重建全部primitive行与Gram，并用固定模数的非零行列式独立证明72行满秩。本阶段不把旧source重新import，也不重建模型。

完整行是 `h_i=s_i k_i`，其中s_i>0、k_i∈Z^256来自原冻结结构。前32行是PRICE输入，后40行是已曝光ACT输入。差方向是 `v=delta_W_ACT0-delta_W_ESC1`，间隔 `g_i=c_i+h_i^T v`；c_i是保存的已舍入base logits之差，不是重新计算的实数W*h+b。

固定非零反对称B允许任意实数v对应一个实数A256。结论只在这个理想全256方向族中成立；没有保证A可表示成有限F32，也没有执行原norm gate、真实softmax或PRICE字节保持。

两个参考分别沿用原c_r、E_r、N_r，预算平方目标是

`F_r(v)=E_r+||v-c_r||^2/2`。

原L严格沿用binary64 0.005的精确分数 `5764607523034235/1152921504606846976`，并核旧radius²=L²N_r；不替换为1/200，更不把child增量预算混成从原基座的累计预算。

## 2. 一次整数消元足以得到投影

令P_0为PRICE primitive行矩阵，A_0为40个ACT primitive行。PRICE保护 `Pv=P v_old` 与 `P_0 v=P_0 v_old` 等价。定义

`G=P_0 P_0^T`，`C=P_0 A_0^T`，`D=det(G)>0`。

本阶段使用原已独立核过的Gram子块。一次整数Bareiss消元把40个整数C列与两个参考的 `P_0(v_old-c_r)`（各自乘共同分母）作为42个RHS合并处理。32个正主元来自G的正定性；任何非正主元或非整除都保留失败，不换算法。

若第j列整数RHS为n_j、尺度为q_j，整数回代得到

`Z_j = D G^{-1} n_j`，实际解为 `Z_j/(D q_j)`。

Z_j是整数，因为adj(G)n_j是整数。回代每次要求精确整除，随后独立检查全部42×32个 `G Z_j=D n_j` 残差。本阶段不求全G逆，不再分解M。

40个ACT列尺度q_j=1。primitive Schur分子为

`Snum_ij = D*(A_0 A_0^T)_ij - C_i^T Z_j`。

真实特征的投影Gram为

`M_ij=s_(32+i)*s_(32+j)*Snum_ij/D = H Pi H^T`，

其中 `Pi=I-P_0^T G^{-1}P_0`。独立重算每个M行并检查40个正对角和780个对称项；正定性继承 `[P_0;A_0]` 的72行满秩，而不是仅由正对角推断。

## 3. 两个PRICE可行中心与成本

对参考r，其最后两个RHS之一满足 `n_r/q_r=P_0(v_old-c_r)`。令

`d_r=P_0^T Z_r/(D q_r)`，`cbar_r=c_r+d_r`。

源直接在原256个primitive坐标核 `P_0 d_r=P_0(v_old-c_r)`，并分别用256个d_r坐标与 `n_r^T Z_r/(D q_r^2)` 核其平方范数相等。

任何PRICE可行v可写为 `v=cbar_r+u`、`P_0u=0`。d_r在PRICE行空间，与u正交，故

`F_r(v)=C_r+||u||^2/2`，`C_r=E_r+||d_r||^2/2`。

C_r是PRICE保护本身的最低理想预算平方。两个cbar只是分析用的参考投影，不是通过分类资格的新策略或参数候选。

## 4. 逐行精确闭下界

对于ACT行i，记 `gbar_i=c_i+h_i^T cbar_r`，`m_i=h_i^T Pi h_i=M_ii>0`。

在PRICE零空间中，Cauchy–Schwarz给出

`|g_i-gbar_i|^2 <= m_i ||u||^2`。

把gbar_i夹到该行的闭外侧区间I_i，得到g*_i。单行闭目标的精确最小成本是

`B_ri=C_r+dist(gbar_i,I_i)^2/(2m_i)`。

这个公式既是下界又可由沿Pi h_i的方向在实数中取到；本阶段只计算下界与证明，不构造该方向。对全部40行共同目标，`max(C_r,max_i B_ri)`是有效必要下界，但通常不等于共同分类的最小预算。每一行单独没有被排除，也不证明40行能共同满足。

闭外侧区间固定为：

|任务|ACT0|ESC1|
|---|---|---|
|raw|[0,+∞)|(-∞,0]|
|ideal-v2|[theta_low,10T]|[-10T,theta_high]|
|raw与ideal-v2|[theta_low,10T]|[-10T,0]|

无穷端点使用None，只比较存在的端点，不形成含∞的数值数组或“∞乘零”。raw不附加OOD条件。

theta_low/high来自既有理想5/6及原binary64阈值字面的包围。真实softmax/libm全域误差没有因此获得证明。coverage仍只是理想间隔的±10T弱约束。

## 5. 严格边界与旧预算排除

raw ESC1要求g<0，不能把闭区间上端0当成正确分类。ideal-v2 ESC1要求g<theta，且theta<=theta_high，因此也必有g<theta_high；同时任务的ESC1仍必有g<0。

若单行闭最小的g*_i恰好是这个被禁止的上端，则原严格目标对任何可行v都有 `F_r(v)>B_ri`。这也包括gbar_i恰好处于禁止端点、距离为0的情形：此时唯一最低PRICE成本点是cbar_r，本身违反严格门。

于是旧理想预算R_r²下，本次只在下列任一充分排除条件成立时返回该行被排除：

1. `B_ri>R_r²`；
2. `B_ri=R_r²` 且其闭最小位于上述禁止上端。

这些条件不穷尽其他共同约束的不可行性。结果保留closed排除与strict等号排除的不同字段。报告原错误索引来自原NOOP已保存的实际raw action与research recommendation；对这些索引给出的新排除仍只是本理想模型中的必要条件，不是实际机器族排除。

相对预算下界除以原正N_r，再用整数isqrt构造80位分数的向外平方根包围；所有排除判断直接比较精确平方量，不使用展示小数或libm。

## 6. 工作量、失败与输入身份

固定工作量上限：一次32×32消元、42 RHS；31轮Bareiss共31248次整数更新；42×32次整数回代除法和1344行残差；40个M行、780个对称检查；2个中心及64个原坐标PRICE残差；240个逐行界、6个任务摘要和248个向外平方根包围。

消元每轮记录已完成主元；每个已解RHS、M行和分类行及时保存。若消元中断，尽量在原有预算内保存当前矩阵；不存在新key自动重跑、加预算、换后端、换阈值或跳过失败的逻辑。

九份原输入与本次source/proof/protocol都在开始核pin，结束或受控失败时再次逐文件核验。只有全部代数完成、全部after身份通过且无失败，才能写completed=true。硬kill或输出失败可能无法形成完整RESULT，不能当完成。

工作检查固定75 CPU秒/100墙钟秒；实际RLIMIT_CPU软90/硬110秒、ALARM140秒、512MiB地址空间，外部H任务150秒、CPU100%、MemoryMax512MiB、nice19。预留时间仅用于原输出和输入身份收尾，不能继续科学计算。保存信号编号、阶段及setrlimit后的getrlimit回读；回读仍不是独立的kernel/cgroup执行证明。运行结果写入前的计时和stdout最终总计时分开。
