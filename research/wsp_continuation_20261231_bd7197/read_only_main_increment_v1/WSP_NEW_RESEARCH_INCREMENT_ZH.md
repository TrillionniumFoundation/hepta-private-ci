# WSP 新研究增量：解析矩权重库、表达力下界与导入夹具

这是一份追加报告，不改写旧失败或旧报告。本文数学与夹具原文固定在研究提交 **6b10376f5497738146388dbca5a7d4df130cf185**；同步主干观察另固定 **4a5867e73cb34d5ce532768e6c295c4739046b57**。两者是不同分支用途，不能把研究分支写成main。

本轮新增的数学结论支持“在已知模型与有界函数类中直接编译权重”，同时指出两类无法靠反复训练或末端改权重补齐的问题：输入信息缺失，以及固定函数类表达能力不足。没有据此声称真实checkpoint已修复；实际质量门仍按原证据。

## 1. (d,f)策略矩库：取消辅助参数网格，保留完整策略成本

对固定真实有限模型、有限时域/动作/观测和完整合法策略树π，定义：

- dπ(z)=E[Gπ|Z=z]；
- fπ(z)=E[Gπ²|Z=z]。

Gπ为从现在起的未来收益，含终端奖励。矩核K0/K1/K2必须来自同一转移、观测和本步增量的联合测度。选择动作并在每个观测o后接合法树j_o时：

d'=Σo(K1ᵒ1+K0ᵒd_j)，
f'=Σo(K2ᵒ1+2K1ᵒd_j+K0ᵒf_j)。

交叉项K1*d保留增量与新状态的关联，不能用两个边际均值乘积替代。递推不含辅助参数θ、β或Δ，因此可以先构造共同系数来源，免除外层θ网格近似。零概率分支直接用非归一化零贡献，无须除零。

给定联合矩p=P(Z)、s=E[R1_Z]、t=E[R²1_Z]，τ=t1：

mπ=s1+p dπ，
qπ=τ+2s dπ+p fπ，
vπ=qπ-mπ²，
Fπ=mπ-βΔ(√(1+vπ/Δ)-1)。

完整有限库中比较Fπ得到此固定law/策略类的最优值，无梯度训练。若h严格递增，最大化绝对h⁻¹(F)与F同序；跨law的regret尺度不能因此混同。

随机反馈的内部随机数可预抽成合法纯树混合；总方差=组内平均方差+均值间方差，平方根凹性给F(mix)≤ΣwF_i≤maxF_i。因此单一固定law下有纯树最优；未知law下minimax-regret是不同量词问题，随机化仍可能有用。

这条路线消除网格误差，没有消除组合复杂度。完整树库可能随观察树指数增长；每树需2n个矩系数及结构指针。原2×48字段、F32/L1预算、共享网络和实际许可未必容纳理论最优树。固定θ下可删除的平面，也不能自动从全θ的F库删除。

来源：[矩库全文](sources/research_branch/global_ndu_planning_v1/moment_bank/THETA_INDEPENDENT_POLICY_MOMENT_BANK_ZH.md)、[root数学独审](sources/research_branch/global_ndu_planning_v1/POLICY_MOMENT_AND_RELU_ROOT_REVIEW.json)。

## 2. 状态充分性：根读出与在线过滤不能混同

矩库对固定初始根问题只用(p,s,τ)，不必每次输入完整t向量；但观测条件更新含tK0ᵒ1，通常不能仅由τ恢复。因此不能把“固定θ内层动作省去共同项t”推广为“任意时刻局部重优化都不需二阶信息”。

已审反例保持p=1、s=-2和相同未来核：A中R=-2确定，t=4；B中R=-1/-3等概率，t=5。β=1/10、Δ=1，动作0增量0；动作1独立增量1/100±1/2。所有终值在[-4,0]，动作1相对0的目标差分别为：

A：(11-5√5)/100<0；
B：(5√2-7)/50>0。

故统一动作函数若只能读相同(p,s)，不能对两个当前law都最优。这不证明交易累计收益不可见；若R精确可见，s=Rp、t=R²p，二阶信息可冗余。实际checkpoint必须先核真实输入语义。

## 3. ReLU直接编译与仿射头下界

已知有限库W(x)=max_j(a_jᵀx+b_j)，利用σ(z)=max(z,0)：

max(u,v)=σ(u-v)+σ(v)-σ(-v)。

把叶子补成2的幂，补已有平面副本，再作二叉比较树，可在实数算术下直接编译权重。N'为补齐数时，比较部分3(N'-1)个ReLU、最多ceil(log2N)层非线性，结构权重只需0、±1；没有训练。按首动作分组可生成分通道Q，但连续值网络不自动输出离散策略树指针，实际执行/平局规则须另验。

F32减法、加法仍会舍入。若初始平面误差e0，每层比较块误差e_l，max的1-Lipschitz性给最终误差≤e0+Σe_l。简单结构系数不等于零误差，更不保证能塞入原固定形状。

对实际固定head输入，若三个可行点满足x0=(x1+x2)/2，定义δ=(W(x1)+W(x2))/2-W(x0)>0，则任何仿射L都满足max_i|W(x_i)-L(x_i)|≥δ/2。区间证书可用(下界W1+下界W2)/2-上界W0建立δ下界。这个限制与梯度、解析求解或Agent改权重无关；只要函数类不变就无法突破。

它是值逼近下界，不能直接当动作错误或有限面板准确率下界。三点必须在真实可行输入域，中点关系必须针对实际head输入；上游非线性或编辑后表示变化会改变前提。状态alias更早：信息已经丢失时，加非线性读出也不能恢复。本文没有实测checkpoint碰撞、三点曲率或F32编译误差。

来源：[ReLU与仿射下界全文](sources/research_branch/global_ndu_planning_v1/relu_compilation/ANALYTIC_RELU_COMPILATION_AND_AFFINE_HEAD_GAP_ZH.md)。

## 4. 真实loader夹具已通过，旧v5失败保持

纯stdlib夹具执行bd7197-guard-loader-metadata-v1-once，真实外部exit0。两个各四模块的toy返回value=3；默认CPython导入尝试四个__pycache__读，均被guard拒绝；FrozenSourceLoader只读绑定源码，拒读0。两种方式guard安装后各4个绑定源码读、写尝试0。

四个新观测路径分别为__init__、verify、contract、admission的cpython-312.pyc。**它们是本次toy的路径，旧v5四次拒读的历史路径仍UNKNOWN。** 新机制复现不是历史日志恢复，也未重跑旧完整verifier。旧v5外部exit1、leaf1、严格guard失败不改写；数值body完整返回与physical成功必须分开。

源码检查包括绑定源码完整字节、未知namespace拒绝、assert开启、拒绝预先导入package；禁止NumPy/模型/reference/RNG、子进程和网络。实测reference/readout/generator/bootstrap及显式RNG API为0；解释器初始化的OS熵未插桩，不声称系统所有随机性为0。内部0.018421秒不含解释器启动，也不是性能对照。

原首次metadata准备的ENOSPC失败留存；释放的仅是已证明不被92绑定引用的重复缓存，没有删除或改变科学证据。该toy的audit hook不是OS沙箱或对抗代码隔离证明。真实包导入集成仍需自己的输入/源闭包和资格。

来源：[实际RESULT](sources/research_branch/guard_fixture_validation_v1/RESULT.json)、[root独审](sources/research_branch/guard_fixture_validation_v1/ROOT_INDEPENDENT_REVIEW.json)，固定6b103。原12个质量门仍只有10个通过；两个high-hazard门不能因loader修复而变绿，production adoption仍0。

## 5. 同步主干研究对原目标的影响

详见[固定main增量](MAIN_INCREMENT_REVIEW_ZH.md)，并保留25份main/base原文。关键结论：

| 方向 | 已新增/可复用 | 仍未证明 |
| --- | --- | --- |
| 状态/Reset | (k,h)与保额度重基；原费用/截止不重开 | 实际checkpoint包含正确年龄、后验和预算 |
| Continuation Q | 保存Bellman行、完整mask、受界语义准入 | 真实目标与状态版本一致的Q质量 |
| Belief/high-hazard | 预测下一观察与当前隐态的联合分解 | 退化机制已被因果定位或修复 |
| Call/Put | 按动作分组构造值通道的数学接口 | 交易行权/费用/收益与二元终止的实际映射 |
| NDU | 矩库、受限头、同点gap、真实费用合同 | 自然联合律、内容质量和同目标控制闭环 |
| hia/WSP | typed候选、既有资产、验证/恢复机制 | 实际对象编辑、native消费及恢复资格 |
| 编辑vs训练 | 解析子问题可免梯度；有信息/表达下界 | 实际同数据/预算的质量与保持收益对照 |

固定main已有TV24及two-moment/TV104普通测试发布，原新目标四模态接口仍source-reviewed。PRED旧512行诊断是launched-unobserved，不能借来宣称本次1536行面板修复。这里不重放未知作业，不新增主干科学，不修改其历史结果。

## 6. 本次交付边界

数学推导与独审不计作模型实验；toy是真实新metadata执行，成本单列；主干数字为既有记录的只读分析；native资产只做身份核对。本报告不预测待定shadow的结果，后续以真实external terminal、原始证据及独审另作增量。没有周期续研任务、没有为了凑时长开启长实验、没有以理论存在性代替实际checkpoint收益。

