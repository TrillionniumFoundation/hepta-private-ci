# 从真实 encoder 到神经媒体生成与根 NDU 更新：目标与接口草案

状态：SOURCE_DESIGN_ONLY；没有新 forward、训练、生成、H 或科学执行。首十二次 worker addcc972aa8efa5e0e042fc5db1e13fa235c9ec8 保持原身份。
本稿不是把四输入 embedding 的维数、cosine 或可重复性升级成生成/控制验收。原十二次只给真实输入、原向量及执行记录。

## 1. 当前确切缺口与下一任务

已实读固定 Transformers 模型 0a3a1b0ddfd79b8945a803484f438647774e7c9a 的 EmbeddingGemma2Model：forward 返回 last_hidden_state 等表示，四模态 feature 接口没有提供已准入的生成 decoder。
runtime 对当前准备/实跑包也确认：没有已准入并实际调用的四模态神经 decoder，没有已经固定且完整验收的自然配对目标；这不是“全库不存在”的声明。
因此不把下一门继续定义成八个标签模板变体的 cosine 比较。主任务应为**有真实配对目标的条件媒体修复/生成**：从冻结的受损或不完整四输入，生成实际 text/PNG/PCM-WAV/AVI，再依据固定外部目标评价。
自然数据来源、授权、时间对齐、原字节、train/evaluation 按原始来源隔离的划分尚需固定；未取得时没有可执行自然实验。现有八个自建媒体只能作明确的接口测试集，不能代替自然任务。
建议首个有界任务各取八个 training/evaluation packet；每个 packet 包含输入四媒体与独立清洁目标四媒体，所有身份和损坏规则在训练前冻结。评价目标、packet ID、真实错误、噪声标签不交给 actor。

## 2. 一次训练步的真实目标

令 \(\psi=(\phi,\beta,\omega,\theta)\) 分别为 encoder、共享前向状态、四个 decoder heads 和反馈 policy 的参数。固定合法初分布、自然目标、观测、预算与终端评分规则。
完整轨迹 \(\tau\) 保留实际选择、生成媒体、观测、费用和 STOP/completion；定义
\[
 R_\psi(\tau)=Q(\operatorname{decode}(\text{terminal bytes}),\text{fixed targets})
             -\sum_k f_k,\qquad
 Z(\psi)=\mathbb E_\psi e^{-\eta R_\psi},\qquad
 J(\psi)=-\eta^{-1}\log Z(\psi),\quad\eta>0.
 \tag{1}
\]
固定 \(\eta\) 下最大化 J 与最小化 Z 等价；对 Z 的梯度不用同 batch 的随机分母，不能将其与有偏 self-normalized CE 梯度混写。
若真实 trajectory density 对共同参考测度有支持与可微/可积支配，固定轨迹坐标时
\[
 \nabla Z=\mathbb E_\psi[e^{-\eta R_\psi}
       \{\nabla\log p_\psi(\tau)-\eta\,\partial_\psi R_\psi(\tau)\}].
 \tag{2}
\]
这里的 score 包含**全部参数相关的生成、反馈与 policy 条件 law**，不只是末端动作概率。改变 encoder/生成器却沿旧 frozen-Q 做 policy-only 微分，通常少项。
若只把连续生成节点重参数化，保留离散 action/token 节点，则相应合法形式是
\[
 \nabla Z=\mathbb E[e^{-\eta R}
       \{\sum_{\text{未重参数化节点}}\!D_\psi\log p_\psi(a\mid H_\psi)
                       -\eta D_\psi R\}],
 \tag{3}
\]
D 沿已重参数化计算图传播；同一节点不得同时计入完整 score 和其 pathwise 导数。环境 density 若不可重参数化仍须留 score；费用随 law/参数变化也不能静默 detach。
式(2)(3)是有条件的梯度身份，不是任意采样程序、量化 codec 或一般 g_y/g_z driver 的无条件定理。
固定 scorer/utility 与固定费用合同是比较前提；训练一个可加常数的 scorer 会改变目标，不能记成输出改善。

## 3. 哪些权重实际训练、输出如何产生

第一可实施阶段：原 EmbeddingGemma2 \(\phi_0\) 冻结，实际训练一个共享 \(768\to16\) adapter、\(16\to32\to16\) 前向状态核、四个真实输出 heads、以及反馈 policy；报告为**冻结大 encoder 的小型神经生成/控制训练**。
四个实际768维表示记为e_m，presence mask为M∈{0,1}^4；本最小方案明确用固定masked mean \(\bar e=\sum_mM_me_m/\sum_mM_m\in\mathbb R^{768}\)，全缺失时拒绝；再用 \(h_0=\tanh(A\bar e+B M+b)\in\mathbb R^{16}\)，A为16×768、B为16×4。mask另入public state，不能把缺失与零向量混写。
这是明确的3072→768→16信息压缩，平均融合可能丢模态顺序/互补信息；不声称它决策充分。若改为concat、attention或额外缓存四路表示给actor，即为另一个参数/信息类，须重新固定资源与对照。
不能称大 encoder 已训练。若另阶段解冻 \(\phi\)，每个新参数状态都须从原媒体重做实际 encoder forward/backward；旧十二个 F32 向量没有该梯度图，不能当作变化 encoder 的输入缓存。
具体最小 heads 可用共享非线性状态 h 后的独立 affine heads：文本 64 个位置×257 byte/EOS logits；图像 \(32\times32\times3\)；音频 16000 个单声道样本；视频四帧 \(32\times32\times3\)。
heads 总输出维数 47808，含 bias 的 \(16\to D_m\) heads 共 812736 个参数；这是拟定结构计数，不是已实现/训练参数。adapter/state/policy 另逐张量记账。
文本字节由 logits 解码并按冻结 UTF-8 totalization 输出，图像/视频由实际 head 像素量化，音频由实际 head 波形量化。writer 只写格式，不按标签选择预制 payload，不把原目标/原输入直接复制当生成。
共同 h、一次 head refine 和实际返回的媒体影响后续状态；若实现只检索两个 prototype 或仅映射一个 bit，必须降格为接线切片。
这种低分辨率低秩 decoder 未被证明能重建自然语言/语音/纹理。负结果保留，不能用“模型小”免除既定比较，也不能称它替代已训练的大型自然 decoder。

## 4. 闭环必须读实际输出；同预算的联合 law

每个 packet 先由冻结大 encoder 和初始生成状态产生四个基线媒体，保留这部分共同费用。随后最多两个有价 refine；动作集是四模态 refine 与 STOP，预算/合法 mask 是真实状态的一部分。
refine 只更新选中媒体；共享状态也可更新，未选中的已生成媒体不能被隐藏地免费重算。每次 emission 都实际序列化并由独立固定 codec 读取，再把允许的输出特征送给下一次 policy。
actor 只能看到初始 encoder 状态、已生成媒体的可观察特征、历史动作、剩余预算。具体 \(h_{k+1}=F_\beta(h_k,a_k,C(\operatorname{decode}(\text{actual bytes})),b_{k+1},M)\)；decoder内部含innovation的临时latent不得直接写回public h或进入policy，不能以“共享状态”绕过实际bytes反馈。训练 target、最终质量误差、packet index 和未公开噪声不能提前进入 policy。若将 evaluator 的真实反馈作为输入，必须另有真实可用通道且对所有对照计同样费用。
为使首次闭环完全可核，可只在每个 refine 后采用一个事前固定公平符号创新 \(\sigma=\pm1\)，经固定有界生成扰动进入真实 decoder；这是明确声明的合成 innovation，不能称为自然生成不确定性的已学模型。
实际自然目标不因此变成 synthetic label；但结果只能说明该有限 innovation profile。若需要 pretrained decoder 的真实采样 law，另需其正式支持、密度/重参数化与费用合同，不替换已有首跑。
STOP 必须完成现存四媒体、结算 reserve/已耗费用，随后吸收补齐；不复位 clock/budget，不以零间隔调用 \(z/\Delta\)。

为接现有严格数值包络，拟将每个合法动作的实际 probability 定义为 \(k_a/16\)，\(k_a\ge1,\sum k_a=16\)。先归一化返回的 F64 权重，再按冻结 largest-remainder 规则分配 \(16-K\) 个剩余单位，每动作先给1；稳定 tie 规则入 source。
这是一个明确的新有限概率 policy class，不声称等于连续 softmax。K≤5，forced finish 不再付 policy。
令某 context 第一动作整数为 k，第二动作整数为 l。共同分母1024下：
\[
 n(\text{root STOP})=64k,\quad
 n(a_1,\sigma_1,\text{STOP})=2k\,l_{\rm stop},\quad
 n(a_1,\sigma_1,a_2,\sigma_2)=k\,l_{a_2}.
 \tag{4}
\]
每个 context 的计数严格合1024，最多 \(1+4\cdot2(1+4\cdot2)=73\) 个正 atom；不可行分支移除后按同一合法菜单归一化，不能丢弃实际失败/坏输出。
八个等权 context 合8192计数、至多584 atoms。数值参考 e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40 的上限为16384计数/1024 atoms，故**无需扩大原数值域**；这里的计数定义解析模型权重，不是IID样本数。

## 5. 外部评分与真实接受，不把 codec 导数偷渡

固定 score 可取 \(Q=\tfrac12\,\operatorname{mean}_m Q_m+\tfrac12\min_m Q_m\in[0,1]\)。
各 \(Q_m\) 来自实际解码文本的有界编辑误差、图像/视频规范像素误差、音频规范波形误差；对齐、长度、归一化、无效输出的最坏值和费用在见新结果前固定。该 score 测媒体保真，不自动等于一般自然语义质量。
可先使用显式声明的结构单位费用，使总费用≤1、R∈[−1,1]。它与实际 CPU、memory、wall 账并列；没有校准的结构价格不能改名为真实系统成本，物理资源目标的结论要单列缺失项。
新任务可固定 \(\eta=1\)（精确 F64），将实际有理 R 向最近 Q32 舍入并以 continuation=0 喂原 interval core。半量化单位 \(\delta_R=2^{-33}\) 给同一 law 下 CE 误差≤\(\delta_R\)；欲说明未量化 R 改善，门槛需另加 \(2\delta_R\)。

argmax、byte quantization、dyadic policy projection 会引入不光滑/跳变。不能对实际 serialized 目标直接套一个未经证明的 straight-through backward，也不能把式(3)作为其正确性的替代品。
可运行的最小训练方式是：从同一 checkpoint 对全部可训练 adapter/state/decoder/policy 权重产生一次联合 proposal；其梯度明确属于连续输出/soft-policy的 \(\widetilde Z\) 近似，只作proposal，不称它为真实 Z 的无偏梯度。
随后对 proposal 实际构造完整(4)的闭环树、实际生成/解码全部节点，得到真实 codec+dyadic law 的 Z/CE 严格数值区间。只有
\[
 J_{\rm new}^{L}-J_{\rm old}^{U}>2\delta_R+\text{已冻结的额外误差余量}
 \tag{5}
\]
才更新整组参数，否则保留旧 checkpoint。这是对真实有限目标的接受步，成立不依赖 proposal 梯度是否准确。
训练轮数、步长、初值与方向生成规则事前固定；不得因 hold/负结果重试seed或放大候选池。所有 proposal、真实区间、hold 与费用都保留。
若目标是**精确随机梯度训练**而不是proposal+真实接受，必须另选可微/有有效 score 的输出 law，按(2)(3)实现并计其方差；本最小分支不能冒领这一更强结论。

## 6. 比较与“全局”的精确层级

预先固定四个 arm：joint+真实接受门、同 proposal 但无接受门、不能读取输出反馈的 static+接受门、以模态分解训练损失作proposal的 factorized+接受门。
四者用同自然训练集、原始初始化、参数规模、轮数、候选预算、合法动作/费用和最终 joint score。factorized 是损失/反馈消融，不改变测试评分；static 仍可读相同初始 encoder 输入，不能用无信息静态常量充当弱对照。
可以让各 arm 的 policy feedback rows 零初始化，并实际核初始 law；若初始 law 不同，不得宣称同一 baseline。每个 arm 完整保留 positive/negative/hold，最终一次 evaluation 不反馈到训练或选择seed。

固定一个实际生成 checkpoint \(\bar\omega=(\phi,\beta,\omega)\) 后，才可求它的 feedback oracle；不能把该 oracle 当作外层生成器也最优。
有限两步、固定合法动作和正概率 kernel 下，按同一观测历史组合 continuation。在 dyadic rectangular 放松中，K个合法动作的节点值是
\[
 T_{16}(q)={\sum_a q_a+(16-K)\min_a q_a\over16}.
 \tag{6}
\]
这给“每动作至少1/16”的自由反馈 law 的精确节点最小 partition；共享 neural policy 只能是其子类，不能逐状态独立采用这些系数后声称共享权重可表示。
oracle 必须只按允许的初始 encoder/观测历史区分状态；若两个 packet 的允许历史相同却目标不同，需相同策略/相应 belief，而不能按私有 packet ID 偷分。未实现这种合并时，其更知情 oracle 只能标作乐观 lower bound。
若获得同一完整目标的候选上界U和合法 oracle 下界L>0，则
\[
 0\le J_{\rm fb}^*(\bar\omega)-J(\bar\omega,\theta)
 \le\eta^{-1}\log(U/L).
 \tag{7}
\]
对于有更多信息的乐观L，右端仍是保守上界，但不能声称其策略可部署。
若L/U只对应Q32目标，式(7)也只针对该目标；要转回未量化R的regret须再加 \(2\delta_R\)，或先按同样误差正确外扩两端。
(7)不约束 \(\sup_{\phi,\beta,\omega,\theta}J-J(\widehat\psi)\)，也不把非凸联合训练的驻点称全局最优。外层表示/优化差、总体数据/生成law误差、机器误差与硬资源成本分别保留。
对预冻结的八个 evaluation packet，完整正负路径求和可证明的是该有限目标上的 pairwise improvement；除非另有合适IID/覆盖/uniform-class证据，不能称自然总体收益或泛化近优。

## 7. 最小源码接口与可核工作量

拟实现分层接口，而非立即扩大旧 encoder worker：

- encode_packet(input_blobs, frozen_encoder_identity) -> 四个实际表示及来源；targets不入此接口。
- neural_generate(model, public_state, action, declared_innovation) -> 由head计算的完整媒体字节和执行账。
- observe_emission(bytes, fixed_codec) -> 实际可观察反馈；不得直接返回target误差或latent innovation标签。
- build_closed_loop_tree(model, input_packet, cost_profile) -> 全部前缀、legal mask、整数k、公共history、payload身份与费用。
- evaluate_tree(fixed_targets, tree) -> 每leaf真实解码score、整数count、有理未量化R及Q32；不调用训练scorer。
- strict_gate(old_atoms, new_atoms, frozen_interval_source) -> 完整区间与commit/hold；不重训练、不重采样、不改原 Rust None/authority。
- propose_joint_step(training_only, checkpoint) -> 新完整参数字节、明确的surrogate目标/梯度；下一实际接受再用(5)，不把proposal loss当验收。

每个 context 完整树最多9次policy求值、4个初始heads+8个首步heads+64个次步heads=76次head输出、73个leaf score。
若四个arm、四次proposal、各八个train/evaluation contexts，保守按每arm独立初值及末态计，training最多4×5×8=160个context树，evaluation最多8×8=64个；合计224树、2016个policy节点、17024次head输出、16352个leaf score。
这是最大结构工作量，不是CPU指令/秒数。可按精确相同checkpoint+输入身份缓存旧树，但不能删去不利路径或将不同生成权重混用。
冻结大encoder阶段另需16packet×4模态=64次新encoder forward；这些不是原首十二次的重复验收，不能从bank查询次数少推断在线forward成本少。
“保留所有proposal”指全部16次proposal的完整参数原字，hold也保留；共用初始参数另存一份，至少17份而非仅初始+4末态。仅heads就至少 \(17\times812736\times4=55266048\) B；加adapter/state/policy约56MB，旧24MiB方案撤回。
拟另设**96MiB输出合同**，保存17份完整参数、各轮scalar/参数差分/梯度摘要与digest、所有树的integer counts/费用/score/区间、输入/输出身份和选定末态实际媒体。该上限待真实序列化闭合，不能自动提高旧2MiB或任何现有门。
本方案不声称保留全部反向梯度tensor；若也存16份完整梯度，原字至少再加约53MB，96MiB不一定够，必须重新预定合同。
17024次head emission即使每件只按32768B统一保守上界，也可达557842432B（532MiB）；96MiB不能容纳全部前缀媒体。必须明确这些前缀只保留完整大小/hash/树关联与score原记录；接收器不能由这些承诺独立重建或重新评分所有原payload。要求逐前缀媒体独立复核时，需另批准足够存储/传输预算，不能声称本设计已实现。
旧制品门不改；新的文件/资源身份由ROOT审定后才可运行。
小型decoder训练可先拟单CPU、1GiB、CPU480/481秒、whole600秒；这是待核资源方案，不是运行过的性能保证。encoder bank制作沿真实模型资源另记；全encoder fine-tune的梯度/优化器/activation内存与forward工作尚未闭合，不能继承该小模型预算。
此时没有可运行自然数据清单、decoder权重或science源；本稿先固定真实目标、程序接口和必要资源矛盾，不把未准入依赖包装成完成品。

## 8. 来源和本次非主张

实际原source：CPU worker addcc972aa8efa5e0e042fc5db1e13fa235c9ec8；Transformers模型0a3a1b0ddfd79b8945a803484f438647774e7c9a的633–934行相关接口；processor bb8e30a10de574acd6f34f4fdd7b95f9d4f84866。
现有数学边界复用 encoder 初值证明13639851a146174d1f89eb4f69e32acee5f28fb0、population b51cea8aeb903ee71a202fc94aff217abdeb28ad及已有joint-model/policy与time-consistency稿；不另证明同维/cosine不足的旧反例。
数值域实读 e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40：MAX_ATOMS=1024、MAX_TOTAL=16384、eta∈[1/1024,16]，故(4)是有限域内新用途；并非已运行新reference case，更不是总体置信界。
当前已经完成的是前置接口/数学静读及此设计；natural paired targets、pretrained decoder、全encoder训练、实际质量/成本改善、全神经全局最优均未被本稿建立。正面或负面实测都应按同一目标、源和预算保留。
