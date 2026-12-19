# 冻结四臂训练：准确结果字段、有限 NDU 接受门与设计边界
审阅者 runtime_compute_v2。全文静读、人工推导、纯文本/身份核对；0 候选执行/AST/Torch/codec/梯度/区间函数/H/ref。
结论：未找到推翻下述有限目标接受门或固定 generator oracle 上界的数学反例。确定的设计限制包括 hold 后重复同一提案、代理梯度与实际目标间没有下降保证、控制臂含义有限、没有全参数全局最优或自然总体改善证明。

## 1. 依据与状态
全文：worker f6e0d6c34c785af1c5bcb9ad8aa2d7ff1f9f60cb（453行）；model91620b4daa31f7d36a7846b03a01f93424516f66（209）；tree15d0c6b38aeb922751cbaf5d9e2ab8a167adfa16（259）；codec7f2c83f45169bc53bdc63029402d00bc070f9ceb（194）；empirical e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40（242）。共1,357行，SOURCE_MANIFEST e3c5e4d2685bbb7696bb94e24d880c0a88d23baa。
父门 ed4dfe3c96cda35c0fdf011c061f16ffbaa76eab 的 namespace/inspect_child/发布段实读；执行通过明确不要求正科学增益。
已实际Git读RUN cbc3e293930533ef7fd97b086ba9da778941ada6（5943B/SHA cc9d01e8af35185bca2236a8f7db60b20c092c8d43bebfe7454e947a5418ac8c），唯一task_root逆替换精确恢复c4b5d23aea2e21cae124082aae5083aac08285b4，九源不变。
ROOT报告：旧job1a28d2b04cf-774e-7ae6在child_started=false时因十个CAS旁侧锁拒绝；后继job1a28d2f4e89-774e-7b10已正常success0，完整科学原件尚在接收。本审未独取这些H原件，不据终态预填任何臂的正增益。
静态namespace期望3 control + RUN + SOURCE_MANIFEST + 5 science＝10文件，排除run_01子树；未见集合生成错误。后继新TASK/无旁侧锁写入与原严格门相容。

## 2. 实际数学目标
四模态实际解码字节评分q_m∈[0,1]：文本是字节编辑距离，非法UTF-8/EOS得零；图像/视频是字节MSE，音频是PCM16 MSE。它们是固定数值代理，不能当自然语义质量评审。
Q=(mean(q)+min(q))/2=Σq_m/8+min(q)/2；深度d=0,1,2费用10/64、15/64、19/64；r=Q−fee∈[−19/64,27/32]。费用是固定tariff，不是实测CPU秒。
每context强制初始四模态输出，再至多两次refinement/STOP；每次refinement的两点创新±各概率1/2。没有学习初始四模态是否生成或encoder调度。
实际F32 policy字逐字转Fraction、归一化，largest-remainder分11份再各加1：五动作k_a≥1、Σk_a=16；实际law不是连续softmax law。
一树73叶=1+8+64，76媒体输出=4+8+64，9 policy。根STOP count64k_4；一跳STOP 2k_aℓ_4；二跳k_aℓ_b。
人工核：64k_4+Σ_aΣ_σ[2k_aℓ_4+Σ_bΣ_τ k_aℓ_b]=64k_4+64Σ_a k_a=1024。八context等权混合584 atoms/count8192，重复bytes仍保留相应概率质量。
实际反馈是head→emit bytes→strict decode→16统计→advance。build_tree不收target/ID/evaluator，评分在整树生成后；同公共h/mask、动作和输出bytes必同actor，隐藏创新符号不直给policy。
η精确1（F64 3ff0000000000000），continuation全零。CE=−ln E[e^(−r)]，自然对数；不是log2或Monte Carlo置信区间。

参数数人工核：adapter12,304 + flow1 1,440 + flow2 528 + policy115 + 四heads 47,808×17=812,736，合827,123；训练此adapter/state/policy/heads，不是冻结744,371,488参数encoder。

## 3. 四臂可比性
| arm | proposal surrogate | 实际反馈 | commit | 正确解释 |
|---|---|---|---|---|
| joint_gated | 连续soft-policy joint | 解码真实生成bytes | 严格联合CE门 | 固定训练bank的被接受步改善 |
| joint_ungated | 同joint_gated | 同joint_gated | 恒true，仍记录同batch gate | 独立四轮未门控轨迹；分叉后不是逐轮同checkpoint反事实 |
| static_gated | joint | advance输出反馈16维归零 | 同联合CE门 | 无输出反馈；仍依赖context、动作、预算，非固定动作序列 |
| factorized_gated | mean_m exp(fee−soft q_m) | 同joint | 仍同联合CE门 | 提案损失消融；实际共享生成law没有被独立因子化 |
四臂同初始权重、八train/eval context、四提案、树/动作预算、评分、费用和η；源码强制四份train_initial/interval_input.json SHA相同。
最终generator已各自改变，final pairwise比较整条训练方法；不能称固定同一generator后的纯policy因果收益。
相同proposal/tree数是相同计划工作量，未有逐臂完整wall/CPU计量；中断时不得补称所有臂完成等预算。

## 4. 接受门人工证明
codec.q32为Fraction最近舍入，逐叶误差δ≤2^-33。CE的单调性与现金平移给|CE(r)−CE(r_q32)|≤δ；这对新旧law分别成立，不要求概率相同。
若old区间[L_o,U_o]、new[L_n,U_n]，真实未量化差至少L_n−U_o−2δ。tree.improvement正返回此值，并仅在L_n−U_o>2^-32时strictly_accepted=true。
因此三个gated臂每次commit严格提高固定八训练context的真实序列化评分CE；hold不变。已接受步下界求和给最终训练差下界；零accept不能写成改善已发生。
hold不证明变差，可能相等、微小正改善或界未分离；ungated gate=false也不证明退步。确认退步可用反向门，或U_new−L_old+2δ<0。
核心192-bit外向整数格点；exp的40阶偶数交错截断减2^-41/41!尾界，之后正数平方；log的96项atanh展开加9/(4·193·3^193)尾界。人工核符号/尾项方向/交集/η=1输入域；enclose还强制CE宽≤2^-100。
partition_interval以该batch最小payoff为center，不同batch center可变；直接比较该字段错误，须比较ce_interval或恢复共同中心。实际gate正确比较CE。
“全局”只可指固定八context和全部rollout atoms的联合风险目标；不是全参数优化、自然总体或任意代理梯度步的下降保证。

## 5. 固定generator oracle
oracle只用最终八eval context的固定generator实际叶奖励表。同(h0,mask)为根组；后续同(h0,mask,action,真实bytes)绑定，隐藏context ID/创新符号不分组。
五动作T_16(Q)=(ΣQ+11min Q)/16，因为每动作至少1/16，线性partition把余11/16给最小Q是该菜单最优；相同公共历史按条件context/创新质量加权，不独立优化隐藏ID。
中心−1令z=e^-1 E[e^(−r_q32)]，共同缩放抵消。lower_relaxed_scaled_partition=L≤relaxation最优z，candidate_scaled_partition_upper=U≥候选z；故CE*−CE_candidate≤ln(U/L)，再加2^-32为未量化regret上界。
relaxation每公共历史可独立选合法counts且观察完整bytes；实际网络权重共享、仅16统计、logits有界。它比实际神经policy类宽，上界安全，但未证明最优菜单可被该网络表示。
上界小表示该固定generator/有限eval表距较宽policy relaxation近；大上界不证明候选差。不同臂generator不同，四oracle不是同一个全局基准。
oracle事后用eval目标评分，没有把这些目标交给生成actor、训练选择或代表样本选择；不因此得到population保证。

## 6. 数学/设计尚未闭合的目标
- 确定性hold停滞：propose没有RNG、momentum/optimizer状态或步长调整。hold后current/训练集不变，后续剩余轮重复同candidate/梯度摘要/门。四轮不保证四个不同搜索点。
- 代理→实际目标缺桥：soft文本cross-entropy、soft feedback、连续policy与实际UTF-8/EOS/argmax、量化bytes/counts、编辑距离不同。后者含跳变，不能用光滑Hessian梯度定理证明固定STEP=1/8改善；后验门只认证已计算候选。
- 更新步幅是数值配方：double norm/scale再F32乘减/clip的实际位移没有独立有理L2认证；global_norm_cap字段不证明实际浮点位移恰≤1/8。实际byte接受门不依赖这个命题。
- static不是固定schedule，factorized不是独立生成law。结果只检验实现的反馈/损失消融，不能证明所有静态或因子化模型必劣。
- 四轮没有覆盖827123维参数盒，无全参数凸性/收敛/最优误差界；固定generator oracle不能填补这个缺口。
- 八train+八预定participant-disjoint eval不是随机总体抽样；没有population误差界或自然语义改善保证。
- 全部17024次序列化的prefix payload没有保存：只有hash/size/反馈/quality和128代表媒体。完整checkpoint/target/source允许未来重生成，但那是新科学执行；现有摘要不等于全部原bytes被接收方独立重评分。
这些是更强科学结论的阻断/限定，不构成擅改本次冻结源或补跑的理由。接受门在它声明的有限目标内仍可有效，最终实际结果可能为全部hold。

## 7. 准确原输出路径/字段
以下相对TASK/run_01/calculation；A是四臂名，NN=01..04。Fraction pair是十进制字符串数组，interval端点是numerator/denominator字符串；读取不可经不安全JS Number。
| 路径 | 关键字段 | 正确结论 |
|---|---|---|
| initialization.json | seed/generator_before_hex/generator_after_hex/initial_fusion/parameters | 仅初始化RNG，不是轨迹采样 |
| checkpoints/initial.f32le + initial.layout.json | 原bytes；layout/parameters/static_output_feedback/sha256 | 共同权重起点；裸参数SHA不包含.static行为 |
| A/train_initial/interval_input.json | eta_f64_bits/atoms[].count,reward_q32_raw,continuation_f64_bits | 四臂SHA应相同 |
| A/train_initial/interval.json | input_sha256/atom_count/total_count/center/ce_interval/ce_width | 初始训练基准 |
| checkpoints/A_proposal_NN.f32le + .layout.json | 每候选完整参数/layout | hold也保候选；17是初始+16候选，不是17次commit |
| A/round_NN/proposal.json | objective/surrogate_value_f64_bits/gradient_l2_f64_bits/scale_f64_bits/gradient_commitment_sha256/gradient_blocks/old_checkpoint_sha256/candidate_checkpoint_sha256 | 代理目标与梯度摘要；无全梯度数组，无实际目标梯度证明 |
| A/round_NN/actual/tree_00..07.json | policy_nodes/payloads/leaves/first_branches/video_id/targets_sha256 | 离散概率、实际decode/quality、费用/reward/Q32 |
| 同级interval_input.json + interval.json | 精确584 atoms；ce_interval.lower/upper | 由输入SHA绑定该候选训练评价 |
| A/round_NN/decision.json | gate/committed/old_checkpoint_sha256/proposed_checkpoint_sha256/retained_checkpoint_sha256/strict_reference_input_sha256 | 下一轮old接retained；gated commit=严格gate，ungated恒true |
| decision.gate | new_minus_old_quantized_ce_lower/required_unquantized_margin/strictly_accepted/unquantized_ce_gain_lower | 第4节精确下界/阈值，非置信概率 |
| A/eval_initial 与 A/eval_final 下tree/interval | 与train相同字段 | 全部训练选择后评价同八held-out；train接受不保证eval增益 |
| verification.json.comparisons[] | arm/same_checkpoint_initial/final_checkpoint/finite_evaluation_pairwise/held_out_participants/natural_population_confidence_claimed/training_set_gate_guarantees_evaluation_gain | 各臂final eval减自身initial eval；两个范围flag为false |
| verification.json.final_arm_pairwise_comparisons[A][B] | improvement四字段 | 方向是final A−final B；共12有向条目 |
| A/fixed_generator_oracle.json | lower_relaxed_scaled_partition/candidate_scaled_partition_upper/quantized_ce_regret_upper/unquantized_ce_regret_upper/continuation_details/initial_public_groups | 第5节固定generator上界；不是全部神经参数最优值 |
| A/representatives.json | packet_index/leaf_index/count/selection_uses_target/files | count最大单叶，平手最小索引，不是quality最高或分布均值 |
| A/representatives/packet_00..07/{text.txt,image.png,audio.wav,video.avi} | 真实代表bytes | 每臂32件，共128件；不能代替全部树prefix原件 |
| verification.json | completed/input_and_source_postcheck_passed/rounds/final_checkpoints/counters/actual_cost/范围flags | 完整科学结果；completed不替代后续出版/父门/正常终态 |
| ARTIFACT_MANIFEST.json | files/verification_sha256/total_before_manifest/output_cap | 列484件含verification，不列自身；自身另外核原字 |
| TASK/run_01/{child_phase.json,parent_receipt.json,ARTIFACT_MANIFEST.json} | complete/group_absent；passed/child_result/usage；完整索引 | 执行/生命周期/原件完整性，不能当正科学增益 |
parent_receipt.child_result.scientific_positive_gain_required_for_execution_pass 明确false。
verification.json 必须继续保持 foundation_encoder_trained/pretrained_decoder_used/natural_population_improvement_established/full_neural_global_optimality_established/deployment_accepted 全false。
oracle.shared_neural_policy_optimality_claimed/outer_generator_global_optimality_claimed 为false；population_error_bound=null。empirical报告candidate_accepted也恒false，实际选择发生在tree.improvement。

## 8. 收件交叉核与成本热点
1. 先闭正常终态/父门和完整490件或真实失败prefix，再解释科学字段。旧namespace失败没有child结果可以拼入后继。
2. 16决定严格四臂×01..04；old→retained→next old、proposed、final_checkpoints与实际参数bytes逐项闭合；static同时看arm和layout。
3. 每树73叶/1024，每batch584/8192及inputSHA一致；保存的Fraction质量/费用/Q32可纯数据核，但不替代未存媒体bytes重评分。
4. gated每个commit确切lower−margin>0；hold/ungated按第4节解释。最终eval/pairwise方向与同八participant集逐项核。
5. 完成应见16 proposals、224 actual trees、28 strict batches、4 oracle、17 checkpoints/56,244,364B、128代表媒体。17024 emissions/decodes、2016policy、16352leaf scores是实际枚举树scope，非全进程所有调用仪表。
6. load_bank另有128次input/target decode；surrogate另有16×8软树，不能混为已序列化媒体，也不能把树计数当全进程调用总数。
7. 热点候选是Python payload量化/封装/解码/feedback/MSE与编辑距离、完整软树autograd、28批严格Fraction区间、4份oracle、checkpoint/JSON写入及fsync。静态计数不能排出它们的实际耗时名次；actual_cost/child_phase/输出prefix才是实况。
8. 若hold导致重复提案，候选树/interval/gradient可有重复内容，源当前仍重新计算；是否未来合法memoize应以完整参数/静态flag/bank/source/费用身份为键另审，不能对本次偷偷跳算或改计数。
9. ROOT报model.py106的requires_grad tensor→float警告对应checkpoint有限/边界检查float(value.abs().max())，源码确有该表达式；这不是静态推出的异常或全目标梯度调用，应保child.stderr原字，不隐藏警告，也不将其猜成主要耗时。
10. 若600s/480CPU实际失败，应以child_phase/正常终态、最后完成文件及实际资源原件定位，不先加预算、改种子/步长或补称未完成的臂成功。当前ROOT已报告正常success；各臂实际数值仍需原件。
本报告不修改冻结九源/原预算，也未执行任何科学复算。独立区间互补peer若之后完成，应作为新增范围原件附入，不冒称本报告已经包含他人的尚未完成结论。
