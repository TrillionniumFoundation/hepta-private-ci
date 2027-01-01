# 关闭的完整编码到受控输出生成：最小 plant 合同与条件证明

状态 SOURCE_ONLY；本文件与两个候选模块均未导入、编译或运行。旧 R381、Q2、registered-control、terminal blend、参数模量及全部真实记录原字保留。这不是原 Q2 的恢复执行请求。

## 1. 交接对象，而不是修改旧对象的 closed 标志

父对象必须是原 InputBankContextStream 的完整成功结果：一个 capture、R 次有序 raw32 消耗、一个真正 decode_terminal；R=image25 或 speech ceil(L/32)。它已经 closed，且每个实际状态提交/终端输出提交为 COMPLETED，first_error 为空，完整费用不是只有失败 subtotal。

输入不是任意“最终 latent”。交接必须同时绑定：

- 已验收的原 source/input/runtime/artifact 来源、完整 parent report；
- 不可变规范化输入 memory、原字长度、有效长度、padding 与地址顺序；
- 每个实际 consumed token、每个真实状态历史及最后四份 fast-state words；
- 原 decoder 的真实初始输出 words，及其 shape/dtype/device/content identity；
- 同一原48张量 checkpoint、每模态24张量完整 registry、全部原 configuration；
- 原模型/编码费用 invoice 的已付归属，而非只给一个自由填写的“免费初态”。

候选手中的 expected_handoff_sha256 是对完整 report 和全部 actual raw fields 的内容绑定。它不是数字签名、不是资源所有权证明，也不能单独证明传入文件来自原实际成功任务。正常来源验收由 Root/后续物理入口完成；本轮不解析尚未收齐的 Q2 私有实际包。

新对象恢复的是父成功四状态 words，不把它们重新置 .5。初输出直接来自父真正 decoder output；它不是输入复制，也不是旧均值图像/静音 baseline。恢复 tensor 后按原 _state_snapshot 逐字比较；构造图已被切断，所以此候选只做 inference。不能用这次 word restore 冒充可对父 encoding 图反向传播。

## 2. 两个时钟、完整状态及真实动作

对固定输入、固定 checkpoint 和费用合同，令每模态的完整规范化 memory 为 M_m，有效长度为 L_m，编码覆盖为 R_m。handoff 后这些均固定。新状态包含

\[
z=(M_I,M_S,L_I,L_S,s_I,s_S,o_I,o_S,
        h_I,h_S,b,n,\theta,\mathcal C,\ell,\chi).
\]

s_m 是两层 boundary/ready 共128个快状态字；o_m 是当前真正 decoder 输出；h_m 是本 generation episode 实际选择的有序 memory addresses；b 是剩余 joint advance budget，n 是剩余 economic ticks；theta 是整个 episode 固定的完整共享模型；C 是原件/费率/配置合同；ell 是已发生工作/费用的账本；chi 含 active/failed/stopped 及失败前缀状态。

编码游标固定为 R_m。生成计数为 |h_m|，从0开始。模型内部的 HCSN dt 不被设置为 R_m、n 或实际墙钟。

一个 continue 动作是 ReadMask(a_I,a_S)：每个地址可以是 None（不推进）或该模态0..R_m-1中的一个地址。它先读取该完整 memory 的 raw32 原字，真实传入原 _forward_blocks，随后真实执行原 decoder。选中模态的 h_m 追加地址并更新 s_m,o_m；未选模态保留其实际输出/状态。

\[
b'=b-\#\{m:a_m\ne{\rm None}\},\qquad n'=n-1.
\]

ReadMask(None,None) 是00继续：不运行 recurrent/decoder，但消耗 economic tick，并保留真实完整性检查和外部 selection 费用。STOP 关闭当前两输出；本候选不读 target、不新解码、不调用风险或 H。b=0 或 n=0时只允许 STOP。全局仍取初始 b=n=2，没有把25/128次编码读取偷记成“两次生成”。

### 2.1 原 C32 的语义与新 memory 的语义

原 ContextStream 是
\[
C=E_\theta(x)\in\mathbb R^{32},\qquad
s_{k+1}=\Phi_\theta(s_k,C),\quad o_k=D_\theta(s_k).
\]
本候选是
\[
s_0=s_{\rm parent\ complete},\qquad
s_{k+1}=\Phi_\theta(s_k,M[a_k]),\quad o_{k+1}=D_\theta(s_{k+1}).
\]

同一个宽32并不使 C 和 M[a] 等价。C 是旧 head 的有损输出；M[a] 是带明确位置/有效长度的原始规范化输入片段。新 port 不计算 C，不把某个 raw token 伪装成 C，不使用旧324特征 gate 或其权重。

“编码完成”只表示完整输入曾经被真实 consumer 读过；并不禁止后续生成 reread 已有 memory。这里的 reread 是显式条件化动作及费用，不增加或抹去已完成的编码 coverage。保留 memory 使后续模型/actor 可以访问全部输入信息，但两次生成本身最多读取两个选中 token；本方案不承诺两次新 advance 就足以重建所有输入。

### 2.2 为什么必须扩旧 prefix key

如果地址成为动作，两个历史都满足 image_steps=1，但分别读地址0和24，原 forward 的输入不同。没有额外恒等证明就不能合并这两个节点。即使某个特殊 checkpoint 恰巧给出相同数值，也不能把所有地址历史默认并为同节点。

候选 GenerationState 保存两模态有序地址历史。配合固定 parent memory/checkpoint、deterministic accepted machine semantics，该历史可以重演同一个生成状态；实际实现还持有并核对完整快状态/输出 words。旧 CompositeState 的计数 key、旧 table.nodes、旧 join_live_prefix 原字相等规则均不被冒用。

## 3. 策略信息边界

部署 actor 的显式视图仅含：已经可见的规范化原输入 memory、有效长度/位置、当前快状态和已产生输出、实际动作历史、剩余 budget/ticks，以及预先冻结的公开价格。当前实现另外把 generation、content hash、source row、invoice、耗时、parent report 留在完整性/证据通道，actor_observation 不返回它们。

合同要求价格、菜单、selector checkpoint 等在目标评价前冻结；不能在看过本例 target 后把答案编码进价格或动作表，再声称 target-free 推理。Python 是可信单线程调用约定，不是一个阻止任意反射或读取私有字段的权限沙箱。

任意后续随机 controller 必须只读当前观察和过去已揭示的随机值。共同数学外生空间 omega 仅用于定义耦合，不代表 actor 可以观察未来 noise、隐藏目标或未执行 counterfactual。可选模型采样、环境反馈和外生费用还没有进入当前确定性 port；若加入，必须给出相同信息滤过下的完整条件联合核。

目标 evaluator 是独立消费者。它可以在生成终止后，用目标计算研究质量和训练 teacher 值；其选择结果在部署端不可自动复用。固定经验context的 target-aware Bellman oracle 仍只是上界/teacher。一个共享 NN actor 是否能够逼近该 policy，必须另外验证，不因输入 memory 完整便得到保证。

## 4. 同一个原 F/H，新的明确费用图

目标必须显式指定，使用原 strict_h.HProfile.fixed(target) 的精确系数；禁止在两个既有 real-lift 目标之间隐式转换。共同 F 与 H 的形式是：
\[
F_{\beta,\delta,p}(Y)
=E_pY-\beta\delta\{\sqrt{1+\operatorname{Var}_p(Y)/\delta}-1\},
\]
\[
H_{a,b}(v)=a v+b\log\cosh v.
\]

本有限继续时钟保留 delta=1、beta=lift(binary64 .1)、r=-1/64。SOURCE_COEFFICIENT_REAL_LIFT 明确绑定 a=lift(binary64 word 3ff051eb851eb852)，即原预先舍入的复合系数1.02的精确提升；b=lift(word 3f747ae147ae147b)。PROFILE_PARAMETER_REAL_LIFT 则绑定 a=1+delta*lift(word 3f947ae147ae147b)、b=delta*lift(word 3f747ae147ae147b)。两种 a 不相同，不能把前者写成后者，也不能改成十进制精确1/10等。原50件包第4节及作者随后一条口头简写混淆了这两个 a；本后继保留原件并显式勘误。源码 port 本身不调用任何版本的 F/H。

每个 mask/address 事件的净 continuation payoff 是
\[
Y_\omega=V(z'_\omega)-C_{\rm action}(z,a,\omega),
\quad
Q(z,a)=H^{-1}(F_p(Y)+r).
\]
STOP 直接取 G，不通过 continue H；mandatory setup 保持独立一原子 backup 的研究约定，rate0。若要把真实 wall-clock 编码/生成时长改变成不同时钟的 H，必须另审完整 clock contract，不能由“循环次数多了”自动替换 delta。

本候选使用原 guarded meter 的正 Fraction 费率，对新发生的 memory read、tensor copy/hash、四状态记录、完整参数检查、8192 MAC/body、decoder MAC和保存工作明确记账。两个 stream 每个 joint tick 前后都核固定绑定；00 也不被称为免费。handoff 原件/历史/元数据验证作为一个额外 admission operation 定价，另有原参数 admission。实际 walltime、RSS、磁盘/host元数据成本并没有因此被证明完整测得。

费用应按下面的分区仅计一次：

1. 父已完成完整编码及初 decoder 的费用 C_parent，仅从独立已接合的原 report/invoice 进入新问题的 setup；原模型 share 不再付一次。
2. 新 handoff 的实际 admission/restore/evidence 费用 C_handoff。
3. 新 selector/replanning 的明确预付或逐次费用；它不是旧 gate 的1944 MAC资格。当前 controller 不包含 actor实现，额外 invoice 未被本模块验证。
4. continue 事件中两 stream completed_operation_fee 的真实增量，加独立 mask extra fee。
5. STOP 本身的真实完整性检查增量，在终值里扣除；不能因为没有 decoder 就自动置0。

原 CostContract.setup_cost 内置的是旧 C encoder MAC，原 mask_cost 也已计 dense MAC。如果同时使用它们和新 stream tariff 会错计或双计。本候选没有调用这两个旧计价函数；保留的是费用在同事件 F/H 中的位置与明确率值，而不是偷称同一原计算目标。

父两 stream 的 whole model invoice 如有共同份额，必须先证明分配和总和。两个 report 都持有同一“whole fee”再直接相加仍是双付；新接口中 model assigned share 强制0不能替外部修正父账本。

这个最小实现选择确定的mask/address，且原decoder没有新增采样噪声。因此在固定输入和theta下，每个执行动作的transition是一个原子，F的当步方差项为0；保留两种输出本身不制造风险分散。质量/费用/STOP控制仍非平凡，但它不是已经实现的随机多模态portfolio收益。若之后加入真正外生joint噪声或有明确语义的受控law，须给出同事件输出、费用和完整条件核；不能靠新增无必要的mask随机化来冒充风险改进。旧D8对动作随机化的限制保持适用。

## 5. 全净 payoff 盒及实际机器的边界

若 evaluator 独立保证 target_image∈[0,1]且 target_speech∈[-1,1]，候选对实际 decoder 输出另守同样范围，则原质量
\[
G_{\rm quality}=-1/4-\tfrac12{\rm MSE}_I-\tfrac14{\rm MSE}_S
\in[-7/4,-1/4].
\]
这是扣新费用以前的盒。target范围不由此 port 检查，因为 port不接target。

扣STOP费、每事件费、setup费后，必须给所有合法路径的完整支出与逆域界，但不能把旧实现[-4,0]或跨动作beta D条件误作原数学目标的必要前件。当前每个固定 mask/address 在固定输入和theta下只有一个事件原子，故 F(Y)=Y、密度恒1，全实数保序；不同确定动作的费用不是同一随机law的多个事件。对任一显式原target，m=a-b>1且H在全实数严格递增并满射；r<=0时 H逆(r) 属于 [r/m,r/a]。因此保留原大负账单也可定义合法确定性backup。新的 strict_negative_h 候选按原系数扩展有界负RHS求逆，尚未执行，旧 strict_h 的[-4,0] guard仍不变。若以后引入真正随机law，须分别核该law全净payoff支持的signed density非负或共同盒beta D<=1；不能用本p=1结论代替。

原 InputBank 的 state/parameter guard 与本 port 的完整字比较，都不是实际 IEEE kernel等于精确实数的证明。真正机器资格还须绑定Torch/CPU/线程/库/舍入和源环境，并将模型误差送入已有 HCSN 模量/encoder-NDU 误差合同。literal HCSN近根分支的已发现小缺陷也不因本次恢复 words而消失。这里没有新求 risk、H、sqrt 或严格值带。

若一次实际动作因finite、configuration、memory、retention等 guard 失败，当前对象 poison，保留已完成工作及部分提交UNKNOWN。不能把它默认映成一个免费的STOP。若要将这类失败纳入全策略最优目标，必须明写失败概率、终值和费用，或者证明所声明的整个合法域都不会触发该失败。一次样本成功不足以证明全域安全。

## 6. 固定参数有限控制命题

固定真实规范化输入/长度、同一个 theta、完整价格/行为合同，并假设所有考察的合法路径都满足上述环境与 guard 前件。每个 step 的 _forward_blocks/decode 只依赖该状态里的 memory、快状态、所选地址和 theta，费用由同一实际操作合同确定；输出/停止条件也由状态给出。故 z 是这个新 plant 的充分 Markov 状态。此命题不声称对未知外部环境或隐藏目标分布已建立充分状态。

在每个固定context，地址集有限，budget/ticks≤2，所以历史树有限。最大有效长度时 R_I=25、R_S=128；budget2继续动作数为
(1+R_I)(1+R_S)=3354，另有STOP。budget1继续动作数为1+R_I+R_S=154。保留所有有序历史而不合并，深度至多2的节点数上界为
\[
1+2(1+R_I)(1+R_S)+(R_I+R_S)(1+R_I+R_S)=30271.
\]
这是纸面菜单/规模上界，不是新执行次数，也不是建议自动跑这棵树。实际部署只走一条≤2步路径；规划成本不能从 live 成本里删掉。

若 terminal/conditional law/cost均已知，合法策略允许按可见历史拼接，且全部所声明合法路径的guard与支出前件成立，则已有有限DAG Bellman定理适用。当前确定性单原子动作的F全实数保序，H全实数递增；随机后继则另需完整净law的保序条件。对每个合法动作完整备份，再与STOP比较，得到此固定theta和此动作域的最优值。无需重报一般D8/D9或参数盒定理。本源码并没有调用max/优化器，也没有声称已算出该值。

固定θ是整个episode同一个48张量checkpoint；不能逐节点换成各节点最好的一套模型。若部署actor限定为一个共享NN，可部署策略集合还小于任意历史表策略。旧共享参数理论中相应g、epsilon与actor可实现性差距必须保留。当前新port没有新增可训练head，不继承旧JointGate或FrozenStateActor的训练资格。

完整memory使“仅C32读取”的结构前提不再成立，因而旧C-only不可能性定理不能直接阻止这条新路径。但这并不推出输出精度、任务泛化或global optimum已经改善；具体decoder仍可能忽略信息，最优地址控制也可能收益小于其费用。

## 7. 与训练目标的接合边界

当前两个模块明确要求no_grad；保存word恢复是推理初态，不保留父encoding的autograd图。因而不能把当前port直接交旧differentiate_context，并声称已经训练了raw32 encoder到生成输出的整条路径。

真正的端到端训练后继应在同一个固定theta episode中保留新raw32 encoding图及后续memory读取/生成图，或者用经过独立验证的重计算/反向接口；不能在中途把快状态转成独立words又漏掉父encoder的梯度。固定政策的原F/H隐式导数可以消费正确的同事件child/law图，但新action/history、setup费和STOP评价都要重接。选择可训练policy参数、共享encoder/body/decoder参数或两者，必须给出同一个outer checkpoint目标，不能对各节点分别换权重。

原JointGate的324维输入不匹配完整memory/address状态。一个新selector至少要声明如何读取完整已知memory及快状态、怎样表示合法地址/STOP、怎样约束同一共享权重及实际选择成本；先用有明确来源的冻结state/address策略做机制资格也可以，但不能称它为已学到的全模态策略。训练teacher可读target；部署selector仍只可消费第3节的观察。现有共享checkpoint/参数盒误差定理给的是满足这些条件后的可检验接口，不是本候选已获得的训练成绩。

一个部署路径最多新增两次body+decoder，故新增dense MAC上界是
\(2(8192+270336)=557056\)，不是本次实测工作量。按两tick都发生、两个stream各有handoff、每tick前后verify、最后STOP，并把两次选择都给speech，完整参数word复制/hash会达到保守逻辑上界
\(12(778368+2804736)+4(2804736)=54216192\) bytes，分别适用于参数word复制计数与参数hash读取计数，不是两者相加的总流量；尚不含state/output/caches/source/metadata。不能用557056 MAC或一个8192 MAC/token数字替代总开销。父encoding与其完整保存工作另计，retention中的actual returned tensor refs也要由后继物理入口计入内存/字节上限。

## 8. 有意义的下一资格条件，不是本轮执行请求

后续先从已经完整验收的原Q2 private artifacts 建立两份成功父handoff；没有原件/完整来源则不构造假初态。资格应验证下列具体行为：

- 初态四state、memory和decoder输出全部逐原字接父值；0 re-zero、0父encoder重跑；固定48张量/配置前后相同。
- 真实address0与末端地址进入第一块cache的完整32字；image最后token的padding与speech有效长度保留，generation计数与encoder coverage分离。
- 选一模态后另一模态输出原字不变；两种地址历史即使步数相同也不能共享旧prefix cache身份。不要强迫两个输出数值一定不同。
- 00与STOP严格区别；00不forward但扣tick和实际检查费，STOP只返回已生成输出，target/risk/H/gate调用数为0。
- 成功父原字被篡改、父coverage缺失/失败、wrong24/48 registry、不同configuration、越界地址和额度不足均在正确前缀拒绝。
- 若在真实forward已返回后decoder或后核失败，保存已有 returned-forward/decoder对象与已完成word前缀；不能仅凭最后commit flag推断没有工作。此候选提供这些caller-owned引用，但实际逐字序列化与物理持久保存仍需后继入口。
- teacher评价与actor观察分开；目标不能经report、generation/hash、计时或后选价格进入策略。
- 新declared fee与完整NDU域必须同一事件对接，重复whole invoice、旧C encoder MAC、旧counterfactual planner费用不能混算。

本轮不创建新owner、resource profile、normal请求或运行菜单。普通 H/provider/旧UNKNOWN均不动。以上是最小执行合同与未来有意义检查的范围；唯一下一次实际资格仍须单独冻结具体原件、环境、总工作/字节预算和正常账户所有权。

## 9. 首次物理资格的外层调用证据

MemoryGenerationEpisode.tick_fixed 的 _check、child 和 before-fee 发生在内部 tick row/try 以前。合法性或绑定拒绝可能没有新增内部 row；外层资格必须在调用以前登记 STARTED，在返回或异常以后保留调用结果以及真实内部前缀，不能把未进入动作的拒绝记成内部 FAILED 或模型工作。成功/失败都不得重放模型调用。父原件验收、Torch环境、全部source/input前后身份和真正返回Tensor原字序列化仍由下一冻结driver/owner完成。本合同未改变两份候选源码，也不继承旧C324 actor、训练图或科学资格。
