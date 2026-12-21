# Hepta Continuous Spiking Network：全仓清点、数学可行性与实验审计

日期：2026-12-19。主线清点对象为 `45f4d808197b04a6a68ba4b2ac3d6f0c80944573`；继承研究基线为 `3e8e0c934945244de9478d15e0fc1a9b7cca49ef`。本报告将已有成果、本轮新增推导、实际资格结果和待完成事项分别列明。

## 结论

**可以把 He–Xiong 的自由边界、价值匹配和解析微分技术发展成有明确控制目标的连续脉冲网络；当前已经得到可执行的有限模型、受约束的精确梯度、两个有条件的直接辨识求解器，以及保留指定旧固定点的权重编辑器。** 原金融论文不能直接充当具有重置、连续发放和输入反馈的神经元模型，也没有现成的一对“equity call 与 default put”可以原样接成全模态网络。

本轮新增的实质是：给最新通用双细胞概率流加上严格边界通信约束；在实际约束下构造表示能力与因果传播证明；从完整状态直接恢复 18 个参数；把已验证的单元最优边界做成可微自洽层；进一步证明慢变内生反馈下的显式次优界，并实现给定新目标边界时保留旧样本固定点的直接权重编辑。与此同时，原 v1 五参数联合训练只有 **1/3** 个种子通过；保留失败并诊断停滞后，冻结双起点 v2 在三个新种子上 **3/3** 通过。继承 HAR 实验仍没有支持相对 GELU 的性能或训练时间优势。全模态预训练、一般 BP 替代、所有 blocker 闭合都不属于已完成结论。[理论](THEORY_ZH.md)、[QVI 新推导](QUASISTATIC_QVI_BOUNDARY_ZH.md)、[v1 原始资格](evidence/QUALIFICATION_V1_RESULTS_ZH.md)。

## 1. 仓库审计覆盖了什么

主线全部 **12,595 个 tracked blob、176,183,843 字节**已读取并计算身份；其中 12,349 个文本文件、3,480,317 行，无读取或对象错误。逐文件清单还保留重复内容及主题归类。这是全量内容清点与身份扫描。深入语义审阅集中于 HCSN、概率流、训练与编辑、运行时及相关证据；不能把读取全部字节表述为已逐行证明全仓功能或安全正确。[清点摘要](audit/main_inventory_summary.json)、[完整身份清单](audit/main_source_inventory.json.gz)。

必须纠正“仓库此前没有 boundary-only network”的判断：主线 [`hcsn_qvi.rs`](../../codex-rs/hepta-neuron/src/hcsn_qvi.rs) 已有 **8 cell、166 参数、40 个活动格点、8 个不应期 age 状态**的研究 CPU 路径 `HCSNQ001`，跨层使用旧时刻边界，运动坐标传播采用 `MU - velocity`。但其 target 是 `LOW + SPAN * sigmoid(drive)`，再经松弛推进；这证明它有设计的移动边界语义，尚不等于输入驱动的最优 QVI 边界。另一路 [`hcsn_pen_phase.rs`](../../codex-rs/hepta-neuron/src/hcsn_pen_phase.rs) 的生产 `HCSNPD01` 是不同的 24-cell 模型，两者不能互换格式、资格或发布身份。

继承研究已经具有 stationary reset QVI、两 regime 的 C¹ 接缝、质量守恒概率流、反馈伴随、renewal 稳定性等结果。两 regime 数值 API 实际已经存在，旧阶段文档中的“尚未实现”被后续实现覆盖。本轮没有把这些继承成果重新计作突破。新增 strict wrapper 修正的是较新的通用双细胞 `coupled_flow.py` 允许 Z/H 绕过边界传递远端内部状态的问题。[继承 QVI 理论](../hcsn_audit_20261219/STATIONARY_RESET_QVI_THEORY_ZH.md)、[已有两 regime 实现](../hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/two_regime.py)。

## 2. 从金融自由边界到神经动力学：哪些映射成立

He 与 Xiong 的 *Rollover Risk and Credit Risk*，*Journal of Finance* 67(2), 391–430（2012），研究债务滚续损失与内生违约的相互作用。其可迁移技术包括扩散生成元、债权／股权价值方程、value matching、smooth pasting 和边界的隐式确定。原股权在违约边界满足价值与斜率条件；违约后原问题结束，论文没有为神经元提供发放后的恢复循环。[正式 DOI](https://doi.org/10.1111/j.1540-6261.2012.01721.x)、[作者保存的正式论文](https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf)。

| 金融概念 | HCSN 中可采用的对应物 | 必须新增或区分的语义 |
| --- | --- | --- |
| 资产扩散与价值方程 | 活动状态扩散、局部控制生成元 | 需重新定义神经状态、单位、收益和代价 |
| 内生 default boundary | 由目标决定的发放／干预边界 | 默认吸收须改为 reset 加正不应期 |
| equity 的有限责任结构 | 继续价值与非负 Call surplus | 新控制值不等同原股权价格 |
| 违约首达风险 | 首达变换、事件计数、通量 | 这些量不同于任意平滑 risk 特征 |
| 滚续损失反馈 | 本地 Call/Risk 对边界的反馈 | 反馈符号、动态适定性和稳定性须另证 |

当前可完整验证的单元定义为：活动时 \(dX=\mu dt+\sigma dW\)，运行收益 \(a(X-c)\)，每次干预支付 \(K>0\)，随后等待固定 \(r>0\)，再回到 H；不允许免费永久退出。这样构成一个新的重置控制问题，而非把原金融变量换名。正不应期也排除有限时间无限发放。

在 margin \(s=X-b\) 上，Call surplus 可取
\[
C(s)=\frac a{\rho\lambda}\left[\lambda s_++e^{-\lambda s_+}-1\right],
\quad P(s)=(1+\lambda s_+)e^{-\lambda s_+},
\quad \lambda=\frac{\mu+\sqrt{\mu^2+2\sigma^2\rho}}{\sigma^2}.
\]
两者非负并以 C¹ 方式跨状态阈值相接。这里的 P 是设计的平滑观测量；真实折现首达量是 \(e^{-\lambda s_+}\)，真实 renewal 计数还有重复发放的分母，它们在状态阈值或 regime 接缝可能不可微。不能将 P 称为原论文的 put，也不能由平滑观测量推出真实事件处处有导数。主线旧风险核 `exp(-ks)*(2-exp(-ks))` 与本研究的 P 也不是同一函数。[继承理论的观测量与事件接口](../hcsn_audit_20261219/STATIONARY_RESET_QVI_THEORY_ZH.md)。

还要区分“可微”与“梯度有用”：如果始终在阈值上读取价值或 Call，smooth pasting 恰好给出零状态斜率。传播边界、margin 或历史是不同的观测选择；后文收益中心到最优边界的正导数界，才为一个明确通道排除了这种退化。连续群体、首达和移动阈值本身也有既有研究先例；新颖性须落实在目标决定的边界、再生概率流、可训练通信与可验证编辑的具体组合，而不能仅凭名称或双通道宣称全新范式。[相关已有模型与范围核对](../hcsn_audit_20261219/HCSN_RESEARCH_SYNTHESIS_ZH.md)。

## 3. 严格只传边界：可训练性与表示能力

本轮 [`boundary_only.py`](boundary_only.py) 为每行本地读出 L 指定 owner，要求 Z/H 只能读取同一 cell、B 为对角矩阵，跨 cell 只允许 Wb。前向、允许的 JVP、VJP 和参数编辑都必须满足同一结构；只让当前矩阵乘积偶然抵消远端项不够。外部输入也不能偷偷携带其他 cell 的内部状态。该包装器复用冻结概率流，不修改原始实现。

同步更新给出唯一的跨单元一阶路径 \(x_j\to b_j\to x_i\)。沿距离 d 的路径，初始内部状态扰动最早在 2d 步影响远端状态、2d+1 步影响远端边界；这只是最早允许时刻，导数仍可能因特定参数为零。相邻边界记录能通过 atanh 恢复一个本地投影，完整历史的可观测性则取决于相应矩阵在零质量切空间上的秩。一个标量边界不能自动替代完整活动密度和不应期状态。[详细证明](THEORY_ZH.md)。

表示能力证明使用真实有限概率流的两步构造：输入仅写入 source 初始边界，hidden 的外部 u 保持样本无关；其输出恰好包含
\[
b_2=c_0+\alpha B\tanh\!\left[\kappa\operatorname{sigmoid}(w^\top s+\theta)\right].
\]
构造保留正总质量、正 Call/Risk 系数及 \(|\eta|\le1/2\)。该激活有界、非恒定且非多项式；足够多的 source/hidden cell 和线性 head 可嵌入 Leshno 等人的通用逼近定理。这是满足本架构约束的嵌入，不是新创的通用逼近定理。当前可执行核心仍为双 cell，数值核对的是构造单元，不是已经实现任意宽度网络；证明也不提供训练收敛率、固定宽度保证或优于 Transformer 的结论。[Leshno 等，1993 正式 DOI](https://doi.org/10.1016/S0893-6080(05)80131-5)。

实际 strict wrapper 的构造验证第二版 **969/969 检查通过**：包括 105 个构造点、18 个有限差分方向、质量与因果控制，以及禁止 Z/H 梯度必须为零。最大有限差分误差为 3.895e−12，质量误差为 2.220e−16；旧版 864 项原结果单独保留。这些数值是恒等式与有限离散梯度核对，和后文训练协议 v2 是两套不同记录。[表示验证摘要](REPRESENTATION_RESULTS.json)。循环网络还需本地衰减与跨边界增益的 small-gain 条件；概率非负性本身不保证稳定，也不保证长期梯度不消失。

## 4. 真正输入驱动的最优单元边界与慢变网络

令单元物理参数固定，只改变收益中心 c。记已有 stationary 最优边界为 \(b=\mathfrak b(c)\)，置 \(q=e^{-\rho r}\)、\(F(y)=y+e^{-y}-1\)。本轮给出跨两 regime 的统一精确逆：
\[
\mathcal C(b)=b+\frac\mu\rho+\frac1\lambda+
\frac{\rho K}{a(1-q)}-
\frac{qF(\lambda(H-b)_+)}{\lambda(1-q)},
\qquad 1-q\le\mathfrak b'(c)\le1.
\]
正 gap 的 Lambert W 闭式已见于继承理论，本轮将它整理为收益中心的两 regime 前向表达，并补充 \(\max(t,z_0)\le z\le\min(t+q,t/(1-q))\) 的稳定求根区间；该整理不计为新的单元 QVI 解。随后的一次 120 点开发核对中，SciPy 分段直接式有 3 个 NaN、共 12 点超预声明描述误差容限或非有限；现有浮点参考接受 104 点、拒绝 16 点，接受点中也有 7 点超同一容限。高精度 oracle 与误差分解均保留，原有数值 API 未被替换。此结果补充了常规单元测试之外的极端参数数值限制。[解析表达与数值域](LAMBERT_BOUNDARY_ZH.md)、[原始结果与归因](evidence/LAMBERT_DEVELOPMENT_FINDINGS_ZH.md)。

因此可把输入映射到目标参数，再求真实单元自由边界，而非任意设计阈值之后追加“最优”解释。冻结本地特征 s 时，自洽层
\[
b_i=\mathfrak b_i(s_i+\textstyle\sum_jW_{ij}b_j)
\]
在 \(\rho(|W|)<1\) 下有唯一固定点；其精确微分为
\[
db=(I-D_cW)^{-1}D_c\,[ds+(dW)b],\quad
D_c=\operatorname{diag}(\mathfrak b_i'(c_i)).
\]
[`qvi_boundary_layer.py`](qvi_boundary_layer.py) 实际复用已有两 regime API，当前数值准入使用更保守的绝对行和小于 1。若迭代中重算依赖候选 b 的本地通道，必须在收缩条件与 Jacobian 中同时加入该本地斜率。固定点收敛只说明冻结单元最优边界相互一致，不能单凭它声称解出了完整非平稳最优控制。

进一步令 c 成为重置时保留的本地连续状态：
\[
\dot c_i=L_i\tanh(\beta_i-w_{C,i}C_i+w_{P,i}P_i+\sum_jW_{ij}b_j+U_i u),
\quad b_i=\mathfrak b_i(c_i).
\]
物理生成元保持不变，margin 漂移为 \(\mu_i-\mathfrak b_i'(c_i)\dot c_i\)。因此 Call 抑制边界上升、恢复 margin，Risk 推高边界、减小 margin，给出了明确的两通道作用符号。

对共同折现率、固定物理参数、相同反馈律和初态、所有比较策略统一满足 \(|\dot c_i|\le L_i\)、受控过程适定的类，移动单元阈值策略 \(\pi_Q\) 相对于完整耦合重置目标满足
\[
0\le V^*-J^{\pi_Q}\le2\sum_i a_iL_i/\rho^2.
\]
证明保留不应期候选值 \(e^{-\rho d_i}U_i(H_i;c_i)\)，用全域 \(-a_i/\rho\le U_{i,c}\le0\) 控制残差，包含 smooth fit、增长、Doob 矩界及折现终端项。这是有条件的近最优保证；L 越小，界越紧，输入响应也越慢。它不覆盖 c 跳变、直接 Brownian c、变动 reset/扩散参数或一般任务损失。[完整假设与证明](QUASISTATIC_QVI_BOUNDARY_ZH.md)。

![固定物理参数下的实际 QVI 边界 API 与导数界](figures/qvi_boundary_and_derivatives.png)

## 5. 直接辨识与保留约束的免 BP 权重编辑

第一类针对严格双细胞有限概率流：已知几何、物理参数、完整 u/x/b 转移，利用尾部质量守恒消去内部通量，恢复逐格转移率；经 sigmoid 的 logit 和边界过滤器的 atanh 反演，得到两个满列秩线性系统，恢复 W、本地 Z/H、偏置及 Call/Risk 共 **18 个参数**。反射顶端的额外扩散与不应期队列转移都被保留；求解器没有读取教师权重或隐藏 Jacobian。[推导](DIRECT_IDENTIFICATION_ZH.md)、[实现](direct_identification.py)。

这要求活动占据正、逆变换远离饱和、设计充分激励且观测符合该模型。小占据、小时间步、观测噪声和弱激励会放大误差；当前程序拒绝明显不符模型的数据，尚不是一般带噪隐状态估计器。完整状态监督比事件监督或任务标签含有更多信息，不能直接用其耗时与 BP 耗时相除，宣称同等质量加速。

第二类是新 QVI 代数边界层：已知物理参数、外部驱动及观测边界时，直接构造 \(\mathcal C_i(b_i)=u_i+\beta_i+\sum_jW_{ij}b_j\)，再线性识别连接。它不需要完整概率状态，但只识别这个 stationary 层，还要求秩与收缩预算。若只有最终类别或文本答案，内部边界目标并不会凭空出现。两种方法适合初始化、迁移、故障修复及局部编辑，尚未解决从原始多模态数据学习全部隐藏表征的信用分配。

新三细胞 QVI 层的 6 项独立测试通过：跨两 regime 的逆映射最大 roundtrip 误差 2.22e−16，采样 QVI 残差最大 1.78e−15；16 条训练边界样本恢复 W／bias 的最大误差为 2.77e−15／3.66e−15，5 个新驱动的预测误差为 3.11e−15。一个 cell 恰在 C¹ 接缝时，步长 2e−6 的中心差分与隐式 VJP 最大差异为 3.46e−6；此处二阶导数跳变，误差为 O(h)，没有据此声称全域机器精度。原始配置、输出及执行源保存在 [独立 QVI 层记录](evidence/qvi_layer_development_v1.tar.gz)。

### 新目标编辑与旧边界保留

本轮还实现了固定 physics/bias 的边界权重编辑。令保留矩阵 \(K_{\rm keep}\) 每行为一个已验证旧边界，新目标驱动误差为
\[
d=\mathcal C(b_{\rm new})-u_{\rm new}-\beta-Wb_{\rm new}.
\]
把新边界投影到保留矩阵的零空间，得 \(p=P_{\ker K_{\rm keep}}b_{\rm new}\)。当 p 非零时，经典最小范数公式
\[
\Delta W=dp^\top/(p^\top p)
\]
满足 \(\Delta W K_{\rm keep}^\top=0\) 和 \(\Delta Wb_{\rm new}=d\)。更新后的 W 若继续满足收缩条件，旧边界和新目标均是各自输入的唯一固定点。因此精确算术下保护的是完整 stationary 非线性层，而非仅一个线性化输出。[证明与作用范围](QVI_BOUNDARY_EDIT_ZH.md)。

[`qvi_boundary_edit.py`](qvi_boundary_edit.py) 已实现逐行 editable mask、数值秩与近冲突拒绝、所有派生残差有限性检查、收缩预算和真实前后固定点核验。最终 6 项开发测试通过：新目标误差从 0.0225588 降至 6.8834e−15，两条旧输入最大预测误差 1.0103e−14；非零编辑使用 1 次 SVD、6 次完整 solve、9 次 inverse，API 时间 0.05034 秒包含这些验证。外部目标获取成本未计入且明确为未知，不据此计算 BP 加速比。两轮源码、原始结果与独立复核均保留。

原始权重不被修改，返回值仅为候选；禁止位置和无操作候选保持位级身份。还验证了“最小范数候选超预算，其他编辑仍可行”的反例，所以预算拒绝没有被包装成全局无解。该方法需要可观察目标边界、固定物理参数和偏置，只保护指定旧 stationary 样本；满秩保留数据可能消除全部非零编辑空间。

## 6. 冻结 v1 实验：成功与失败都保留

本节与下文 v2 的事件监督训练使用 `boundary_only.py` 的 **tanh 边界过滤器加有限概率流**。第 4–5 节的真实 stationary QVI 边界对应 `qvi_boundary_layer.py`，已单独完成逆映射、隐式微分及连接辨识验证。慢变内生反馈的动态 QVI 结果目前是有条件的理论界；其完整执行与训练还需把这些部件接合并单独验证，不能将本节的训练成功转记为动态最优 QVI 网络已经训练完成。

科学源码冻结于 `02f19cdf8a9dd6a674a2e4030fdf15bfd1b161ba`，资格种子 1301、1302、1303。13 项冻结回归通过，执行前后源码 SHA-256 一致；整体科学资格 **all_passed=false**，退出码 1。完整原始 JSON/NPZ、日志和源码封装保留，不以较好的一次替换较差结果。[v1 完整报告](evidence/QUALIFICATION_V1_RESULTS_ZH.md)、[原始证据包](evidence/local_cpu_fallback_v1.tar.gz)。

| 子任务 | 实际结果 | 可主张范围 |
| --- | --- | --- |
| 完整状态 18 参数直接辨识 | 3/3；最大参数误差 5.518e−14，heldout 误差至多 3.331e−16 | 无噪声、已知物理参数和完整轨迹 |
| 因果传播与断连／恒定边界负控 | 3/3 | 双细胞实际边界通信生效 |
| 三参数事件监督 BP | 3/3 | 学 W10 与接收者 Call/Risk |
| 五参数联合事件监督 BP | **1/3** | 再学发送者 H00/H01，尚不稳定 |

BP 两臂均使用 4 条 24 步训练轨迹与 3 条 40 步 heldout，已知完整初态、输入及其余物理参数。门要求训练和 heldout 的归一化平方 loss 均下降至少 1000 倍，初始梯度误差不超过 2e−8。该 loss 的分母是 \(2NT(0.02)^2\)，不能标成原始 MSE。

五参数臂 seed1301 最终训练／heldout loss 为 1.478382e−4／1.497398e−4；seed1303 为 1.736358e−4／1.800771e−4，均失败。seed1302 达到约 1e−13，通过科学门。前两个 optimizer 返回 success，后一个因达到 80 次迭代上限 success=false；所以优化器状态与科学结论必须分开。

对失败最终点的独立诊断没有重新优化：中心差分与梯度最大误差约 1.3e−12，但投影梯度仍约 1.6e−4 至 1.9e−4，且存在可行下降方向。停止原因是 L-BFGS-B 的函数相对变化阈值，H00 位于下界；证据支持“梯度正确但提前停滞”，不支持已到全局最优或结构不可辨识。[诊断原记录](evidence/joint_failure_diagnostics_v1.json)。

实际科学主程序耗时 **102.7935 秒**；含源码提取、冻结回归、进程启动等的本地 fallback 控制器为 **110.5657 秒**。失败诊断另耗 9.5738 秒。成本保留所有优化评估与验证；这只是共享本地 CPU 的有限机制实验。

### 联合训练协议 v2：失败诊断后的新冻结资格

双起点源码及控制器先推送到 `4d1357caf61c1fe76edddded5a1fbf28d9bf5111`，之后才执行新种子 2301–2303。每个种子均从 W10=−0.5、+0.5 两个预先声明的起点运行，另外四个初值、物理模型和每次 80 迭代上限保持一致；只按最终训练 loss 选解。已暴露的 seed1301 只用于开发，不计作新资格。

16 项冻结回归通过，三个新种子选择后 **3/3 通过**。全部六次尝试及其完整成本均保存；负起点本身 2/3 通过，正起点 3/3 通过，选择均为正起点。2301 的负起点失败原样保留，2303 的负起点达到迭代上限而满足 loss 门，仍不称为优化器收敛。

| 新资格 seed | 选中最终训练 loss | 选中最终 heldout loss | 两个起点完整时间 |
| --- | ---: | ---: | ---: |
| 2301 | 2.3712e−15 | 6.2934e−15 | 48.5002 s |
| 2302 | 3.2849e−16 | 4.0001e−16 | 40.6568 s |
| 2303 | 4.7657e−16 | 7.7261e−16 | 61.6968 s |

六次尝试总计 150.8538 秒，科学程序完整时间 151.0765 秒，含来源准备、回归、进程启动、核验和打包的控制器完整时间 166.2764 秒。这些成本包含未选中的起点，不能只报正起点的时间；没有据此宣称训练加速。数据是无噪声且与模型完全匹配的合成轨迹，因此此结果支持本协议下的跨边界联合训练，不证明所有随机初始化、全局收敛或真实任务优势。v1 原始失败仍保持原哈希。

[新资格完整结果与成本](evidence/JOINT_MULTISTART_V2_RESULTS_ZH.md)、[全部六次原始尝试](evidence/local_joint_multistart_qualification_v2.tar.gz)、[执行来源](evidence/JOINT_MULTISTART_V2_EXECUTION_RECEIPT.json)。

独立审阅直接读取全部六组 NPZ，重算初末训练／heldout loss、训练集选解、同数据条件与门槛，并逐字节核对冻结提交的 10 个恢复文件及归档的 39 个原始文件。354/354 项完整性与算术核验通过；这不是新增 354 次训练。所有 loss 与原记录的最大差异为 4.17e−17，原 v1 失败包也保持不变。[独立原始数据复核](evidence/INDEPENDENT_MULTISTART_V2_REVIEW_ZH.md)。

### Colab 与实际计算归属

优先请求的 Colab runtime 分配成功后，在绑定／kernel 提交前失败。官方最终状态为 `CLEANED_NOT_EXECUTED`、`phase=released`、`never_dispatched=true`、`kernel_submit_attempts=0`、`resource_released=true`。该请求没有科学结果；本节 v1/v2 训练资格均来自 **local CPU fallback**。后续 Lambert 的 120 点小型开发核对单独通过 `hepta_runtime_rog_cpu` 执行一次，没有重新分配 Colab/Kaggle 资源。没有把云资源分配、等待或清理写成有效训练时间。[脱敏生命周期证据](evidence/CLOUD_FINAL_REDACTED.json)。

## 7. HAR 继承结果与 SNN／Transformer 比较

主线覆盖以外，研究基线保留了一个三种子 HAR 解析特征基准。本轮独立重算其均值与配对差值，32 项算术检查通过，未重训、重测 GPU 或重跑原始 bootstrap。该模型读取完整 128×9 窗口，预测参数并计算解析观测量，再用归一化与线性 head；它**没有执行本轮完整因果边界密度网络**。[审核说明](audit/HAR_SUMMARY_REVIEW_ZH.md)、[算术复核 JSON](audit/INDEPENDENT_SUMMARY_REVIEW.json)。

| 方法 | 平均 macro-F1 | 完整方法平均秒数 |
| --- | ---: | ---: |
| 解析 HCSN | 0.884891 | 11.258851 |
| GELU | 0.893783 | 5.017637 |
| LIF | 0.873960 | 10.439971 |
| Transformer | 0.873030 | 24.712839 |
| 冻结 HCSN 加 ridge | 0.664799 | 0.779234 |

HCSN 减去 GELU、LIF、Transformer 的 macro-F1 差值分别为 −0.889、+1.093、+1.186 个百分点；保存的描述性 95% 区间分别为 [−2.170,+0.149]、[−0.095,+2.446]、[−2.261,+5.449]，均跨零。区间按九名测试受试者成组 bootstrap，以三份固定训练种子为条件，不代表重新训练的种子不确定性。HCSN 耗时是 GELU 的约 2.24 倍；冻结特征加 ridge 虽快，却低 22.009 个百分点，不能称为同质量 BP 替代。

![继承 HAR 均值、完整方法耗时与描述性配对区间](figures/inherited_har_accuracy_cost.png)

HCSN 值得研究的潜在收益是显式不应期、可解释事件目标、连续边界消息和可控制的局部状态；对应代价包括每 cell 的活动密度／队列存储、时间步推进、刚性与 CFL、指数及求根成本。边界通信减少的是跨 cell 信息接口，不能自动消除本地计算。连续浮点流也不会自动获得稀疏硬件脉冲的能耗优势。

“能 BP”已经不足以构成对 SNN 的优势：2025 年 [EventProp 扩展](https://www.nature.com/articles/s41467-025-65394-8)研究多脉冲、递归网络的权重与延迟精确梯度；[SpikingLM，ICML 2026](https://proceedings.mlr.press/v306/liang26ae.html)处理深层脉冲语言模型的梯度与 token 竞争。比较需覆盖现代方法和相近调参预算。要判断 encoder 或全模态基础模型价值，还需真实任务、流式与长上下文、跨模态对齐、质量相同时的端到端时间／内存／能耗，而不能从局部逼近定理外推。

## 8. 最新权重编辑与 Weight-Space Programming 的适用位置

截至本报告日期，WSP 是值得接入的研究方向，但没有证据表明 HCSN 可以借此免去通用表征训练。需要区分局部事实编辑、量化无反传优化、训练过的权重生成器，以及大模型调用工具直接编程权重。

| 一手来源与状态 | 已支持的技术范围 | 对 Hepta 的合理用途 |
| --- | --- | --- |
| [AlphaEdit，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html) | 将知识编辑扰动投影到保留知识的零空间 | 借鉴受保护的局部连接编辑；保护条件需在本模型重证 |
| [MobiEdit，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/2b35d186908df6fa14a51ba1cae9dc4e-Abstract-Conference.html) | 量化前向梯度估计与设备端编辑 | 减少 BP 资源需求，仍有迭代、查询与估计成本 |
| [Program-as-Weights，NeurIPS 2026](https://arxiv.org/abs/2607.02512)；[作者研究页](https://programasweights.com/research/) | 已训练的 4B 编译器产生 0.6B 冻结解释器用的适配器 | 可研究编译局部 Hepta 参数；不能忽略编译器与基座训练 |
| [Sparks，2026-11-02 作者研究文章](https://rikiyat.github.io/blog/weight-space-programming/) | 大模型阅读、修复和编写若干网络权重的示范 | 生成候选、解释小网络和局部故障修复 |
| [WeightCode，11 月 19 日预印本、26 日修订](https://arxiv.org/abs/2611.25476) | 程序读取既有网络并安装可复用计算能力 | 借鉴有测试与保留约束的权重程序；不是从零大模型训练证明 |
| [开放模型 WSP 评估，12 月 16 日预印本](https://arxiv.org/abs/2612.27474) | 评估 14 个 30B–550B 模型，没有模型在所有任务均强；工具与推理预算有影响 | 将工具、token、候选淘汰和验证都计入成本 |

Hepta 更直接的优势候选是：已有解析反演使某些权重程序具有可检查的输入条件、拒绝条件与确定结果。可先直接识别可观测子块，再编辑或梯度优化难以观测的部分。即使某次编辑不调用反向传播，仍应计入教师调用、生成轨迹、搜索、全部候选验证和保留测试，按同一目标质量比较总成本。

## 9. HIA 当前能做什么

本轮读取了实际安装的 HIA manifest 与 backend／target／compiler profile，而非只按源码目录推断能力。它提供冻结 workload、目标、成本策略与工件身份，显式候选、约束核验、lowering、编码检查、可准入的独立 native refinement，以及完整 workload 的基线／候选比较和带 receipt 的采用流程。[脱敏 live profile 记录](HIA_CAPABILITIES_20261219.json)。

但被观察到的安装目标是 Linux x86-64，外部 ABI 为 **integer/bool scalar**，最多一个 scalar/unit 返回值；列出的 opcode 没有 Float、指数、张量或 GPU 后端，`self_hosted=false`，也未证明 universal backend refinement 或隐式优化获利。不能把这个 profile 宣称为已经能编译并加速 HCSN 浮点密度核，更不能把“支持流程”写成已取得性能收益。

近期可让 HIA 管理合法参数与结构约束、权重程序身份、候选成本和支持子程序的验证；真正接入神经数值核还需浮点或经过量化误差验证的定点实现、对外批量状态／张量 ABI、向量化及目标设备能力、相应语义与数值误差契约和实际 workload 测量。现有 buffer 操作是可用基础，但本轮没有新增 HIA 数值资格。现有 Rust CPU 推理不因存在 HIA 目录就自动变为 HIA 编译执行。未知外部成本必须保留为未知，不能填零。

## 10. 已完成与剩余 blocker

| 问题 | 当前状态 | 闭合所需证据 |
| --- | --- | --- |
| 主线全量读取、身份与研究进度对齐 | 已完成限定范围的清点／语义核对 | 保持提交与原始记录可追溯 |
| 通用双细胞实现的边界通信旁路 | strict wrapper 已闭合 | 更大网络保持 owner、JVP/VJP 与编辑约束 |
| 有限构造的表示与因果性 | 证明及 969 项核对完成 | 任意宽度实现、条件数和真实任务验证 |
| 完整状态与 stationary 边界直接识别 | 在声明条件下完成 | 带噪、隐状态及任务标签条件仍待解 |
| 保留约束的边界权重编辑 | 解析候选、逐行 mask 与 6 项开发测试完成 | 目标获取、带噪观测、未见输入及动态轨迹保留仍须解决 |
| 输入驱动的真实单元 QVI 边界 | 隐式层与慢变次优界完成 | 一般快速反馈的联合非平稳 QVI 未求解 |
| 五参数事件监督联合训练 | v1 为 1/3；改进 v2 在新种子上 3/3，有限资格门通过 | 保留两版原始结果；更广泛稳定性、噪声和规模仍须检验 |
| 连续概率流与 BP 的对应 | 有限离散 VJP 已有 | 联合密度适定性、边界／reset 源伴随及网格梯度极限 |
| QVI 极端参数的浮点数值域 | 常规测试通过；120 点开发核对保留 NaN、拒绝与超描述容限结果 | 稳定参数坐标、特殊函数准入与整体舍入误差控制 |
| 全模态质量与训练优势 | 未证明 | 合格现代基线、同等质量全成本、规模与泛化实验 |
| HIA 与产品 worker | 有实际受限 profile、独立 CPU 路径 | 数值 backend、worker 执行、身份／资格／发布链整体验收 |

尤其是 c 由个体随机状态驱动时，跨 cell 的联合相关性不能由独立边缘均值自动闭合。连续边界 C¹ 也不保证单条 Brownian 首达／重置路径处处可微；当前离散概率流 VJP 必须经过期望目标与数值收敛论证才能成为连续控制梯度的依据。理论条件、实现行为、资格实验和产品发布应保持同一语义。

本报告对应的图由 [`plot_results.py`](plot_results.py) 使用实际 API 与原审核 JSON 生成，来源哈希和运行版本见 [图像清单](figures/manifest.json)。后续更新应新增证据并更新状态，保留本次失败、执行归属与成本记录。

## 执行与复核记录

本轮采用已存在的仓库研究分支保存源码和报告。开发期的 seed344、345、暴露后的 seed1301 以及选解测试原件保存在 [开发原件包](evidence/development_originals_20261219.tar.gz) 与 [逐文件身份清单](evidence/DEVELOPMENT_ORIGINALS_IDENTITY.json)，不计作新的资格样本。主线清点快照与继承研究提交分别固定；本轮新增为 Python 研究代码及文档，没有修改 Rust 产品代码。尝试仓库要求的 `just fmt` 时环境返回 `just: command not found`，因此没有把 Rust 格式门或完整 Rust CI 记为通过。

## 2026-12-21 增量：噪声、原文公式与产品语义

新增 [数学与研究范围](THEORY_AND_SCOPE_20261221_ZH.md) 重新核对 He–Xiong 固定边界首达解、债务/股权归一化、reset 与原违约终止的区别，并给出噪声逆的局部协方差、独立 GLS、完整轨迹 Fisher 信息及筛选偏差推导。27 个金融基元与独立积分核对已记录，但不把有限核对称为模型全域证明。

新增 [仓库进度复核](REPOSITORY_AUDIT_20261221_ZH.md) 固定主干 `7e6060e2290d126527565933ba74a50836990ed0`，清点 12,636 个 blobs、复用 12,577 个历史同身份记录并读取 59 个新增/修改对象。主干新增授权 Q24 Reader → Cell 日志的库级链路，不等于研究三细胞解析 QVI 或 HIA 数值模型已接入产品。

噪声开发协议源码先发布于 `853985d53f963a872dae407de49bf8910e3e9ab6`。seed6201 的开发结果表明：无噪声直接辨识成功，但三个正噪声水平的短前缀/GLS 都未达到预设同质量门，而完整轨迹 BP 达到。这些失败必须与后续前向灵敏度修复及未见种子结果一并保留。历史无噪声约 15× 的结果不能外推为有噪声、全模态或全模型训练加速。
