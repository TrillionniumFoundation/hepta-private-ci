# HCSN 独立审计与继续实现：从展期风险到连续自由边界网络

日期：2026-12-25，America/New_York。

**可以建立可训练的连续自由边界网络。** 最新研究分支已包含共享最优停止界的股权与放弃权、连续群体通量、重复 reset、报价反演、解析信用分配和受保护编辑。现有证据支持时序编码器和有结构的局部更新；尚未建立取代全模态大模型预训练的证据。本轮已执行数值域扩展、原生记录重放、概率约束编辑、128次共同压力拟合、48次压力刷新拟合、真实SHD的972次固定特征编辑、新HIA整数检查器，以及真正固定边界首达的停止路径EM。质量改进与负结果同时保留，没有将局部正确性当成全模态或生产系统全部闭合。

## 1. 审计覆盖与真实集成

[COVERAGE.json](COVERAGE.json)记录全仓路径和远端 heads 的固定快照。主干固定为 `c85ff8b89a7111f5deb37e0c42434ab78dac2026`；继续实现基线为 `59031e4f17081770275c27619b8ca7d8d5ef52ab`。

本次盘点：主干18,326项，研究基线18,716项，远端5,923个分支，其中名称含HCSN的249个。主干codex-rs有10,423项、research有4,943项、tools有1,193项。计数是元数据覆盖；逐项源代码、数学与执行审阅聚焦HCSN相关家族、真实消费者和复现链，不等于逐行复算全部历史分支。

| 研究线 | 固定提交 |
|---|---|
| paired-renewal | 59031e4f17081770275c27619b8ca7d8d5ef52ab |
| hx-encoder | 112f915f670bee4b1bb50156531bdcd006b264ee |
| erlang-flow | 12ef25af15e40b53b44b277e61d799f670127b4a |

| 主干路径 | 实际职责 |
|---|---|
| [codex-rs/hepta-neuron/src/hcsn_pen_phase.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs) | HCSNPD01；24 cells、8×2原始坐标、10 logits，每次从零状态推理 |
| [codex-rs/hepta-agentd/src/hcsn_pen_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-agentd/src/hcsn_pen_model.rs) | 通过既有artifact owner和Replay grant只读加载，输出有界数值建议 |
| [codex-rs/hepta-neuron/src/hcsn_qvi.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-neuron/src/hcsn_qvi.rs) | HCSNQ001；166参数、8 cells、40 active和8 age；独立研究CPU推理 |
| [codex-rs/hepta-automation/src/hcsn_taskflow.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-automation/src/hcsn_taskflow.rs) | 已授权training.start/cancel的持久任务编排与恢复查询 |
| [codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs) | 将worker结果绑定到候选发布接口；身份一致性不等于梯度正确或NDU收益 |
| [codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs) | 7特征ridge只读读出 |

最新paired/strip模型仍需自己的family ABI、登记描述、消费者、状态迁移和冷恢复验证。旧HCSNPD01或QVI接口不能自动证明新模型已接入整个cell-agent系统。

主干 prepare_hcsn_publication_v1 实际只接受 TaskLossBackpropagation，并要求正训练步数和梯度记录。EM及直接编辑需要新的版本化规则和对应消费者，不能伪造BP记录通过旧入口。

## 2. 原论文与神经元新增假设

Zhiguo He and Wei Xiong, “Rollover Risk and Credit Risk,” Journal of Finance 67(2),391–430(2012)，DOI 10.1111/j.1540-6261.2012.01721.x。[作者刊出版PDF](https://www.princeton.edu/~wxiong/papers/rollover.pdf)。

风险中性资产过程为
\[
dV_t=(r-\delta)V_tdt+\sigma V_tdW_t.
\]
债务价格与股权满足
\[
\partial_\tau d=\mathcal Ld-(r+\xi k)d+c,\qquad V>b,\quad 0<\tau\le m,
\]
\[
d(b,\tau)=\alpha b/m,\qquad d(V,0)=P/m\quad(V>b),\qquad c=C/m,
\]
\[
\mathcal L=(r-\delta)V\partial_V+\tfrac12\sigma^2V^2\partial_{VV}.
\]
\[
rE=\mathcal LE+\delta V-(1-\pi)C+d(V,m)-P/m,\qquad E(b)=E_V(b)=0.
\]
这是内生最优停止界；神经元的复位、年龄、连接与再生须另外定义。

### 原始风险不自动成为光滑Put

首达概率和折现首达在界上通常有非零导数。不能向停止区延拓为常数，再强制权益式零斜率。Smooth pasting要求价值导数与立即行权收益导数一致；变化的收益允许非零粘贴斜率。

下式针对OPTION_ZH定义的固定合同族与参数区间：债价表和合同冻结，不随股东改变停止策略而重新定价；界下另行加入按即时回收额持续融资的现金流。令U为该全空间现金流的无限期折现值，并满足文档中的可积性、横截条件和停止区负现金流条件。允许永不行权并取零收益时，该构造的放弃权满足
\[
P_{\rm abandon}(x)=E(x)-U(x)
=\sup_{\vartheta\in\mathcal T\cup\{\infty\}}
\mathbb E_x[e^{-r\vartheta}(-U(X_\vartheta))^+].
\]
这是新增合同扩展下的最优停止价值，不是原论文直接定价的第二个证券，也不是一般违约概率。
在x=log(V/b)>0时P=p_b exp(-γx)，停止区P=-U；共同边界上P(0)=p_b，P_x(0)=-γp_b。权益与零收益相切，放弃权与变化的收益相切。
[完整新增现金流与证明](../../tools/hcsn/paired_renewal_20261225/active/OPTION_ZH.md)已在本轮基线中存在，不能重复计作本轮首创。

### 连续放电与BP的对象

取A=E/b、Π=P/p_b、H=Π-A，并令
\[
v=\frac{(H_+)^2}{1+(H_+)^2}.
\]
股权抑制相位前进，放弃权促进。金融停止点x=0、静息点H=0、个体reset事件是三个不同对象。对年龄或相位群体积分，输出一个时间段内的期望越界通量；可反传的是该连续群体量。个体仍可越界并复位，无需给单个硬事件虚构普通导数。

固定合同的单独b(θ)不含逐样本状态信息，需传安全边际、动态报价或可恢复通量。资产距离与合同压力是两个独立状态时，需要两条独立消息或额外已知条件；两个同一标量的函数不会自动产生二维可辨识性。

冻结时刻的金融解可作神经算子。加入反馈和移动边界后须核对动态模型。仓库已有群体守恒、移动坐标、renewal和伴随敏感性理论；应核对其条件和实现，不能概括说整个项目尚无连续梯度理论。

## 3. 本轮新执行：数值与原生记录

### 零流动性原生profile

[实现与重放](../../tools/hcsn/liquidity_limit_20261225/README.md)。

旧稳定内核已处理可去奇点，但准入区间从liquidity=.002起。新独立构建只把下界扩至0，其余profile、五个输出、十个导数坐标保持；四份frozen源码身份固定，历史实现不变。

| 检查 | 新执行结果 |
|---|---:|
| 值测试 | 1,080 |
| 完整十坐标Jacobian | 59组 |
| 独立oracle | 100位十进制 |
| 最大混合值误差 | 2.36e-14 |
| 最大混合Jacobian误差 | 6.23e-14 |
| 旧域重叠 | 15例完全一致 |
| 独立无摩擦企业价值恒等式 | 3例通过 |
| 全部检查与保存输出重放 | 各13/13通过 |

原文直接f64商式在liquidity=1e-12时的边界绝对误差约4.14e-4，稳定原生结果约1.16e-14。R22本来使用稳定积分；本轮修复的是profile拒绝零点，没有将直接商式缺陷归给它。

原生导数固定x=log(V/b)。上游若固定V，必须补链式法则
\[
Y_\theta|_V=Y_\theta|_x-Y_xb_\theta/b.
\]
风险通道的Y_x在边界非零，遗漏这项会改变训练梯度。

### HIA公开记录的独立successor

[公开绑定与验证](../../tools/hcsn/public_binding_20261225/README.md)。

旧绑定指向脱敏前构建记录，无法通过当前公开文件的摘要检查。新successor固定公开receipt、前驱和原native image，不冒用旧issuer artifact ID。实际加载原生库并调用28,672次，整数、区间、浮点误差检查失败数均为0。20项来源/输入情形中，19项非法情形被拒绝，1项合法公开来源被接受。历史绑定保留并继续拒绝脱敏文件。这是证据修复与独立重放，不是新模型部署。

## 4. 本轮新实现与实际训练对照

### 4.1 受保护 minimax 编辑

[守恒编辑及证明](../../tools/hcsn/conserved_write_20261225/README.md)；
[完整概率几何](../../tools/hcsn/probability_write_20261225/README.md)。

固定特征X、保护键M、未知残差目标集合C及λ>0，定义
\[
J(\Delta,T)=2\langle T,X\Delta\rangle-\|X\Delta\|_F^2-\lambda\|\Delta\|_F^2,\quad M\Delta=0.
\]
设P为保护零空间正交投影，G=XPXᵀ，L=PXᵀ(G+λI)⁻¹，H=XL。任意非空紧凸目标集合满足
\[
\max_{M\Delta=0}\min_{T\in C}J(\Delta,T)
=\min_{T\in C}\langle T,HT\rangle,\qquad \Delta^*=LT^*.
\]
保证针对正则化平方损失；分类准确率、旧分布保持和全局NDU另测。

Guard补上有限性、保护基正交性、dtype/device、输入快照、保护漂移和默认收敛检查，回退零写入后重算实际gap。ConservedGuard增加正确残差行和。原Torch兼容性失败保留；修复后36个独立几何例、18个minimax例及16个legacy对照通过，legacy合法路径逐项零差异。

paired坐标为a=(p_A+p_B)/√2、d=(p_A-p_B)/√2。绝对目标满足Σa=1/√2与a_j≥|d_j|；残差约束作用于base+T。新增完整几何投影/线性oracle为O(k log k)；54个活动面例、16个十对LP/KKT及9个三方编辑例通过。巨大冗余区间不能放宽概率容差；严重消去明确拒绝。

### 4.2 目标合法不保证输出合法

在原始C类输出坐标中，令
\[
u=\mathbf1_C/\sqrt C,\qquad
t=(\mathbf1_N-base\,\mathbf1_C)/\sqrt C.
\]
若在paired坐标计算，应同时对u作相同正交变换。相同特征、保护和正则下，sum/full公共更新均为Lt；full相对sum的保证增益来自类别对比方向。两类解析(.4,.4)写入只是公共偏移，不改变argmax。

任意可行T满足Tu=t后，步长为1的ridge写入 \(\Delta=LT\) 的支持行和为
\[
(base+XLT)\mathbf1_C=\mathbf1_N-\sqrt C(I-H)t.
\]
I−H=λ(G+λI)⁻¹正定。因此λ>0且t≠0时，不能让所有支持行同时归一化；误差范数至少为
\[
\frac{\sqrt C\,\lambda}{\lambda+\|G\|_2}\|t\|_2.
\]
更窄目标集合不能解除该限制。精确输出约束会改变优化问题，并可能与旧分数保护冲突。

### 4.3 真实 SHD 的972次编辑

从官方数据重建16×70累计事件时钟，8156/2264样本、82,625,050事件；六数组摘要与固定基线一致。该累计事件时钟使用完整录音，本实验不代表在线因果编码器。27个支持/查询组的身份及原混合读出命中数逐一匹配。同X、W0、区间、λ、保护和停止准则下比较box、sum、full：27组×6编码×2保护×3方法，972次编辑全部收敛。

12-bit物理报价的query命中：

| 保护条件 | box | sum | full | full相对box |
|---|---:|---:|---:|---:|
| 无保护 | 20845 | 20855 | 21041 | +196，+0.819个百分点 |
| 160锚点 | 19070 | 19075 | 19518 | +448，+1.873个百分点 |

每行分母23922是重复query暴露，不是23922个独立样本。窄direct区间基本持平；16-bit物理报价无保护时full比box少3。12-bit direct的21175/19727命中仍高于物理报价full，不能宣称报价编码整体胜出。

full目标概率约束误差≤4.45e-16，实际输出仍有明显概率违例。线性分数可作为logits，但不能直接称为概率；本轮没有加softmax掩盖这一差异。保护锚点分数漂移≤5.33e-15，也不保证全旧分布不退化：12-bit物理报价无保护full旧集合命中19609，低于box19806及旧模型19719；有保护full20699低于box20719。

324次每种方法累计求解时间：box1.314秒、sum28.196秒、full39.758秒。更强保证存在局部质量收益，同时增加成本。教师、准备、保护基和缓存成本另列；首次外层时限造成的部分执行保留，不并入正式面板。见[真实协议](../../tools/hcsn/conserved_write_20261225/REAL_PROTOCOL_ZH.md)、[完整结果](../../tools/hcsn/conserved_write_20261225/REAL_RESULTS_ZH.md)和[原始汇总](../../tools/hcsn/conserved_write_20261225/evidence/real_summary.json)。

### 4.4 相关压力：128次拟合

[完整结果](../../tools/hcsn/correlated_credit_20261225/RESULTS_ZH.md)。

T_j=X_jw+κZ+τε_j修正终点写入的条件独立假设。在两步零输入、候选符号序列(d_0,d_1,d_2)=(-1,+1,-1)、观察Y=+1时，
\[
P(Y=+1)=\tfrac14-\frac{\arcsin\rho}{2\pi}.
\]
因而ρ=.75时概率约为.115027；忽略相关性则得到.25。共同压力条件化后积分，可用最终监督计算解析score和EM充分统计。

4种子×2相关度×2样本量×8方法全部完成。ρ=.75、n=1024，独立L-BFGS测试NLL .470652，已知压力 .444011，联合估计 .443600。解析与自动微分用同一优化器，选参最大差3.94e-15。在八个同模型条件下，先对相同种子计算“自动微分完整时间/解析完整时间”，再取四种子中位数；中位数范围为1.034–1.405。相同口径下，EM的时间比AD/EM中位数均小于1，即EM完整运行更慢。

已知压力模型有额外信息，不能解释成优化器优势。n=256全部未达门槛；ρ=.75、n=1024的联合模型有3/4初值已达标，首次达标时间不能宣称更新加速。完整结果保留这一审计及550秒超时后的同源码补齐。

### 4.5 可更新压力：48次拟合

[推导](../../tools/hcsn/renewing_credit_20261225/PROOF_ZH.md)和[完整结果](../../tools/hcsn/renewing_credit_20261225/RESULTS_ZH.md)。

转移Pα=αI+(1−α)1πᵀ对应α=exp(−νΔt)的连续时间刷新过程。有限非负刷新率对应0<α≤1；α=0是完全独立刷新的极限情形。两匹配状态递推终点证据；后验矩和缓存Cholesky给出w、非负κ的M步及α更新。在上一节相同的两步零输入、指定符号设计下，只识别α·arcsin(ρ)；可执行估计不等于普遍可识别。

| 真实α | 静态EM NLL | 动态EM NLL | 解析/自动微分L-BFGS NLL |
|---|---:|---:|---:|
| 0 | .454282 | .452762 | .429178 |
| .5 | .464037 | .466484 | .438155 |
| .9 | .463605 | .472708 | .439816 |

动态EM的12个面板全部未达预声明门槛，两种L-BFGS全部达标，无初值达标。解析/自动微分选参最大差8.97e-14；三种真实α条件下，四种子成对时间比中位数AD/解析为.946–.958，本面板自动微分略快；EM更慢。监控改为forward-only；不同模型的时间比不能混合。

384条全隐路径、12个解析概率、有限差分、静态/独立极限和六个Torch梯度点通过。EM单调性针对固定正权GH模型，连续高斯积分只提供拟合点诊断。当前emission为高斯分数阈值Φ，不是连续窗口首次越界概率；下一节给出独立首达模型及实际核验。

### 4.6 真正的固定边界首达：停止路径 EM

[模型与实际验收](../../tools/hcsn/first_passage_credit_20261225/README.md)；
[完整推导](../../tools/hcsn/first_passage_credit_20261225/PROOF_ZH.md)。

前两组实验的 Gaussian-score emission 不能替代窗内首达概率。本轮另建
\[
dU_t=\nu\,dt+\sigma dW_t,\quad U_0=x>0,\quad \nu_{ij}=\varphi_{ij}^{\mathsf T}w,
\]
固定特征列向量为 \(\varphi_{ij}\in\mathbb R^d\)，吸收边界为0，窗口为 \(\tau\)。令 \(H=\inf\{t:U_t=0\}\)、\(S=\min(H,\tau)\)、\(\Delta=U_S-x\)。这里 \(p_\nu(S,\Delta,D)\) 表示潜在停止时间、停止位移与hit/survival分支的完整密度，不是积分后的Bernoulli首达概率。固定距离、扩散、窗口和特征时，
\[
\log p_\nu(S,\Delta,D)
=C(S,\Delta,D;x,\sigma,\tau)+\nu\Delta/\sigma^2-\nu^2S/(2\sigma^2),
\]
其中C与drift权重无关。hit-time密度和survival的killed endpoint密度具有相同二次结构。
因此，利用最后符号监督的前后向后验矩，可解
\[
A_w=\lambda I+\sum_{i,j}\frac{\mathbb E[S_{ij}\mid Y]}{\sigma_{ij}^2}\varphi_{ij}\varphi_{ij}^{\mathsf T},\qquad
r_w=\sum_{i,j}\frac{\mathbb E[\Delta_{ij}\mid Y]}{\sigma_{ij}^2}\varphi_{ij},
\qquad w^+=A_w^{-1}r_w.
\]
这是停止路径结构带来的线性 M 步，而非用未知触边时间或生成权重作教师。每个窗口独立重启膜距离，只有存储符号跨窗口保留。

实现以 erfcx 的 Mills 比和正的除差稳定计算 hit/survival 概率及充分矩，显式处理零漂移连续极限。121个高精度参数点中，hit与survival概率最大相对误差分别1.80e-14、1.63e-14；hit条件时长2.52e-14，survival位移最大尺度化误差6.95e-14。12组独立80位密度积分、36条匹配标签历史枚举、不同单位尺度及9个非法/域外拒绝通过。

一个N=24、K=4、d=3的合成例完成20步EM，负对数似然加ridge目标从14.969568降至13.298341，每步下降；三个迭代点的五点有限差分最大尺度化误差3.72e-11。当前修复版整套数学核查在Mac arm64 CPU实际完成，约3.044秒，不是训练性能基准。独立审查另外发现极大有限特征/权重可让最终目标或梯度溢出；现已补上非有限结果拒绝。新增2类输入、3次API回归调用全部显式拒绝；原121点、12积分、36历史和20步EM等正常数值与初始快照逐项一致。修复前8文件及原执行观察保留，当前结果与源码身份单独记录。

当x=σ=τ=1、ν=0，真实首达概率为0.3173105，终点Gaussian tail为0.1586553。已知线性边界速度.5可变换为漂移−.5，其首达概率0.4901383。一般移动边界、可学习边界、持续膜状态和同窗多次放电仍需新的后验核。

当前仅学习drift；\(A_w\)随后验时间矩而变，每步包含 \(O(NKd^2+d^3)\)成本，不能复用一个永久Cholesky，也未证明训练速度优势。限定FP64域为 \(10^{-8}\le z=x/(\sigma\sqrt\tau)\le12\)、\(|u|=|\nu|\sqrt\tau/\sigma\le8\)及文档物理尺度范围；有限网格核验不等于该域所有浮点输入的形式化正确性。小除差分支采用有限13阶展开；精确实数公式与实际近似实现分别陈述。

## 5. 既有任务结果：优势与反例

下表来自固定基线的既有记录，本轮不将其记作新重训。[最新研究总览](../../tools/hcsn/paired_renewal_20261225/active/README.md)链接每项方案、记录和重演入口。

| 任务与条件 | 既有结果 | 含义 |
|---|---|---|
| HAR真实输出报价 | 直接写89.65%，同形BP89.64%；验证90%用时3.46s vs11.58s | 局部达标时间优势；小受试者样本不能证明统计等效 |
| HAR内部反馈 | 直接写87.00%，未过验证门槛 | 上一行不能推广到所有反馈模型 |
| HAR常规编码器 | Transformer91.67% | HCSN未全面领先 |
| SHD累计事件时钟 | HCSN83.19%，LIF82.64%，Transformer82.48% | 物理时钟下名次改变 |
| 初版字节模型，实际T4 | HCSN3.8410 bpb，GRU3.3249 | 首版质量落后 |
| 三龄字节模型，900步 | HCSN3.0109，GRU2.9850，四字节FF2.9225 | 较长训练逆转早期优势 |
| 同中心同斜率曲线 | 放弃权3.0318，双敞口3.0197，sigmoid3.0345 | 新解释和反演条件不等于质量必然提升 |
| 可达中间目标，20/20通过 | 直接逆解5.83ms，速度BP19.05ms | 教师目标成本另计 |
| 语音编辑的160保护行 | 固定行分数保持 | 其他说话人与全旧任务仍需独立评估 |

已有HIA专项记录包含24,401,160个输出字对照，其中9,053,184个实际报价边界，来自特定定点推理程序。本轮28,672次Q30重放是另一项验证，不能加总成端到端训练完成度。

## 6. 与现有研究比较

- EventProp（Wunderlich与Pehle，Scientific Reports 2021）已给某些真实硬阈值SNN提供精确事件梯度。HCSN应比较条件数、可辨识性和实际成本，不能写成首次让SNN使用BP。
- CfC（Hasani等，Nature Machine Intelligence 2022）已有解析近似连续时间网络。HCSN的区别应落在自由边界、双通道、renewal和可逆结构，而非“使用闭式解”本身。
- Mamba（COLM 2024）已有线性时间状态递推。与Transformer比较时也需包含强状态空间模型。
- ROME、AlphaEdit的参数写入可为解析/投影形式，公开代码的目标向量构建仍调用梯度优化。
- EMMET（Findings of EMNLP 2024）统一部分编辑的保持与记忆目标，不构成全模型从零预训练的替代。
- 2026年11月Weight-Space Programming、WeightCode等是近期研究、预印本或作者展示。任务依赖、搜索成本和失败样例应保留。WeightCode的无训练协议排除标签驱动解算器；ridge、EM、minimax不能借该名称宣称零训练。

一手资料：
[EventProp](https://www.nature.com/articles/s41598-021-91786-z)；
[CfC](https://www.nature.com/articles/s42256-022-00556-7)；
[Mamba](https://proceedings.colm.cc/paper_files/paper/2024/hash/12564fe3900e4e2cefb52d4b4ad40625-Abstract-Conference.html)；
[EMMET](https://aclanthology.org/2024.findings-emnlp.903/)；
[ROME目标代码](https://github.com/kmeng01/rome/blob/main/rome/compute_v.py)；
[AlphaEdit目标代码](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py)；
[WSP作者展示](https://rikiyat.github.io/blog/weight-space-programming/)；
[WeightCode预印本](https://arxiv.org/html/2611.25476v2)。

## 7. HIA的作用及实际连接能力

HIA可用于显式状态布局、定点精度、年龄/事件队列、报价查表、参数补丁、原生边界检查及独立实现对照。解析数学提供算子的语义、导数和误差参照；Agent依据目标与硬件选择精度和machine plan，再独立验证和评估候选。

本轮实际连接的Runtime catalog为
`61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`。
direct-linux-x86_64 profile的外部ABI是integer/bool scalar；暴露的直接opcodes没有浮点、exp或erf。它可运行已降低为整数算术的特定HCSN程序，但不能由此推断任意金融闭式、稠密线性代数和整网训练都已原生支持。

该已连接profile报告self_hosted=false、universal_backend_refinement_proved=false。独立verifier覆盖有明确预算的单函数无环unsigned子集，在声明的调用/加载假设下检查返回、终止和建模内存等性质；一般canonical Core到机器码精化未开放。这是该已连接profile的事实，不据此判断所有更新分支的语言能力。

本轮数值测试不等于全语言形式化证明；形式化证明也需要明确外部环境假设。HIA有助于把方法做成可控原生算子，不能替代学习算法和任务效果本身。

### 本轮新HIA程序的实际执行

[Q30 paired概率检查器](../../tools/hcsn/hia_probability_20261225/README.md)在既有release 321daf28ef230a532f0f382469a9f6fc4f4fa249完成VM、直接x86-64机器码和独立整数参照对照。1925个typed输入中834接受、1091拒绝，三方零差异；6个非法codec输入拒绝，最大VM步数315。

61个i64输入→1个u64输出，检查20类绝对目标的区间、非负、总质量和格点。源码A=P+ + P−、D=P+−P−、ΣA=2^30，与浮点正交坐标有明确统一尺度。先限域再算术，最大累加10·2^30<2^34。HIA直接生成object，GNU ld仅链接，无C/Rust/LLVM或外部汇编器回退。

该整数合同的实际执行已完成；浮点报价、QP、整网训练及生产采用尚未覆盖。61个有符号输入和312条操作也超出上述unsigned≤64-op机器精化profile，不能声称全输入机器形式证明。公开派生观察与本地原记录分别标识摘要，保留旧缓存失败历史。

## 8. 后续闭合标准

| 项目 | 可审查完成标准 |
|---|---|
| 定价曲线的独立价值 | 匹配前端、中心/斜率、状态宽度、参数、预算和调参次数，在多个新任务重复 |
| 首达与动态边界 | 固定窗首达已单独验证；可学习边界、持续膜状态、同窗多次reset及双通道反馈须使用相容的后验核与梯度 |
| 隐藏目标与深层信用 | 仅用实际可得监督恢复目标，计入目标构造成本，测试未知结构任务 |
| 全局NDU | 明确效用、环境与代价，独立测ΔNDU；局部平方损失或身份记录不能代替 |
| 长时与跨任务保持 | 给定反馈/reset范围，测长期轨迹、累积编辑、未见群体及分布外输入 |
| 全模态主干 | 原始多模态前端、开放词汇生成和较大规模预训练，同时报告质量与总成本 |
| 新模型生产接口 | versioned family、源码/权重/状态契约、消费者、分段/冷恢复一致性及采用回滚 |
| HIA通用训练 | 相容的算子覆盖、导数、数值域及部署后独立执行证据 |

本轮完成已连接profile的零流动性准入、公开绑定一致性、目标几何实现及所述固定模型的限定域验证，保留质量与速度反例。上表仍是达到原始全模态、NDU和生产目标所需的条件，没有标成全部闭合。

## 9. 执行与复现记录

优先通过HeptaRuntime查询Colab/Kaggle。Colab资格查询曾显示可用，但正式请求在pre-effect准备阶段返回AUTH_KEYRING_LOCKED。原请求账本仍为PLANNED、effects为空，没有实际allocation或kernel结果。未解锁或替换账号；相同冻结payload转独立CPU环境执行。报告按真实执行设备计数，不把readiness视为云端成功。原broker私有响应不入公开仓。

仓库根AGENTS要求的just fmt已执行。该格式化器不负责tools/hcsn内的Python；数值和接口验证以模块实际执行为准。JSON构建记录使用BUILD_RECEIPT.json，避免仓库将BUILD.*误路由到Bazel/Starlark格式化器。

本轮GitHub提交使用已连接的GitHub工具，建立独立研究分支并按expected head更新。没有改动主分支、覆盖其他研究分支或自动采用模型。
