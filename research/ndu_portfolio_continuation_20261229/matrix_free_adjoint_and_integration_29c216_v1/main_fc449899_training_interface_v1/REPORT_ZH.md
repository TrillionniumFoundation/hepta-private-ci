# 固定 main fc449899 的真实训练接口与完整图伴随后继映射

## 1. 结论与身份

本报告只绑定 TrillionniumFoundation/hepta-private-ci 的 main 提交 fc44989916a2832869db235845924ad403825b2d，tree 3761e64f103152d267521914e425b8270e01a65c。研究分支 f2e1a33219bde7a7f3c988ddbda7807435cea2ea 的源码补齐是 root 通知的另一条进展，本报告没有将其当作 main 原件或训练实际。

当前 global_ndu_training_round_v1 确实更新输入编码、HCSN 递归主体和实际重建 decoder；context 臂还更新 context head。它的目标是固定 128 原子的经验终端 law：图像与语音各 64 个样本，各原子概率 1/128。固定概率下只沿 continuation 训练是合法的一阶目标，不构成遗漏 Dp 的 bug。

底层 _ImplicitNDU.backward 已实现 continuation、softmax logits、rate 三个输入导数。当前上层封装明确将 logits=0、rate=0 冻结，只保留 continuation cotangent。新增可学习条件 law 的直接接入点是上层 cotangent 容器、replay 与条件图记录；不能把已经存在的底层 logits 导数说成尚未推导，也不能只解冻跨任务 logits 来冒充生成过程学习。

本轮完整阅读 26 份来源正文（24 Python、2 文稿，152513 字节），保留 40 份原工具返回；33 项 SOURCE_FREEZE 与 actual SOURCE_BEFORE 的 path/bytes/SHA 字段相合，SOURCE_AFTER 与 BEFORE 的 Git blob 相同。26 份已读正文的 UTF-8 长度及 connector 返回的 blob ID 与固定提交树对应。这里没有本地运行内容哈希或项目函数。旧历史 6 件和输入准备器 1 件没有计为本轮完整语义阅读。实际 RESULT 已完整缓存，但只核以下列明字段，不冒称重新完成全结果实际准入。

## 2. 当前真实调用链

实际 CHILD_COMMAND 指向 science_repo 内 qualify_training.py，随后为：
qualify_training → training_experiment.run → training_runner.run_arm → training_updates.update。
每个 update 执行完整 128 项 first pass，生成一个全体原子的 scalar cotangent，再对 16 个 B8 分块进行同代 replay 和真实 autograd.grad，最后最多 6 次完整候选前向和同目标值比较。

底层模型的 HCSN 多时间步递归是实际神经计算图，但当前代码不在每个 HCSN 时间步执行一层 NDU Bellman backup。“global”在这里是完整经验 law 的全局根与全样本梯度，不是已实现全状态/全动作的递归 NDU 控制图。

第一遍和 replay 的样本顺序固定为 image 64、speech 64。Fence 绑定参数与 buffers 的对象、版本、requires_grad、dtype/device、完整内容、配置、输入和 RNG，并要求 eval 模式。replay 的每个 continuation 要与首次原字相等，generation/keys 与完整分块覆盖都要一致；各块梯度相加，块间不更新参数。

## 3. 当前目标及导数

图像 continuation 为 y=-1/4-MSE，语音为 y=-1/4-(1/2)×有效样本 MSE。当前全部实际 terminal 要位于 [-2.25,-0.25]，算子 profile 允许盒 [-4,0]。

令 h=1，rho=.02，lambda=.005，beta∈{0,.1}，rate r=0；
m=Σp_i y_i，s²=Σp_i(y_i-m)²，S=sqrt(1+s²/h)。
F=m-h beta(S-1)+hr；
H(U)=(1+h rho)U+h lambda logcosh(U)=F；
D=H'(U)=1+h rho+h lambda tanh(U)。

底层保存并返回：
q_i=p_i[1-beta(y_i-m)/S]；
ψ_i=y_i-beta(y_i-m)²/(2S)；
∂U/∂y_i=q_i/D；
∂U/∂logit_i=p_i[ψ_i-Σp_jψ_j]/D；
∂U/∂r=h/D。

q 是 value 权重，ψ 是概率单纯形上的 law cotangent 代表；二者不能互换。固定 p 时 Dp=0，当前 continuation replay 恰好是所声明目标需要的路径。profile 是非 Tensor 常量，backward 对 profile 返回 None，并以 once_differentiable 明确限制一阶；当前不支持训练 h/beta/rho/lambda 或二阶反向。

当前 root 用 80 次 F64 二分、残差诊断 ≤2e-12。源码明确这些诊断不是向外区间，不应把其数值通过称为实数精确根或严格区间改善。

## 4. 真正可训练的对象

原始图像模型 active 66480 参数、18 tensor；原始语音 282912、18 tensor。
context 图像 95184、20 tensor；context 语音 348480、20 tensor。

每模态参数分成 input_encoder、recurrent_body、output_decoder；context 再加 context_head。图像、语音分别创建模型，不是跨模态共享一份 W；同一模型在样本及时间步上的参数使用是共享的。

input_projection 是可训练的；递归体含可训练 time/drive/gate 等路径；decoder 真正输出图像像素或音频波形并参与 MSE。最后一层无下游消费的 gate/out 四个 tensor 保持冻结，预算仍计实际执行 Linear 工作。

context_head 对完整、已有的输入投影顺序进行一次线性压缩和 tanh，之后在一次请求内部的每个步骤持续使用。它不是 policy/law head，不产动作概率。初始 b/ready 的 .5 是配置常量；context 训练不等于已经训练随机初态分布。reset_fast_preserving_context 虽有接口，当前 Predictor.forward 只 encode_once → 固定次数 advance_one → decode，没有调用 reset 作为控制动作。

HCSN 内部 dt=.05+.95 sigmoid(time_pre) 是另一条可训练物理递归路径；它不等于 profile h=1 的 NDU 时间尺度。当前无动态 Stop/reset 选择、合法 action mask、条件多原子转移 law 或 learned task weighting。

更新 decoder 改变真实 reconstruction 与其损失，因而改变固定任务测度下回报的推前分布；它不改变外部任务抽样概率。当前没有独立的 V 网络只做 critic 拟合。后继若只改 critic，不能把预测值上升直接当生成质量改善。

## 5. 当前优化器、预算和验收口径

代码不用 Adam/SGD。先用 g_F=D g_U 消去唯一外层 H 的正导数因子；每参数组 G 设 R_G=max(1,||theta_G||₂)，方向
d_G=R_G g_F,G/max(||g_F,G||₂,1e-8)。
六个候选步长固定 eta_j=2^(-6-j)，j=0..5；候选都从共同原点出发。接受门是 observed F gain≥1e-4 eta〈g_F,d〉+8e-12，且观察 U 确实增大。拒绝后精确恢复原参数。

在这个单外层 H 的精确实数目标上，D∇U=∇F 是成立的，故这里不能宣称 lambda 引入了不同的内部递归控制方向。新完整图每个节点的 D_n 必须各自保留；也不能对 Σμ_x U_x 擅自使用一个共同 D 取消。

预算包括3328次B8预测、384次模型反向、24次update、144次trial、17114333184 dense MAC、2449408 block events、519700480 output bytes、207 scalar roots、28 scalar backwards。拒绝尝试不退款。r=0 和固定 -1/4 continuation offset 不等于把这些真实资源成本减入 utility；预算和 utility 费用是两份不同账。新增图不能沿用旧额度声称已覆盖。

训练 split 和两组 development heldout 各模态都是64项；heldout 不用于本轮选步。先前 checkpoint/数据暴露已在合同中注明，不属于从未见过的新测试。图像与语音样本来自两个数据集合，不是已匹配的同时多模态语义事件。

## 6. 原 RESULT 的有限字段复核

原报告记录24次接受更新、2176次B8预测、384次模型反向、135次scalar forward、28次scalar backward；四臂各6次更新。原始两臂各25次trial，context两臂各11次trial，共72次候选；这些是原件字段读取，不是本轮实验。

共同 beta=.1 测试 U：
original_mean -0.27712947687622347；
original_ndu -0.2771299194832766；
context_mean -0.278047655408285；
context_ndu -0.2780505511791248。

测试 speech MSE：
original_mean .0007522108317642969；
original_ndu .0007522147484893148；
context_mean .0011199199358114587；
context_ndu .0011199513179730553。
原始架构初始测试 speech MSE 为 .00023034214739253136；固定 silence 为 .0001626565077991375，train-mean waveform 为 .0002494866699258588。共同 U 的改善没有闭合逐模态质量，更不能删掉 speech 恶化和低成本基线。两 NDU 臂在共同测试 U 上也未优于各自 mean 对照。本轮不重新推断全部 tensor/生命周期的独立实际资格。

## 7. 必须先固定的新目标接口

当前目标是对全部固定任务样本的 terminal 取一次 pooled-risk：
U_old=H^-1(G_mu(y_theta))。

新条件控制可以选择保留这层任务风险，把每个 y_x 替换为真正的条件递归值 V_x；也可以明确另立
J_new=Σ_x μ_x U_x。
两者通常不相等。固定 μ 只防止任务重权，并不让“外层期望”和“初始 G”自动相同。root_aggregation 必须写入目标身份，old common U 保留对照；不能静默换目标后称同目标改善。

每个请求内部的条件生成概率 p_theta(.|state,action) 与外部 μ 分栏。若可学习 logits 只是在128个现有请求上重新分配概率，那是任务重权，不能充作生成过程 law 学习。

若延用 main 的 H inverse，保留其 rho/lambda/fee 位置。若转为 Gplus 后乘 gamma 的已审图算子，使用新的 operator_id。当前 signed moment 公式在其合法盒内可与概率约束算子一致；超出该域不能仅换名字当成同一目标。

## 8. 最小完整图接线

I01，目标：training_law 接显式 operator_id、root_aggregation 和固定 μ，保留 old pooled metric。
I02，前向：Predictor.forward/terminal 的输出扩展为有身份的有限 ConditionalNodeRecord：node/state/history/fuel、action/legalmask、按原子排序的 child IDs（允许重复）、实际 p/logits、continuation、费用位置和时钟，以及 source/input/parameter/RNG generation。
I03，数学反向：FrozenCotangents 扩为 GraphCotangents，分开 value q、law ψ/中心化logit种子、rate种子和节点累计bar。
I04，模型反向：replay_gradient/chunk_surrogate 对同一 primitive 图使用冻结 value/logit/rate seeds，而不再只对 fresh y 点积。
I05，共享与重放：parameters/Fence 额外登记参数 alias、完整状态/cache/history/预算/fuel/mask/噪声计数。共享 W 只更新一次，所有节点贡献先汇总。当前两个分离模态字典不能自动成为共享 W 注册表。
I06，接受：training_updates 对完整新目标重算同源 baseline/candidate，保留内部 D_n、固定 μ、所有真实费用、拒绝原件及数值误差范围。
I07，预算与评估：新登记全部 node/atom/replay/primitive/候选的上界；保留 old common U、逐模态内容、低成本 baseline 和 heldout 条件。

固定拓扑、固定 h/beta 和固定可微策略下，若节点
V_n=H_n^-1(G_n(Y_n)+h_n r_n)，Y_ni=V_child(ni)+e_ni，
则 A_nm=(1/D_n)Σ_{i:child(ni)=m}q_ni。
相同 child 的多个原子必须相加，shared node 的所有父贡献也必须相加。
固定外层期望给根bar μ；若外层是初始 G/H，根bar来自该层 q/D。reset V_n=V_m-c 的 child 导数为1，费用导数为-dc，并严格降低fuel；Stop的终端导数走真实 payoff。

节点局部参数导数固定 child 值后计算，之后以图 adjoint累计；不可既把完整 child 神经链包含在局部 b，又沿 A 再加一次。状态/encoder路径须通过同一 primitive依赖图传递，不能把 frozen child placeholders 的数学反向误作完整物理state反向。

适合分块 replay 的一阶 surrogate 是：
Σ stopgrad(ybar_i) fresh_y_i
+Σ stopgrad(logitbar_i) fresh_logit_i
+stopgrad(rbar) fresh_r。
精确同代cotangent与重放Jacobians一致时才等于当前一阶梯度；它不是新的训练目标，也不能对cotangent再反向以伪造二阶资格。

如未来训练 h/beta/rho/lambda，当前 profile ABI 不够。在固定 p,y 下必须额外包含：
∂hG=-beta(S-1)²/(2S)，∂betaG=-h(S-1)；
dU 的 dh 系数为 [∂hG+r-rho U-lambda logcosh(U)]/D，
d rho 系数为 -hU/D，d lambda 系数为 -h logcosh(U)/D。
这只是新接口推导，本轮未改旧源码或验证这些新参数路径。

## 9. 边界与最小可执行后继

softmax 有限 logits只覆盖概率内点；零概率可行方向、正部阈值等需要所选算子的明确边界合同。hard argmax、max/reset并列、硬codec和拓扑切换不能由本单根 autograd 自动解决。固定分支或唯一最优点的局部结论与一般方向导数须分开。随机选 kernel 的动作mixture也不能替代同时物理 exposure 的 joint increments。

可控生成 law 的训练与估计世界 law 的拟合不是同一保证：后者仍要独立的模型误差/校准条件。没有从 empirical training loss 到真实 law uniform bound 的捷径。

最小后继应先固定一个有共享参数、重复child、至少一次reset和非零law路径的有限图，在新namespace中同时保存完整primitive输入、value/law/rate cotangent、独立reverse/JVP和有误差说明的FD对照，并提供漏law、用q代ψ、漏reset、重复child漏加及generation错配等非no-op负例。之后再把同一接口接一个真实模型的小条件分支，保持旧checkpoint和固定数据参照，用完整同目标候选评价保留 ACCEPT/HOLD。方向区间相交只属必要关系，FD吻合也不是严格全局改善保证。

已有 global_law_gradient_v1 早已证明固定有限 law 的全局cotangent replay、不能把 minibatch NDU平均替代整law、固定generation及训练law须加路径等边界。本报告是针对真实训练源的接口核查，不把这些既有结论重新宣称为本轮新定理。

## 10. 保全状态

完整原工具返回和读集：MAIN_FC449899_TRAINING_INTERFACE_READSET。
结构化接口：MAIN_FC449899_TRAINING_INTERFACE_MAP。
原结果选读字段：main_fc449899_selected_actual_fields。
报告全文：MAIN_FC449899_TRAINING_INTERFACE_REPORT_ZH。

当前工作区离线，本报告尚未写成本地文件或封装ZIP。没有执行本地命令、项目/数学/模型函数、H、云任务或Git mutation；新actual=null。canonical owner reader 08fe 的未完peer和COS-B01 HOLD继续保留，没有给未读四模块、外installer或v1r1背书。

## 固定提交来源

- [entry](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/qualify_training.py)
- [experiment](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_experiment.py)
- [runner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_runner.py)
- [implicit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_implicit_ndu.py)
- [law](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_law.py)
- [cotangents](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_cotangents.py)
- [passes](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_passes.py)
- [models](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_models.py)
- [context](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/context_stream.py)
- [updates](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_updates.py)
- [direction](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_update_utils.py)
- [meter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_meter.py)
- [data](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_data.py)
- [hcsn](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/tools/hcsn/direct_stem_20261227/upstream/model.py)
- [evaluate](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_evaluate.py)
- [protocol](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/PRE_RUN_PROTOCOL_V1_ZH.md)
- [result](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/RESULT.json)
- [prior_theory](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_law_gradient_v1/theory/THEORY_SOURCE_ONLY_V1_ZH.md)
- [freeze](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/metadata/SOURCE_FREEZE.json)
- [source_before](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/SOURCE_BEFORE.json)
- [command](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/CHILD_COMMAND.json)
