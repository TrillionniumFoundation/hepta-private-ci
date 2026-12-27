# 固定共享文本头的真实硬输出首轮方案

## 1. 要解决的缺口与证据边界

原 G 首跑的模型/codec/评分都已返回，但归档读取器失败；G 仍为 FAILED。独立只读作业 `1a2b574323e-d253-38b30` 完整验证其原件。新消费 C 与有限 oracle 的成功不会把 G 改判为成功，也不会把原连续叶夹具改称硬质量。这里复用的是已认证的真实条件状态、读出、事件律和实际四模态硬评分。

已保存两行 text 质量为 3/5、9/14，各21路径不改善。保持 text 不变，即使另外三模态完美，原静态 joint 质量最多增加约 .00405330472、.00580199329，低于一层 continuation 的 .009；相对 static15 的一层动态费用差为19/2000。上述只是已曝光训练行上的必要条件，不预测新文本拟合结果。其 exact Fraction 原件在 `SAVED_TEXT_BOTTLENECK_BOUNDS.json`；原数据与来源在 `SOURCE_PINS.json`。

本方案只改原共享文本头参数，不增添 context-specific 头或运行时标签表；其余控制参数、792初值参数、3144读出参数、input、kernel、driver及ψ代码全部冻结。第一轮只使用原训练8/9，没有 eval、重新抽样或新目标分布。

## 2. 完整合法文本的离散提案

对第 i 行，n 是 observed bytes 的长度；原 input-only missing mask 决定每个字节位置的允许集 A_j。可见位置是原字节 singleton，缺失位置是ASCII33…126。目标 Y 仅来自原 G 已合法释放的训练目标 capture，长度 m 可与 n 不同。推理函数从不接受 Y、DP表或期望输出字节。

定义 D(j,k) 为前 j 个合法生成字节与目标前 k 个字节的最小 byte-Levenshtein。边界 D(j,0)=j，D(0,k)=k，并有

$$D(j,k)=\min\{D(j-1,k)+1,\ D(j,k-1)+1,\ D(j-1,k-1)+1[Y_{k-1}\notin A_{j-1}]\}.$$

证明：编辑网格的最后边必是删除、插入或对角；逐位允许集相互独立，最后对角边可从 A 中选择匹配字节时成本0，否则1。这给出覆盖全部合法固定长度输出的动态规划。反向追踪使用事前固定的对角、删除、插入 tie 顺序；不匹配/删除时选择 incumbent 的合法字节。所有中间整行及最终 traceback 先保留再断言。n,m≤63，两行最多8192个表格位置、23814个候选转移、252条 traceback 边。

返回值是离散监督提案和合法文本类的 exact 最优质量。它不是原头梯度、不是实际 codec 返回，也不是共享参数已实现的证明。联合编辑避免把只能通过多字节联动降低的编辑距离当作单坐标平滑问题；无需声称每个样本存在单坐标平台。

## 3. 同一盒内头如何表示两行提案

对原实际保存的16维读出加bias形成 φ∈R17。主候选的44行来自21个动态节点×2行及相同 owner 的 static×2行。独立强static只有两根行。每个候选各调用一次18变量 LP：

$$\max\gamma,\quad s_i\phi_{ih}^{T}v\ge\gamma,\quad v\in[-4,4]^{17},\quad0\le\gamma\le69,$$

其中 context8 的 s=+1、context9 的 s=−1。HiGHS-ds 的返回只作提案。源码完整保存全部 OptimizeResult mapping 字段，随后以返回F64词的精确有理解释重算全部 margin；不把 solver success 当可行/最优证明。任何非成功、越盒、非有限或非正 margin 都保留 incumbent，绝不重试、换标签或调整门。

在一个 missing 位置：若两行要求不同字符 a/b，则 a 的17词设 v，b设−v，其余92类设0；若同字符或仅一行在此位置 missing，则该字符16权重为0、bias为4，其余类0。原文本非ASCII行及所有不编辑位置逐字保留。正 separator margin 保证真实算术下目标字符严格胜出；它只是充分构造，不是所有有界共享头的必要条件。全44行必须检查，不能只检查根。相同特征、冲突标签是不能严格分离的明确反例。

保存词 margin 不保证所有 BLAS/F32 实现。新 profile 使用已认证原 readout Tape、原 affine/tanh 算术和原 argmax/serialize/decode；完整新 logits、四模态输出及184 payloads都记录。只有实际字节全部实现提案，才通过本轮 construction gate。旧 `heads.forward`、Tree、work和 fixture-only目标入口都不放宽。

## 4. 缓存正当性、目标顺序与强对照

原 core 的 head 返回不反馈至后续 state、actor或kernel。冻结所有非text参数及输入后，沿同一完整条件历史的物理状态、readout、π和innovation law不变。因此可复用经认证的实际控制树，仅重新执行头和硬codec；这是显式离线 head-endpoint API，不是伪造或重封一个新Tree。完整source与原旧owner绑定仍是准入条件。未来部署执行仍须支付完整原路径费用，不能因这次离线复用称推理物理成本为0。

每个新owner的生成只收 owner、原readout Tape、observed packet。DP阶段明确使用已曝光的训练text。评分器在所有46 bundles/184 payloads封口并完整typed读回后才取得原四模态目标capture；这只是重用已合法释放训练数据，0新Bank目标文件读取，不声称训练目标此前未知或构成holdout。

固定主候选生成 dynamic21+static1；独立强static候选另生成static1，共23个N2头、46 bundles。两种候选各只有一次同18变量算法/同参数盒的求解。强static不需要44约束，训练计算可更少；实际费用与耗时分别列明。任何 dynamic 收益必须单独对同owner static及独立强static比较。静态文本质量提升不能冒充动态计算的边际收益。

## 5. exact质量、实际机器目标与实数目标分层

每个新payload使用原 `score_leaf` / `conditional_actual`，joint quality 为 exact Fraction
$$G=\tfrac18\sum_{m=1}^{4}q_m+\tfrac12\min_m q_m.$$
ASCII提案可跨越 min 模态切换，实际评分保留原 min，不使用旧text-bottleneck线性近似代替新评分。

新硬目标入口与旧fixture-only目标函数分开。NDU叶使用本次真实 G，Emit只扣9×原PRICE F64；每次 continuation 对新的子值重新计算 population-law ν/Z和cubic，再在该层扣18×原PRICE F64。根一次扣原base(静态6/动态7)+setup+copy及相同额外root fee。旧M、旧native handle或旧FD线性叶扩展均不进入新头验收。

External CE独立用本次真实 singleton hard moment、原完整物理path logmass和相同root extra；递归action/posterior不是该外部风险后验。原F64logword之和可能不严格归一。本轮同时保留其质量残差，机器目标声明仅限原实现；不把它当exact p/1−p归一实数律或整个生成图的IEEE外包。

Native C0共重新求40个scalar（原base20、新共享候选20）；静态无需C0。同原盒 I=[−7/20,1] 下，每个刚返回law还给出独立有理诊断
$$\min(p_*,q_*)\,(x_+-x_-)^2>2A\,(27/20),$$
其中 p*=原正F64质量的精确归一。它是整盒子值单调的充分条件，不是任何状态可达、IEEE算法或全网络最优证书。

若每个实际新 terminal G≥旧G且费用/完整正权律固定，真实外部CE非降；至少一个支持上的G严格增，则真实CE严格增。这直接来自指数矩的严格单调性，不要求decoder光滑。NDU比较还需要共同盒上的驱动单调、根唯一及所有中间值在共同域；本轮数值whole-box诊断不自动证明这些实数前提的全部外包。

因此源码分别报告：(a) exact hard质量逐叶变化；(b)真实返回F64的externalCE和recursiveNDU；(c)有限研究菜单的机器门；(d)尚未给出的完整实数NDU区间证书。本轮的`research_machine_gate_passed`不能缩写为生产采用或全图严格实数改进。

## 6. 首轮固定矩阵与接受规则

四个小纯门先检验新DP/共享构造，0模型、0LP、0codec：94枚举独立Lev；UTF8目标长于固定输出；已知闭式94类margin；相同特征冲突标签拒绝。随后固定2真实DP、2LP、2候选owner、23 N2头、46 compose、184 serialize、368 decode、46完整score、40native LINEARIZE/cubic。0新encoder、QVI、actor、kernel、VJP、FD、目标源读取或训练循环。返回先保留，失败/不支持不改为收益；普通LP拒绝回退原头仍完成相同硬比较矩阵。

原N2静态为本轮B；不迁移旧N8基线。研究候选须完整来源/盒/实际字节门通过、相应全部terminal exact G非降、机器externalCE≥B，且机器NDU>B_NDU+2^-24。有限菜单按固定序NDU最大、早序tie选择一个报告，自动部署始终false。进一步将 dynamic 胜同owner static及独立强static的净门作为“有用continuation”单独结果。

费用仍是明确的研究契约：static15、dynamic16/34/52、同一个原G extra F64词。它不是新架构的实测硬件价。DP/LP训练成本与在线路径费用分别计账；运行预算固定在 `mth_contract.py`，超时/源码变动/保全失败不自动重跑。两条已曝光训练行上的拟合不能推出自然数据泛化。

## 7. 真梯度与估计的后续接口边界

本轮采用离散DP+有界共享权重构造，没有声称argmax梯度。若未来选定单个 missing byte 的有限随机化叶proposal q=softmax(z/τ)，并真的枚举94次硬score，则 G=Σqg、M=Σqm 的导数为 q(g−G)/τ及q(m−M)/τ。这是该有限随机化proposal目标的真实梯度，不是确定argmax目标，也不自动等于对整树随机NDU取期望后的梯度。G的bar必须来自完整fresh递归C0；外部CE的bar必须来自全context×path指数矩后验，二者不可混用。当前Gaussian antithetic的有限plug-in乘非线性C0/CE只作有偏提案；不能将其改进充当本轮硬验收。
# 补充：匹配比较基准与本构造的动态上限

本补充不改变固定两次 LP、46 个新硬 bundle、40 个 native LINEARIZE、任何门限或费用。`CORE_REVIEW_PACKET_V1.json` 是此前完整原稿；最终包另存逐字差分。

`shared_dynamic` 的逐叶精确质量增量以原 `base_dynamic` 为基准；两个新静态的逐叶增量以原 `base_static` 为基准。相同固定正路径律及相同正 context 权重下，逐叶净收益不降且至少一叶严格升，给出相对这个匹配原模式的严格实数外部 CE 改善。它不自动证明动态胜过静态，更不证明超过 `2^-24` 的实数改善。机器 CE 可行门及机器 NDU 增益门则统一比较原 `base_static`。返回中分别写出两个 reference 字段，避免混读。

若共享构造真正通过实际 head/codec 检查，则同一 context 的全部 21 动态终端和同 owner 静态拥有完全相同的新文本。若原动态各个非文本 modality 的质量分别不高于原静态，且更新未改非文本 payload，那么新动态的每个 modality 质量都不高于新静态。因此单调的 `G=sum(q)/8+min(q)/2` 也逐叶不高于新静态。实现逐一保存这 42 行原/新 modality、文本 payload 一致性、target-law 与精确费用差的检查；不能只由源码意图推断它们成立。

在另行声明的归一化实数事件/动作律、非负 rho/kappa/A 和名义有理 tariff 下，设同一行静态 gross 为 S，且 `S-9/2000>0`。每个 Emit 值不大于 `S-9/2000`。若两 child 值均不大于这个正上界，则它们的归一化均值减非负风险罚不超过上界；`F(y)=(1+rho)y+kappa*y^3` 严格递增且在正上界处不低于该上界，故 C0 的逆根也不超过它，再扣 refine 费用只会降低。动作 CE 不超过最大 action 值。逆深度归纳后，动态根仍不超过 `S-9/2000`；动态 base init 比静态多 `1/2000`，setup/copy 与额外 root fee 相同，故任意这样的递归 NDU 都满足 `NDU_dynamic <= NDU_same_owner_static-1/2000`。此结论并不要求 C0 等于外部 CE。

外部 CE 也逐路径满足同样的 `-1/2000` 上界；若还保留三个动作各至少 `1/16`、depth 2 强停，则每行 `E D>=1/8+1/64=9/64`。对相对于静态的非正质量变化与额外 `1+18D` 单位费用先逐行 Jensen，再用 CE 单调及公共平移，可得 `CE_dynamic <= CE_same_owner_static-113/64000`。无 floor 仍有前一个 `-1/2000` 上界。

这些是条件实数命题，不将保存的普通 F64 log-policy 当作精确归一概率，也不将 PRICE 的机器词或普通 exp/cubic 误差当作名义有理费用。原机器图照常完整求值、保留 log 质量与费用原词；上述新增诊断不会伪造 IEEE 外包。若构造拒绝、文本未全部相同、原/新 modality 或费用前提未通过，则返回 `saved_premises_verified=false`，不输出条件数值上界。

因此这次固定实验验证“共享硬文本头是否改善原硬质量、静态及固定基线”。在上述前提成立时，它在设计上不能突破有用 continuation 的障碍。后续真实动态优势需要路径特异生成改善、新可见信息或确实改变硬输出的资源动作；本实验不增加此类新矩阵。
