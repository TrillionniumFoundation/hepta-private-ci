# HCSN 自由边界网络：审计、建模、权重编辑与执行进展

日期：2026-12-30，America/New_York。

**结论：可以把 He–Xiong 的股权与首达风险解析对象构造成可训练的连续神经算子。经过本轮实现，完整金融参数反传、两个特征等价方向的消除、核心编辑回放、输出漂移回退及平滑振荡起始机制都有具体代码或验证结果。通用多模态干细胞能力与同质量训练优势仍需要独立任务证据。**

## 1. 范围与当前主线

审计基线为 6d341283fb8c4eda5b147f77b4c8fb09c7e305ef。完整树清单有 34,709 个文件对象；tools/hcsn 有 1,568 个文件、101 个直接模块目录。按 hcsn 查询枚举了 265 个分支名，随后核读与本问题直接相关的主线、resolvent、integration、theta projection、grounded/stem-field 来源。

完整路径清单不等于逐行审完全部源码与证明；本轮没有把无关 Rust/应用代码、265 个分支的全部内容、所有历史实验记作已复审。范围与计数方法见 [AUDIT_SCOPE.json](AUDIT_SCOPE.json)。

| 部分 | 审计时已有 | 本轮实际增量 |
| --- | --- | --- |
| 金融核 | R11 九参数加状态 Jacobian；可去商式与近边界稳定求值 | 独立 80 位参考与 Green 首达积分，18 例核验 |
| 多层训练 | 旧 integrated_operator 固定金融 BASE，训练输入坐标和读出 | 所有金融参数与内生边界接入两层、八步同一个损失 |
| 参数反演 | 观测读出、零空间、QR 合并等特例 | 证明时间与票息两个特征等价方向，实施每层七维规范坐标 |
| 核心编辑 | 固定特征保护与读出更新 | 新核心完整回放补偿、可计算漂移界与逐事件数值回退 |
| 相变机制 | 稳定 renewal、首达/reset、联合 CTMC 等不同模型 | 实际 HX 通道上的双状态超临界 Hopf 构造与周期验证 |
| HIA | 源绑定的 binary64 仿射推进、宿主集成记录 | 明确完整金融算子与原生执行之间仍需连接的接口 |

resolvent 分支已有零流动性公开接口和完整九参数导数；主线 R11 公开域仍要求 liquidity≥1e-4。本轮没有把旧稳定商式重新记成新修复。integration 分支的 joint9 指九个联合 CTMC 状态，不代表九个金融参数均已被完整端到端训练。

审计期间主线又合入 858c0c7a764929e712ab6c77d38cdf1699bf79e8 的[整网稳定性证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/858c0c7a764929e712ab6c77d38cdf1699bf79e8/tools/hcsn/leased_stem_20261230/NETWORK_STABILITY_ZH.md)和[独立审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/858c0c7a764929e712ab6c77d38cdf1699bf79e8/tools/hcsn/leased_stem_20261230/NETWORK_STABILITY_REVIEW_ZH.md)。执行模型字节未变。该结果证明共同输入下有限层连续核的实数加权收缩，另保留零 elapsed、完整离散状态、普通范数暂态放大和真实 F64/HIA 相邻固定点等限制。它是并发主线成果，本轮没有重新认领其证明或原生实验。

## 2. 金融对象与神经建模的准确对应

[He & Xiong, Journal of Finance 67(2), 391–430 (2012)](https://www.princeton.edu/~wxiong/papers/rollover.pdf) 将资产扩散、债务滚动、流动性损失与股权最优停止联系起来。股权满足 value matching 和 smooth pasting；首达概率与贴现首达量是另一个边值对象。神经恢复、再生和 reset 方程需要显式增加。

本轮使用

\[
c=\frac{E(V;\theta)}{E(V;\theta)+b_*(\theta)},\qquad
p=G(V;\theta),\qquad h=F(V;\theta).
\]

c 为继续价值通道，p 为贴现首达风险，F 为有限金融期限内的首达概率。神经系统将 F 声明为独立神经时间单位中的强度，这个映射不等同于金融瞬时 hazard。

股权在停止区延拓为零后可为 C1；风险在停止区延拓为一通常仍有导数折点。固定参数的 b* 是常数，单独传它不能编码不同输入。层间应传安全距离、价值、风险、期望通量，或输入条件化参数，并保留边界导数。

本轮可训练的冻结流是

\[
\dot a=\tfrac12-(\tfrac12+h)a,\quad
\dot z=-\tfrac34z+\tfrac34\left[\frac{3(1-c)+9p}{16}+\tfrac14ha\right],
\quad\dot n=ha.
\]

a 为准备/恢复状态，z 为连续神经状态，n 为区间期望事件数。Call 增加会降低兴奋输入，风险增加会提高兴奋输入。四维增广矩阵指数给出冻结系数流，Fréchet 导数给出通道导数。

方形 (z,a)∈[0,1]² 正向不变，0≤n(t)≤t；证明和显式解见 [MODEL_AUDIT_ZH.md](MODEL_AUDIT_ZH.md)。期望计数可以大于一。固定通道时这是稳定系统，振荡起始必须另设反馈，见第5节。

## 3. 完整金融参数到损失的训练链

[parameter_flow_20261230](../../tools/hcsn/parameter_flow_20261230/) 每层有九个金融参数，跨八步共享。固定资产参考图包含外部输入、旧状态与下层当前输出；没有用随训练边界移动的输入参考抵消

\[
D_\theta\log(V/b_*)=-D_\theta b_*/b_*.
\]

边界导数由旧完整金融核供应。不能从 E(b*,θ)=0 写 -E_θ/E_V，因为 smooth pasting 会令分母为零；须对独立自由边界残差求导或使用等价解析边界表达。

| 本轮实跑 | 本地 | HeptaRuntime Colab CPU |
| --- | ---: | ---: |
| 金融参数梯度 | 18 个方向均非零 | 18 个方向均非零 |
| 中央差分第一档最大相对误差 | 2.0646e-8 | 2.0644e-8 |
| 中央差分第二档最大相对误差 | 3.1235e-9 | 3.0405e-9 |
| 保持前向不变但冻结边界的梯度相对 L2 误差 | 0.85569 | 0.85569 |
| 初始控制损失 | 2.65951e-5 | 2.65951e-5 |
| 十二步后控制损失 | 3.24387e-7 | 3.24387e-7 |
| 资格检查 | 12/12 | 12/12 |

两层边界从共同的 67.44151539 实际变成 67.27950373、67.59336591。轨道保持正安全距离，并满足已有充分停止条件 P−αb*>0、C−(r+ℓ)αb*>0。

独立审查使用不同目标、7/11 步、不同步长和初态，参数中央差分最大绝对误差 4.17e-11。记录区分准入修改前的独立数值执行和最终准入代码审阅；最终源码另有完整实跑及源哈希核验。

这个 teacher 控制任务测试完整梯度和优化，并没有提供自然语言或多模态质量分数。

## 4. 时间规范、参数场与 θ 接口

本轮证明：对 s>0 同时变换

\[
(r,\delta,\sigma,\ell,m,C)\mapsto(sr,s\delta,\sqrt{s}\sigma,s\ell,m/s,sC),
\]

保持其余参数与资产 V 固定，合法自洽边界解集合满足

\[
\mathcal B(\theta_s)=\mathcal B(\theta).
\]

选取唯一或等变的可微分支时，b*、E、F、G 不变；作者归一化单位债券价格乘 s，而债务组合总价值不变。证明同时保留债价对候选边界的依赖和债务期限密度。

因此 Jacobian 有零方向

\[
v_{\rm time}=(r,\delta,\sigma/2,0,0,\ell,-m,C,0).
\]

九个坐标导数分别非零，与整体存在不可辨识方向并不矛盾。

新 [parameter_gauge_20261230](../../tools/hcsn/parameter_gauge_20261230/) 固定金融期限参考 m_ref，采用八坐标

\[
\eta=(rm,\delta m,\sigma\sqrt m,\alpha,\mathrm{tax},\ell m,Cm,P).
\]

规范化同时验证原端和规范端参数盒及停止准入；完整反向传播通过常量 Jacobian 回到八坐标。两层共有16个方向。实际预测前后差约7.36e-16，完整损失中央差分相对误差约1.97e-8/4.22e-9，复数及非法期限输入明确拒绝。

单独固定时间只去掉一个已证冗余。进一步分析表明，在当前 Call/F/G 观察族中还有一个精确方向。新 [feature_gauge_20261230](../../tools/hcsn/feature_gauge_20261230/) 固定 R=r+ℓ 和当前准入边界 b，对合法 t 定义

\[
C'=C+t,\quad P'=P+t/R,\quad
\alpha'=\alpha+t/(Rb),\quad
\mathrm{tax}'=1-\frac{(1-\mathrm{tax})C}{C+t}.
\]

其余参数固定。税后票息、q=(P−C/R)/m 和 αb/m−C/(mR) 不变；解析边界分子增加 tS/(mR)、分母增加 tS/(mRb)，比值仍为 b。因此 b/E/F/G 与归一化 Call 保持不变。单位债券价格则增加 t/(mR)，所以有固定单位的独立债务观察可以区分这条关系。

本轮已把时间与票息规范组合为每层七坐标，并完整求导原九参到七坐标的规范化映射。12/12检查和8项非法输入拒绝通过：两层网络预测差7.77e-16，14个梯度分别非零，中央差分相对误差5.05e-7/3.23e-8，原九参数梯度重构误差3.96e-15。

固定资产观察面板的原九维、时间规范八维、最终七维数值秩均为7。七维条件数在窄观察区间约176203、宽区间约12044。两个精确不可辨识方向已被消除；剩余坐标仍病态，有限面板数值秩不构成全局唯一反演定理。这是神经特征的规范约定，不能用来任意改变物理合同或要求保留的债价。

![两个精确特征等价方向与剩余条件数](HCSN_Identifiability.png)


一般逆作用钟 A_t=∫χ(X_s)ds、Y_a=X_{τ_a} 的生成元是 L/χ：漂移除以χ、扩散除以√χ，贴现和运行费率同步除以χ。正确保持物理合同的纯换钟不创造额外风险函数。若在动作钟仍保留原贴现率，实际改成另一个损失问题。

随机边界也有动态。若 log V 与 log b 的漂移/噪声是 ν_V,σ_V 与 ν_b,σ_b，则

\[
d\log(V/b)=(\nu_V-\nu_b)dt+(\sigma_V-\sigma_b)\cdot dW.
\]

交叉变差、边界的 Itô 项与历史依赖必须保留。逐段调用静态金融核是明确的神经组合；一般连续运动边界的首达解需另外求得。

非线性评价中，原值沿切线律传播通常带运行补偿，方向导数是另一对象。改变扩散或可观察二次变差，也一般不能只沿旧路径作漂移重加权。FBSDE 表示必须补上自洽、适定性和可辨识条件，才可能变成参数逆设计。私有 theta-theory 的详细源身份和最新含费差量保留于用户私有接口审计，没有整篇复制到公开仓库。

## 5. 平滑的相空间振荡起始机制

新 [phase_feedback_20261230](../../tools/hcsn/phase_feedback_20261230/) 使用实际 HX BASE，令

\[
Q(x)=G(be^x)-\frac{E(be^x)}{E(be^x)+b},
\quad x(z)=0.30-0.08\tanh z,\quad q(z)=Q(x(z)),
\]

\[
\dot z=-z+g[q(z)-q(0)]-a,\qquad \dot a=0.1(z-a).
\]

所有 z 都满足0.22<x(z)<0.38，始终位于金融继续区。Call 的负号、风险的正号、适应变量和饱和资产图是新增神经建模选择。

对一般适应式 a'=ε(z−λa)，记 T=ελ、q_j=q^(j)(0)，若 q_1>0、ελ²<1，则

\[
g_H=(1+T)/q_1,\qquad \omega^2=\epsilon-T^2>0.
\]

特征值横截速度是q_1/2。当前坐标和原神经时间的径向三次正规形系数为

\[
L_{\rm rad}=\frac1{16}\left[g_Hq_3+
\frac{T}{\omega^2}(g_Hq_2)^2\right].
\]

二次非线性造成的平方项不能漏掉。实际实例的区间包含验证给出g_H∈(6.097,6.099)、L_rad∈(−0.121,−0.120)，高精度中心值分别为6.09784597646和−0.120683242619。因此符合局部非退化超临界 Hopf 条件。

| g/g_H | 数值周期 | z 半峰峰值 | 非平凡 Floquet 乘子 |
| ---: | ---: | ---: | ---: |
| 1.002 | 20.95927303 | 0.09552400 | 0.95493948 |
| 1.010 | 21.01799137 | 0.21402730 | 0.79379047 |
| 1.040 | 21.20577305 | 0.43021996 | 0.39910044 |

两档积分容差的最大周期差约1.62e-12；返回映射有限差分与 Floquet 公式最大差约2.10e-8。低于阈值、反转资产图和冻结金融反馈的负对照均衰减。

局部 Hopf 条件有解析推导与区间系数验证；这三条有限距离周期是 shooting/ODE 数值证据，不是区间 ODE 全局证明。轨道没有真实 default 首达或 reset，输出是连续风险周期；生理尖峰、爆发发放和全局周期唯一性仍需额外建模。

金融特征有解析式，整个反馈神经时间流由 ODE 求解。该模块目前未与完整训练 tape 合并。严格全局收缩的同一自主系统不能同时拥有非平凡自发周期；稳定记忆模式和再生振荡模式需在配置与理论上分别定义。

## 6. 无 BP 核心编辑：已完成的有限闭环

新 [replayed_feature_edit_20261230](../../tools/hcsn/replayed_feature_edit_20261230/) 在核心改变后完整回放相同历史，取新保护特征K'和新编辑特征X'。定义

\[
A=[K';X'],\quad B=[KW^\top;Y],\quad R=B-AW_c^\top.
\]

精确可行条件是(I−AA†)R=0，最小改动为ΔWᵀ=A†R。SVD 截断后检查完整残差，再对实际F32存储权重重放。旧state不能重新贴上新core_id使用。

实际修改smoke Stem输入投影、drive偏置与记忆rates；12行保护、4行编辑，另有未用于拟合的102行较长历史：

| 测量 | 结果 |
| --- | ---: |
| 旧键编辑放进新核心后的保护漂移 | 0.0468719920 |
| 新回放补偿后的实际F32保护误差 | 1.58176e-8 |
| 编辑目标误差 | 1.56831e-8 |
| 独立历史最大漂移 | 0.0576241212 |
| 独立历史RMS漂移 | 0.00737599537 |

编辑使用零次梯度与零次优化器更新。目标是明确的数值ACT坐标变化；84个角色行是数值探针，没有被称为84项真实设备任务。原坏结果完整保留。

### 轨迹外拒绝与实际输出回退

[GUARD_ZH.md](../../tools/hcsn/replayed_feature_edit_20261230/GUARD_ZH.md) 从

\[
y'-y=W'(f'-f)+(W'-W)f
\]

建立同时包含核心、记忆和读出放大的漂移预算。固定配置上的有限事件传播使用实际权重范数；同过渡核心、同初态、同盒内驱动的两正记忆率满足全时间界

\[
|q_a(t)-q_b(t)|\le\sup_{s\ge0}|e^{-as}-e^{-bs}|
\le\min(1,|a-b|/(2\min(a,b))).
\]

本轮后续预算取0.001。原候选的保守实数界为2.56649，实际已知漂移0.057624，拒绝。小rates改动的界约1.49e-8；将记忆读出放大后，即使rates只小幅变化，也实际出现0.197764漂移。因此“核心参数变化小”本身不是足够的信赖条件。

解析界用精确有理数评估存储参数，但未覆盖整条浮点执行误差。数学界通过仍标记需要数值资格。

另实现同一实际历史的双前向守卫：旧、新模型从独立初态推进，对实际binary64返回值做精确比较；超预算返回旧输出，候选算术失败则禁用影子。原候选102次全部回退，实际释放漂移为0；小bias编辑102次全部返回候选，漂移精确为1/1048576。

回退没有修好原候选。统一0.001预算也阻止原+0.05有意目标，允许特定编辑需事先定义场景/坐标预算。正常影子事件需要两次模型前向与两份动态状态；保障针对同一实际观测的数值分数，不保证反事实闭环轨迹或语义正确性，尚未接入生产owner激活。

## 7. 最新编辑文献与 Parameter Field 的实际作用

| 正式来源 | 可吸收的方法 | 与“全部免训练”的区别 |
| --- | --- | --- |
| [EMMET, Findings EMNLP 2024](https://aclanthology.org/2024.findings-emnlp.903/) | 保持/写入的等式约束、批量求解 | 已有表示上的可达目标 |
| [AlphaEdit, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/file/29c8c615b3187ee995029284702d3f43-Paper-Conference.pdf) | 保护子空间与零空间更新 | target value优化仍包含梯度下降 |
| [StableEdit, ICML 2026](https://proceedings.mlr.press/v306/ma26f.html) | 长期归一化、whitening与ridge | 归一化的是value gradients |
| [AnyEdit++, ICML 2026](https://proceedings.mlr.press/v306/tian26e.html) | 按语义结构选编辑段和锚点 | 依赖已有模型表示与生成行为 |
| [GLIME, EMNLP 2026](https://aclanthology.org/2026.emnlp-main.170/) | 回放、偏好目标、梯度约束 | 编辑命中与泛化分别检验 |

这些研究支持有目标的快速修改。助手可把知识外显为规则、示例、算子约束和目标，再编译或求解权重；没有证据表明未知新骨干的全部语义权重能从自然知识直接唯一填出。

仓库 [PFT R17](../../tools/parameter_field/RESEARCH_PROGRESS_R17_ZH.md) 已区分手工梯度与无梯度：零autograd不等于没有梯度下降。其保存的独立自然文本面板仍是DENY_ALL，本轮没有重跑或改写旧失败结果。已知完整条件概率或值场可以帮助反演；仅有有限输入输出、最终token或FBSDE形式不能消除缺失信息与参数等价。

## 8. 相对 SNN、Transformer、SSM 的机会与成本

| 维度 | 本路线的机会 | 应比较的真实指标 |
| --- | --- | --- |
| 时间与状态 | 显式时间单位、连续推进、readiness和多尺度记忆 | 不规则采样质量、长期状态误差、实际延迟 |
| 梯度 | 延续域中解析价值/风险及状态流可微 | 边界/事件切换、临界附近条件数、完整梯度成本 |
| 流式计算 | 有限记忆模态可用固定状态推进 | 长距离检索质量、状态容量、并行扫描条件 |
| 直接编辑 | 可解释少量参数、明确读出可达性 | 目标成功、旧任务保持、回放和守卫全部成本 |
| 干细胞复用 | 共享状态基座，角色使用不同目标/读出 | 原始模态到真实行动的完整持久闭环 |

[EventProp](https://pmc.ncbi.nlm.nih.gov/articles/PMC8213775/) 已能在相应事件横截条件下对传统SNN计算准确梯度，因此可微性本身不是HCSN独有优势。[Mamba-2/SSD](https://proceedings.mlr.press/v235/dao24a.html) 也应作为强状态空间基线；递推结构或线性序列复杂度不能独立证明训练领先。

[当前主线自然字节实验](../hcsn_continuation_20261229_r2/INTEGRATION_ZH.md) 的保存结果：直接读出NLL约4.752–4.770，固定特征CE约2.783–2.788，输入坐标与头部CE约2.704–2.714，同池bigram为2.377333。直接平方损失改善没有变成更好NLL；单独求解时间也不是两个seed都快于同MSE优化更新。

这些是本轮核读的旧报告，不是本轮重训。下一阶段必须同时改善表示、目标分布与同质量完整成本，才能建立训练优势。

## 9. Hepta Cell 与 HIA

建议共享状态转移基座：模态适配器给出有界观测，金融算子与记忆形成状态，类型化读出给出proposal，塑性与执行层控制版本、回放和动作权限。

主线十一类CellRole为Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication。角色划分应依据输入输出、状态和责任边界；共享算子不等于各类语义能力已经成立。

HIA适合承担：

1. 稳定特殊函数、边界求解、状态推进、导数和参数约束的原生实现。
2. 区分金融期限、神经时间、恢复状态、记忆和期望事件数的状态ABI。
3. 核心身份、读出版本、状态归属、租约及回滚。
4. 统一CPU/GPU/NPU后端的数值、精度和执行合同。

现有HIA证据覆盖仿射binary64算术与宿主调用。金融特殊函数、完整网络、读出、编辑和所有导数还需完整原生链验证。语言和形式化执行规则能约束实现，但不能提供缺失语义信息或自动解决参数识别。

## 10. 证据、复现与剩余完成条件

![实测参数流与编辑结果](HCSN_Free_Boundary_Results.png)

图表读取真实结果和固定金融核，保留保护轨迹外的漂移。[hcsn_cloud_results.json](hcsn_cloud_results.json) 与 [CLOUD_RECEIPT.json](CLOUD_RECEIPT.json) 记录已完成Colab交叉验证，15个上传源文件的SHA-256逐项匹配；Python3.13.18、NumPy2.4.6、SciPy1.16.3，科学脚本约5.71秒，已collect并释放资源。这是小型数值交叉验证，不是二十小时训练。

Kaggle评估返回HTTP401，未提交任务。根AGENTS要求的codex-rs/just fmt已尝试，但物化子树没有codex-rs，命令未执行；未将其称作通过。没有改Rust文件。GitHub并发推送会取消旧提交的CI，最终CI状态另以实际查询为准。

本地执行环境随后离线。已验证的首批代码、数学与云端证据已先推到main，后续通过HeptaRuntime远端恢复并发布。恢复文件必须匹配原源哈希；重新执行的结果按新执行环境单独记录。

复现基础命令：

~~~sh
python3 -B tools/hcsn/parameter_flow_20261230/verify.py
python3 -B tools/hcsn/parameter_gauge_20261230/verify.py
python3 -B tools/hcsn/feature_gauge_20261230/verify.py --output /tmp/hcsn_feature_gauge.json
python3 -B -m unittest tools.hcsn.replayed_feature_edit_20261230.test_editor -v
python3 -B -m tools.hcsn.replayed_feature_edit_20261230.qualify --output /tmp/hcsn_edit_results.json
python3 -B -m tools.hcsn.replayed_feature_edit_20261230.qualify_guard --output /tmp/hcsn_guard_results.json
python3 -B -m tools.hcsn.replayed_feature_edit_20261230.qualify_paired_guard --output /tmp/hcsn_paired_results.json
python3 -B research/hcsn_free_boundary_audit_20261230/hx_independent.py --compare-dir . --output /tmp/hcsn_financial_audit.json
python3 -B research/hcsn_free_boundary_audit_20261230/build_cloud_payload.py --output /tmp/hcsn_cloud_crosscheck.py
~~~

各新模块的数学域、运行命令和原始结果在相应目录。以下目标仍需继续闭合：

| 目标 | 完成标准 |
| --- | --- |
| 振荡模块接到网络训练 | 反馈ODE/事件定义、耦合层间边界、完整梯度与训练实证统一 |
| 参数反演 | 消去两个已证特征规范后，剩余观测秩、误差与条件数可控 |
| 未来任务保持 | 轨迹外预算、浮点执行、独立任务质量与动作结果共同达标 |
| 多模态干细胞 | 原始文字/图像/音频/设备状态到类型化行动的持久状态闭环 |
| 训练优势 | 同数据、同目标质量、同硬件与完整成本，对SNN、GRU/SSM和Transformer比较 |
| 完整HIA链 | 金融核、边界、流、记忆、读出、编辑、导数与ABI实际原生执行 |

本轮未把模型参数文件大小、目录数量或测试项数量替代这些目标，也未声称已连续完成二十小时研究或已完成全部基础模型任务。
