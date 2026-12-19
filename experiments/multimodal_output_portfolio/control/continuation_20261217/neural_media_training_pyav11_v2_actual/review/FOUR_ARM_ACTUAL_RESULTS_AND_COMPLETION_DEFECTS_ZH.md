# 四臂训练 v2：实际结果、两项缺陷与后继范围
状态：实际元数据/有理证书独立复核；不是490件全量字节验收，也不是新实验准入。
本审阅仅Git全文、纯JSON/BigInt算术与手工推导；0 H、0模型/codec/候选源执行、0 exp/log重算、0 ref修改。冻结九源、参数、预算及旧指标完全保留。

## 1. 原件与有效结论
实际run_01来自任务ndu-neural-media-typed-v2-train-pyav11-v2，job1a28d2f4e89-774e-7b10。ROOT报告正常succeeded/0；本审阅独立读取以下三正文并核Git/SHA/bytes：
- parent ad6a4e36a29edb21b194dd6fa03369b746314967，10224 B，SHA295d74c13a574bcaf6f0fc18e2aafb1eccd02f71103d438baf3def930bf65bd0。
- manifest 67200badc908a2a83c1e7012fbfd2b0eec849225，73126 B，SHAdb4123b1089bc401c197baf2f8df2ac7a38b98d1fc1dff754eda485acfa1fee5。
- verification a10e18f7a65a0c369099dd43d66de9cee22f4c74，118168 B，SHAaacaa495e00d7d8335d4868d5f85e7b798c3758d051187315890e25102e01d57。
另取得14诊断路径的9个unique正文：三份oracle、共同eval_initial、三份eval_final和joint第一个train packet两棵树。逐字身份在附带INDEX；没有从相同名称推断正文相等。

全部16 proposal实际commit。joint_gated与joint_ungated四轮candidate/retained checkpoint SHA完全相同；本次未触发hold，所以结果不能证明门相对无门带来收益。三种gated方式的实际接受遵从同一true-byte CE证书，而factorized仅改变proposal surrogate；不是把实际生成law因子化。

下表CE是Q32量化reward的严格区间向外显示到18位小数。初始各臂相同：[0.091735445158040993,0.091735445158040994]。下界列已扣两law总量化误差2^-32，是真实未量化有限分布CE增益下界，不是均值估计或总体置信区间。

| 臂 | 最终Q32 CE向外区间 | 对初始真实CE增益下界 |
|---|---|---|
| joint_gated | [0.102483814186058160,0.102483814186058161] | ≥0.010748368795186522 |
| joint_ungated | 同joint_gated | ≥0.010748368795186522 |
| static_gated | [0.102483814185255346,0.102483814185255347] | ≥0.010748368794383709 |
| factorized_gated | [0.102483846876787991,0.102483846876787992] | ≥0.010748401485916353 |

最终双向证书给：
- factorized−joint/ungated ∈ [0.000000032457899187,0.000000032923560475]，严格正。
- factorized−static ∈ [0.000000032458702000,0.000000032924363289]，严格正。
- joint/ungated−static ∈ [−0.000000000232027831,+0.000000000233633458]，跨0。不能声称输出反馈在这次有限任务胜出。
- joint/ungated同参数与同实际输出身份；数值门的±2^-32范围不能反向解释为它们真实退步。

verification记录32件代表text.txt全部0 B/空SHA。四模态联合CE上升不等于四模态都完成内容学习。四臂名、共有起点、同8 train/8 eval、四次proposal预算可比；static只屏蔽反馈，并非固定动作日程。详细静态范围见既有97d46477237151561892158ba6ca2efe2a1d53a6，不能用旧静态pending措辞覆盖本次实际数据。

## 2. 执行成本与接收范围
child wall269.3124369131401 s、CPU253.32561900000002 s、峰RSS543780864 B；parent aggregate CPU255.835763 s、出版前elapsed271.4286467488855 s。来源verification.actual_cost与parent原件；无逐臂计时，不能排定autograd/17,024次decode/28区间的墙钟贡献。
parent passed/group_absent/all_admitted_originals_after_verified均true；科学子产物485。根manifest列489并加自身共490，声明原字74105304 B。这里仅对索引/已收关键正文核对，未把整490体积当作本审阅已全部接收。

ROOT后续内容寻址收件可以保留每一路径before/after观测与完整原manifest，将相同(size,SHA)的277个unique原字映射回490路径。复用的是已核相同内容；不能据此声称2461传输parts都已收到、各目录从未有extra或全集合为原子快照。该收件方案不改变科学运行。

## 3. 缺陷一：请求覆盖/内容完成没有进入合法终端
源码codec7f2c83f45169bc53bdc63029402d00bc070f9ceb:60–64在首token为256时emit空bytes；92–99把空UTF-8视为valid；165–181对非空固定target给空text质量0，但联合quality为Σq_m/8+min(q_m)/2。
这没有数学算错：其含义就是允许三个数值模态补偿text失败。若某叶text为0，则即使另外三模态各1，联合Q仍可达3/8；最低费用5/32下该叶reward仍可达7/32>0。不能用正reward或提高整体CE证明文本完成。

tree15d0c6b38aeb922751cbaf5d9e2ab8a167adfa16:35–48给全部五动作至少一个count，包括STOP；83–113无completion条件就加入STOP和H=2终端。初始四次head调用只证明“曾尝试四种输出”，不证明每个请求模态已完成。
因此这是与“四模态实际内容完成”要求不匹配的目标/可行域缺口；严格区间计算与接受方向本身没有因此失效。

### 3.1 已收P06_02两树的精确诊断
原件initial c9b3f818effdf4a1c7198a76eb8ce0619f84a572、round01 2dd7adab66717a2f25e190e27e3714aae63c5a67，target四SHA相同、73条路径/每叶payload索引顺序相同。
| 字段 | 初始 | round01 |
|---|---|---|
| 全9节点counts | [4,3,3,3,3] | [3,3,3,3,4] |
| depth0/1/2 mass（分母1024） | 192/156/676 | 256/192/576 |
| E[fee] | 1069/4096=0.260986328125 | 1/4 |
| E[joint quality] | 约0.365129710622101241 | 约0.365129755614554606 |
| 19个text emission | 全空、quality0 | 仍全空、quality0 |

E[fee]精确下降45/4096=0.010986328125；E[Q]仅上升1215730875233/27020773136793600000，约4.4992453364e−8；E[reward]增加约0.010986373117453364。这里的期望是对这一个已存73叶law的精确线性统计，不是重新算CE，也不能把单context分解冒称全部8-context entropic gain的因果分解。

初始policy_w/b为0，五个F32概率相同，integer_policy把11个额外count的并列余数优先分给action0。因此初始text获4、STOP获3。首轮STOP略增后额外count转给STOP，即使神经连续步很小，整数law也产生固定跳变。这个台阶有已存九节点counts直接支持。

固定均匀73-path权重（故排除policy reweight）时，首轮四模态质量变化分别为：
text=0；image=23/1822780800（约1.2618083315e−8）；audio=1133/17417946912500（约6.5047850e−11）；video=59/343111680（约1.7195567344e−7）。
这既保留确有微小实际内容变化，也明确text没有改变；不能把整个首轮纯说成参数无效。

## 4. 缺陷二：可微surrogate与真实byte/EOS目标的梯度错配
model91620b4daa31f7d36a7846b03a01f93424516f66:128–172使用text cross-entropy经1/(1+loss)、softmax期望byte反馈以及连续policy概率；真实tree使用argmax→首EOS截断→UTF-8有效性→编辑距离、真正decoded feedback和整数count。数值head还经过PCM/RGB量化。
特别是soft_feedback把64位置的期望byte都纳入均值，并把EOS表示为0；真实空串feedback是15个0+valid1。它不是“真实EOS长度分布的可微期望”。梯度只属于写明的代理函数；代码已正确将actual_serialized_objective_gradient_claimed=false。

两棵实际树中，每模态19个head F32 SHA全部改变；text的19个raw SHA却一个都没变，全为空。image8/19、audio19/19、video5/19 raw SHA改变。这是实际梯度更新未跨text硬选择边界的直接证据，不只是假设。严格接受仍然能靠少付费用而通过，所以仅增大同一标量目标的证明精度无法修复内容完成缺陷。
本次结果的解释是“两者都有”：可行域/目标允许未完成文本，且代理梯度对硬EOS/量化存在实际未跨越的死区。不是严格CE证书出错，也不是已有模型源中向actor泄漏target；target仍只用于proposal训练与独立评价。

## 5. 实际oracle与全局误差缺口
每份实际oracle有8个root和56个continuation，共64行。全部三份的每行STOP上端点严格小于其余四动作下端点；该判断仅比较保存的有理端点。它们的T16=(ΣQ+11minQ)/16算术及root加权汇总逐行核同，未重算exp/log或重新求解树。
真实未量化CE regret上界（向上取18位）：
- joint及ungated ≤0.071091505470335549；
- static ≤0.071091505471042589；
- factorized ≤0.071091513288814834。
这说明这次已定义的“固定generator、每动作count≥1、完整公开历史可独立选策略”的放松诊断，不是共享神经policy或decoder全部参数的全局误差保证。三个generator各有不同放松目标，不能按这三上界直接排序全模型最优性。

还有明确的不可实现性边界：放松各行最优给STOP count12、其余各1。真实policy logits范围在(−1.5,1.5)，所以p_STOP<e^3/(e^3+4)<27/31<10/11。11p_STOP<10，原largest-remainder加base-one最多给该动作11，达不到12。因此本次oracle最优菜单至少这一步不属于真实bounded-logit actor类。不能把约0.0711当作已证明可以由原policy神经参数追回的收益。
同时，没有外层generator全局上界、自然总体误差或真实部署收益保证；这三个缺口在实际报告false/null字段中保留。源码层面仅有有限分布接受证明和固定generator放松上界。

## 6. 两种可检验后继：改合法域，与改proposal/接受分开
这是新版本设计，不改旧运行、旧指标或删除任何对照。未获得后继执行授权，尚无新science结果。保留同一bank、训练/评价拆分及旧九源为历史；所有新增目标、字节规则、候选数和资源须在看新eval前冻结。

### 方案A：让“请求完成”成为真正的合法动作/终端条件
给每个请求模态保存公开、target-free的状态：
C_m = 已生成 × decoder有效 × 内容完成。
对当前固定text，内容完成至少要求实际decoded UTF-8非空且长度1..63；数值模态要求实际codec的固定shape/格式有效。不要未经任务定义便把静音/单色一律当无效；“自然语义充分”仍需单独quality标准。
- STOP仅在所有requested m的C_m为真时合法。refine只在remaining>0时有定义；动作合法性由实际已解码bytes与请求mask计算，不能读取target、video_id或隐藏innovation。
- remaining=0仍未完成时，必须明确记录失败终端，或把整个候选判不可行；不能丢掉它的概率质量后重归一化，也不能偷偷延长H=2。
- 原五动作count≥1会强制非法STOP有正质量，故必须同步改合法菜单量化：s=|A(h)|，合法动作每个先给1，其余16−s按归一化的合法概率largest-remainder；非法动作count=0。A非空、总16。全五动作时精确回原公式。
- 若保73路径作诊断，零count路径仍明确记录为未入law，strict_batch仅把正count叶交core且核总8192；若剪枝则需完整可达覆盖证据。失败终端必须保概率。e51核心不因这个菜单改变而放宽任何数值域。
- oracle必须按每个公开历史相同合法菜单改为T_(16,A)(Q)=[Σ_(a∈A)Q_a+(16−|A|)min_(a∈A)Q_a]/16，不能沿用无条件“+11”或把不合法STOP当最优。
- 同历史共享actor还应包含或可唯一导出相同completion状态；不能将评价target藏入合法菜单。

最小实源码范围：codec新增纯decoded完成谓词；tree的node量化/STOP与horizon处理/strict_batch零质量编码/对应oracle；worker新增不可行候选记录与版本化schema。模型参数尺寸与encoder可保持不变。若要保证从初始就存在可行text，还需显式decoder约束或新proposal；禁止仅把EOS首位屏蔽说成UTF-8/语义都已解决。原73固定叶、计数、28评估和输出上界此时都须重新证明，不能声称无代价兼容旧合同。

可检验不变量：每个正概率STOP必满足完成；每个H=2终端明确完成或FAIL；合法概率和=1/整数和16；任何FAIL概率不丢失；公开同历史合法菜单/actor相同；所有targets只在proposal/evaluator可见。这些是证明完成约束进入law的必要证据。

### 方案B：保留旧73路law，先修“soft改善即可学好内容”的错误推断
较窄可执行方向是在worker实际接受处加入一个独立的内容门，并为model的proposal增加显式EOS边界候选规则：
1. 固定μ为同8个train context×相同73条完整action/innovation路径的均匀分布，μ不随candidate policy、STOP概率或实际选中路径变化。仍构造并真正decode每条路径。
2. 对实际serialized bytes定义每模态G_m(θ)=Σ μ(x,path) q_m(θ;x,path)。用已产生的精确Fraction质量直接核，禁止用soft_quality替代。
3. 接受必须同时满足：原true-byte联合CE严格提升门；所有检查路径的请求内容完成；四个G_m各自严格提升，或各自超过事前固定δ_m>0。若要声明四模态共同进步，就不能只要求平均提高。初始文本为空的旧结果继续保留，不把它补写成可行。
4. μ支撑和分母不变时，只改policy独占参数、h/head/codec与路径输入保持不变，则每条bytes/G_m完全不变；任何严格内容提升条件都不可能通过。soft logits变化但所有实际bytes不变，同样不能通过。因此纯STOP/费用转移和纯代理死区都不能冒充这类接受。
5. 此条件可能没有可行候选；严格“hold/未完成”是合法结果，不能为得到正结果事后改δ、换eval样本或加隐性训练轮。

这里可先准备真正最小差分：worker.batch保留old/candidate完整tree引用；commit前调用纯Fraction内容门，decision保存完成违例和四个μ质量/差值；原tree.improvement、codec、empirical与fixed generator不变。加字段会增加输出，须重新核余量，不预称原96MiB可装。新checkpoint/bank历史链继续独立绑定。

但单加门只会拒绝本次退化，不保证能学到新text。proposal的窄可检验修复应另行固定：使用共享head训练损失中的EOS首位置margin/真实长度一致的soft反馈，或固定有限步长列表的边界跨越候选；所有步骤仅用train target，不以eval选择。真实argmax/EOS/UTF8仍由同一个实际decoder判定，直通估计或soft梯度不得称为实际byte函数梯度。若采用多个候选，必须把额外梯度、真实tree/区间调用和文件计量列入新预算；不能保持“16 proposals”声明而私下多试。

严格可检验的两项效果分别是：(A)非法终端不再是可接受输出；(B)只有实际内容改善与CE改善的交集可被声称接受。二者不保证自然语义充分或优化必定成功。优先级建议先固定A的公开完成定义，再选择B的事前内容阈值/候选规则，最后编完整新源；不能用单独调费用系数修复合法域。

## 7. 数值与证明层级
本报告实际核的是已输出证书、来源与代数一致性：692项原verification/manifest/链核，另1223项诊断JSON端点/每叶quality-fee-reward/Q32误差/质量总和核。没有重新运行empirical_enclose、oracle求解器、neural forward或codec。存量未保存的17,024完整prefix媒体不能从SHA还原。
独立静态interval互补peer58b7a66600cfce8ad5627506e5e966876daecb18覆盖e51全文与接受/放松接口，不是实际数据验收。其结论与本报告一致：真实门ΔCE_lower>2^-32方向正确；fixed generator放松不是共享NN/外层generator/自然总体的全局最优界。

实际不利结果应保留：无gate胜出、无已证反馈胜出、factorized surrogate微小胜出、代表text全空、单context大部分期望reward改进来自费用、放松菜单偏好STOP。这些事实限定结论；不抹消此次完整工程执行、真实byte评估和严格有限law改进。
