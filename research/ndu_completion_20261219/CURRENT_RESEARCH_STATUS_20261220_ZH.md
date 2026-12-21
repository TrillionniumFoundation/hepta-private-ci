# Encoder、联合生成过程与全局 NDU：合并后的研究状态

本轮审计按会话日期2026-12-20（America/New_York）标识；原始执行记录与文件名保留工具提供的UTC日期。本文统一说明原目标、当前代码、实际实验与剩余工作。

## 当前增量：真实联合训练完成，部署模式出现反转

三seed、四臂、每臂600步的训练完成 **12 fits、7,200次真实更新**。joint同时更新encoder、生成heads、refiners与actor，初值、批次和预算预先固定。18策略在既有359条开发输入上完成108批完整概率律、6,462条实际路径及48组评分，训练／导出／评分／保存审计均实际exit0。全部结果已推0747d2b0，23份Git文件逐字节回读相同。[训练](joint_low_cost_training_results_20261221/TRAINING_RESULTS_ZH.md)、[全部验证](joint_low_cost_evaluation_results_20261221/RESULTS_ZH.md)、[保存审计](saved_audit_results_20261221/REPORT_ZH.md)。

| joint相对对照，三seed同输入先平均再配对 | stochastic ΔJ | greedy期望 ΔJ | actual样本 ΔJ |
|---|---:|---:|---:|
| actor_only | +0.003286944543 | +0.002623324034 | −0.006757244308 |
| generator_only | +0.000191102176 | −0.000092659739 | +0.001035917147 |
| static_T | +0.012569184116 | +0.012745330153 | +0.023754053626 |
| initial_dynamic | +0.003835215367 | +0.003447031065 | −0.009293172305 |

随机期望中joint相对generator_only的质量只增加0.000080401408，seed1103净值差为−0.001226011708。359输入此前已使用，不是新holdout；旧18份HIA资格不覆盖新权重。保存审计通过381,881项检查，由评分器作者另行实现，明确不声称作者身份独立。

已证明完整轨迹差界`TV(Pπ,Pg)=1−Pπ(A_g)=E_g(1−W)`与`Jg≥Jπ−1.04208·TV`，显式STOP计入事件。对已保存律的唯一检查覆盖4,308个输入策略组合、21,540个指标界和16个跨模型比较，exit0。joint−generator_only的pooled界半径约0.0533956，不能由0.0001911的随机增量推出greedy改善。[差界实测](stochastic_greedy_gap_results_20261221/RESULTS_ZH.md)

完整单轨迹梯度为`E[A+F S]`，同时包含连续载荷路径导数、token／actor score及encoder／confidence进入actor的链。独立双轨迹LOO保持无偏；普通value baseline可能增大总方差，自含batch均值会偏置score。唯一Fraction资格通过1,362项断言、53条完整记录，负控全部保留。[理论](trajectory_gradient_20261221/THEORY_ZH.md)、[资格](trajectory_gradient_results_20261221/RESULTS_ZH.md)。selected-only Torch实现与3×3×600候选预算已先发布7dcca0e8，正式Torch资格／训练仍在推进；下界上升不保证greedy上升。[设计](selected_trajectory_training_20261221/DESIGN_ZH.md)

## 已完成：18个真实HIA actor与五尺度F64转换

18个旧96×3 actor完成36次构建、4,104次整数调用及792条实际路径，55个受管阶段和outer均exit0、最终ECHILD。1,318次已访问状态选择与同菜单三个参照一致；仅两个既有训练输入，未访问I／IT或实际F64回退，没有新增质量／速度数据。独立保存审计通过2,920,269项检查。[结果](low_cost_control_20261220/quantized_actor_native_results_20261221/RESULTS_ZH.md)、[审计](low_cost_control_20261220/quantized_actor_native_audit_20261221/INDEPENDENT_AUDIT_ZH.md)

原始binary64→RNE i64五尺度资格完成84,035次调用：43,250成功、40,785声明拒绝，完整u64状态和owned-buffer字节全部核对，全部受管退出0。独立Fraction重审通过1,135,895项检查。[结果](low_cost_control_20261220/raw_f64_scalar_results_20261221/RESULTS_ZH.md)、[审计](low_cost_control_20261220/raw_f64_scalar_audit_20261221/REPORT_ZH.md)。96字段融合核声明24目标、32,236次调用的计划；新ROG Python3.12.3／GNU ld2.46已先冻结，原C1保留，目前尚未编译或调用融合核。[协议](low_cost_control_20261220/raw_f64_actor_native_20261221/BUILD_PROTOCOL.md)

以下保留研究历史；阶段内“当时尚未”不替代上述当前结果，旧失败和未知终态也不因后继成功而改写。

## 前一阶段：合成HIA整体资格与真实格式准备

固定Hepta a2bc7的合成整数核已通过预发布v2 wrapper的唯一新运行：outer/driver均exit0，最后waitid为ECHILD、observed=[]、output_complete=true。两次build、437次native调用（399正常借用、26预定拒绝、8正常标量、4预定SIGABRT）符合声明。科学五源、Core、425行案例和.o/.so与v1相同；旧v1 inner passed0/outer failed1完整保留。新结果发布于d35f447，独立保存结果审核483项一致，继承既有122,953项算术检查而未再运行核。[v2结果](low_cost_control_20261220/hia_direct_actor_qualification_v2_results_20261221/RESULTS_ZH.md)、[独立审核](low_cost_control_20261220/hia_direct_actor_qualification_v2_results_20261221/INDEPENDENT_REVIEW_ZH.md)和[v1历史](low_cost_control_20261220/hia_direct_actor_qualification_results_20261221/RESULTS_ZH.md)。正常完成收尾不扩展为任意超时后代终止保证。

真实raw/pre×三个seed×三种arm共18个96×3 actor的五份量化源码已发布7ac4d010。唯一weight-only prepare exit0、6.953646651秒，36个weight/bias数组，33项身份及freeze前后相同；没有样本、目标、模型推理或训练。18个profile原件发布923bf106，后继独立重算全部2,790候选（2,532可行/258容量拒绝），16,842项检查，尺度/误差/阈值/原F64 hex全部一致；审核及全候选表发布f08a4a3。[格式准备](low_cost_control_20261220/quantized_actor_profiles_results_20261221/RESULTS_ZH.md)及[独立复核](low_cost_control_20261220/quantized_actor_profiles_results_20261221/INDEPENDENT_REVIEW_ZH.md)。精确Fraction判据保证实数线性argmax，旧F64 softmax动作单独比较；预留576，实际native/F64收288或576并进入下一状态。该准备阶段当时尚未执行真实常量核；后继18个actor完整资格见当前增量，速度仍无正结论。

[原始binary64输入推导](low_cost_control_20261220/raw_f64_quantization_20261221/THEORY_ZH.md)与独立静态审阅已发布3662169。声明域内可用现有Core整数位指令精确重现RNE(2^s x)，包含有号零、次正规数、最近偶数中点和原始字段域。修正blind one-hot例外及state/blind末三列零的静态遗漏，修正前未运行。后继转换实现、原生资格和公平耗时对照分别取得证据。

03:04–03:07 America/New_York的有界GitHub核对显示，指定4da4/ebf历史blocking run均已cancelled，各6取消/7跳过，steps为空；实际排队与取消原因unknown。main固定7e6060e2的blocking push仍queued，保护配置所列CI required/Architecture required没有精确main成功记录。源码允许同分支并发取消，不等于掌握本次取消操作者。本地2bc必要包通过保持原范围，未触发、重跑或修改GitHub门禁。[CI观察](ci_queue_review_20261221/REVIEW_ZH.md)发布于2e627b6。

## 已完成：虚拟预算修复与完整合同检查

已实现固定训练参考预算坐标、保留真实预算准入/mask/STOP责任的修复。全部θ、φ冻结，复用train/validation，零参数更新。先发布0a19089源码，资格及五个正式阶段均首跑exit0，正式阶段108.258秒；结果、全部负值、图与独立审计发布于142c02f。validation、pre_confidence、三seed及每MAC价格5e−6下，B=9,568相对static的平均ΔJ由−0.083841749245变为+0.015310011665，B=14,496由−0.003074704026变为+0.015272304199。[完整结果](low_cost_control_20261220/virtual_budget_results_20261221/RESULTS_ZH.md)

新增357,813个动态输入律、37,695条实际路径、266,694次Linear调用和57,657次actor决策；完整菜单的86,220个输入律、8,616条路径共同字段等于旧18k。330个相邻同菜单转移逐元素相同，独立审计6,315,815项检查通过。B=8,992仍存在费用缺口；主价格仍有7个菜单扩张负均值转移，全部七价格仍有34个三seed平均的新旧坐标负比较单元，均保留。[独立审计](low_cost_control_20261220/virtual_budget_results_20261221/INDEPENDENT_REVIEW_ZH.md)

完整原件170,676,524 bytes、873成员，SHA256`7ce94dc5549a9dd5e917a8544be405d18e59a8e17f916e768323aa8a3d5afdbe`；独立离线复现包90,465,660 bytes、458成员，SHA256`5bed350c267d1ff41a9303681a8a6f269a52b5cba26759680f63d486d2b7efd8`。均已保存Library并逐成员核验，包含451项冻结依赖；制作归档未运行模型，便携入口未另跑。[归档清单](low_cost_control_20261220/virtual_budget_results_20261221/ARCHIVES.json)

新增[完整合同理论](low_cost_control_20261220/policy_library_embedding_20261221/THEORY_ZH.md)分别证明条件输出规律嵌入、固定合同库的预算价值单调性和同时有效区间下的有费用改进判据。新增成本不因输出等同而消失，付费判断后回退也不等于免费旧策略。先发布源和冻结身份，再唯一执行3,408个精确有理数案例、14,960项断言，全部通过并保留六类反例；512个旧合同不可准入案例明确不适用。[结果](low_cost_control_20261220/policy_library_embedding_results_20261221/RESULTS_ZH.md)发布于0f58c1d，实际神经Q的区间校准仍需完成。

固定2bc源码的本地必要门禁也已闭合：原四项精确lib回归4通过，infer-core默认完整包125通过/1原ignored，agentd补齐相同版本codex前置程序后332通过/6原ignored，Bazel锁检查成功且diff为空。首次agentd的329通过/3失败/6ignored完整保留；没有修改测试或移植main后继LocalSet。独立审核核对163原件、22固定Git blob与完整流/terminal，1,478项检查通过。最新公开记录于7662afd，见[必要门禁结果](native_final_gates_20261221/RESULTS_ZH.md)和[独立审核](native_final_gates_20261221/INDEPENDENT_REVIEW_ZH.md)。本地固定源码通过不替代GitHub/main required checks。

## 前一增量：紧预算的账本通过，但冻结策略出现负收益

固定全部生成器和actor，零参数更新地复用train 1,078及validation 359输入，检查14个真实预算和7个价格。源码先发布于76e990，正式五阶段首跑exit0、合计112.613秒；完整结果与图已发布于d98c313。全部1,008个split×seed×预算×策略单元有732个可以完成、276个明确拒绝；525,942个320叶概率律与51,696条真实路径保留。实际338,040次Linear调用、55,595次actor决策全部符合预算；独立审计7,050,595项断言通过，没有重跑模型或目标评分。

同seed、同预算、每MAC价格5e−6下，pre_confidence相对验证集所选可行静态路线的平均期望ΔJ在B=8,992为−0.100886219012，9,568为−0.083841749245，14,496为−0.003074704026，16,992为+0.014831592047，18,000为+0.015272304199。全部预算、消融、负值和拒绝见[预算结果与独立审计](low_cost_control_20261220/active_budget_results_20261221/RESULTS_ZH.md)；它是复用开发输入的机制诊断，没有新增泛化样本。

两类原因分别处理：静态T完整费用8,992，低费动态T必须付9,568（含后续actor/STOP），因此7,328→8,992的相对骤降来自静态比较者升级，动态策略绝对J不变。另一方面，低费全部路线在14,496已可执行，actor仍因预算特征改变而产生不同决策。validation/seed3301在相同菜单的16,992→18,000转移中，平均J又下降0.00092070401335；不能用“更多预算必更好”替代实际策略检查。

下一独立修复明确分离训练时的虚拟预算坐标与物理账本：后者负责准入、实际mask和完成预留；固定坐标只在相同菜单范围支持路径不变论证，不自动保证菜单扩大后的效用单调。全部原始结果与执行/审核/首版图保存到91,082,928-byte完整包，SHA256`899596d8f4b119bfe47c000e6e65e7f9eba7d7b36fd594297d42bf1089cbc0b8`；另有645,376-byte便携重放包，54项依赖和62个成员均逐字核验。构建归档没有重新运行模型。[归档清单](low_cost_control_20261220/active_budget_results_20261221/ARCHIVES.json)

## 已完成：实际时间测量暴露控制开销

固定模型、全部3,823个既有外部公共输入和原生成随机数，执行四配置×三seed×四轮，共48个串行独立worker、183,504条正式路径；全部exit0，无超时、无重试。源码先冻结于80c6af8，完整结果、独立审核和科学图已发布于342cb84。输入在此前已经用于外部评价，重复计时不增加泛化样本数。

| 固定配置 | 平均wall ms | wall P95 ms | 平均CPU ms | 平均Linear MAC |
|---|---:|---:|---:|---:|
| 免actor固定T | 0.325272 | 0.576902 | 0.323348 | 8,992.000 |
| 原actor | 0.565828 | 0.909822 | 0.563231 | 12,064.000 |
| confidence F64 | 0.508282 | 0.973512 | 0.505757 | 7,427.044 |
| confidence HIA诊断桥 | 0.616433 | 1.132718 | 0.613533 | 7,427.044 |

confidence相对固定T少17.40% Linear MAC，却多56.26%平均wall时间，十二组成对运行中11慢1快。相对原actor平均快10.17%，但只有7快5慢；HIA桥比F64平均慢21.28%，8慢4快。全部运行间波动保留，没有把MAC节省写成真实部署提速。请求窗口包括生成、控制、非线性、状态、预算和trace，尚不含传输、持久提交、能耗或云账单；worker高水位也不是单请求增量内存。

HIA正式选择实际调用63,480次，含首请求/暖机64,052次；本次与F32参考及F64动作零差异，全部生成载荷、路由和MAC与各自冻结输出一致。独立检查未重跑模型、未读取目标，核对48个worker、全部费用和时间统计、12份完整图像载荷及其余轮的完整载荷摘要。诊断桥含转换、FFI和Python检查，此结果不能归因为裸HIA指令快慢。

事后将已发布同路径质量与实测平均时间组合，两个固定选择的`G−λ_time×time`交点为confidence对T约41.83、HIA桥对T约26.29效用单位/秒；这只是均值代入的价格敏感性，没有重新训练、重新择优或估计用户偏好。全套[费用结果与边界](low_cost_control_20261220/runtime_cost_results_20261221/RESULTS_ZH.md)以及22,703,912-byte完整原件/便携依赖包已持久保存，SHA256为`d20f7da5f39d533a6add76e25358178a38b98852547e6053e6b8791c2ef89f52`。

## 已完成：冻结策略在 3,823 个独立写者输入上取得正净收益

在读取新数据前已发布十个评测源文件、协议和全部 42 项模型/依赖身份。随后从官方 UCI 下载 optical digits，逐行验证旧 1,797 输入等于官方 `.tes`，新 `.tra` 全部 3,823 输入无旧集像素重叠、无内部重复、排除 0 行。官方说明两部分分别来自不同的 13 与 30 名写者；逐行 writer ID 不可得。三个生成器、九个 actor、评价器、归一化量和 validation 选择全部固定，外部数据上参数更新为 0。

完整 320 叶精确期望中，confidence 的平均 G=0.645590713485、J=0.608380166647、Linear MAC=7,442.109367；validation 选定 static T 分别为 0.637100815046、0.592140815046、8,992。平均 **ΔJ=+0.016239351601、ΔG=+0.008489898438、MAC减少17.24%**；三个模型均正。state/blind 两组仍为负。逐输入平均净效用下降 779/3,823；第 4 类平均质量下降，全部保留。

另实际执行五策略×三模型×3,823 输入，共 **57,345 条真正单路径**。confidence 相对 static T 的 ΔJ=+0.015480377140、ΔG=+0.007655597299。独立审计核对 437,212 次 Linear 调用、546,066,784 MAC，全部路径满足 18,000 硬预算；实际采样的第 4 类同时出现质量和净值下降。全新目录中七个阶段实际复现 exit 0，82.419 秒；重放不算新独立样本。

完整来源、先行冻结、保留的兼容性首次失败、全部策略和类别、逐输入分布、独立审计以及科学图见[外部写者结果](low_cost_control_20261220/external_writers_results_20261220/RESULTS_ZH.md)。这补上了该微型任务的新输入验证；自然四模态生成、完整递归偏好形成、全系统费用、逐状态校准和产品入口仍按末尾表逐项推进。

云请求核对已有九项具备provider终态与释放记录，原v4仍为unknown。纽约时间2026-12-21 00:01:05的唯一新正式资源发现已完成：六候选、零ready，Colab为AUTH_KEYRING_LOCKED、Kaggle为HTTP_ERROR，未确认当前配额或资格，未分配/提交模型作业。完整时间、来源、旧业务与新发现分别见[云资源核对](cloud_status_review_20261220/README_ZH.md)。

原生验证在固定733源码的真实运行中暴露编译错误，退出101、0 tests；b25修复测试依赖和私有字段的测试读取，并实际通过包含五文件的`just fmt`。原四项回归保持原容量、同步持久化、断言、单线程、零重试和60秒watchdog，后继运行状态仍须按固定源码的实际收据判断。

后续容量源码2bc9037改为当前请求局部暂存和增量pending预算，保留原fsync、容量与失败边界，新增五项回归；实际格式化已通过。固定2bc的`just bazel-lock-update`也已实际exit0，255.302秒，工作树clean、锁文件前后相同、diff为0字节，见[Bazel锁更新原件](bazel_lock_2bc9037_20261220/RESULTS_ZH.md)。依赖锁检查与原四项/完整包测试分开，修后测试通过状态仍以各自终态为准。b25编译OOM与最新main四文件变化见[原生恢复及main补审](native_recovery_20261221/README_ZH.md)。

## 开发阶段增量：真实条件控制已在固定微型任务上覆盖费用

本轮在固定 `main=dd25ea192c1be82044066706d38d894f74865ee6` 完成根及23个一级目录的完整递归清单，并读取全部5,833个远端分支引用；主线有12,636个文件、6,918个Rust文件，未含`.hia/.hepta`源码。任务相关主线和两条研究线的源码、实验、调用边界审阅见[当前仓库审计](repository_review_20261220/AUDIT_ZH.md)。完整树盘点与关键调用链审阅的范围在报告中明确，未用文件数量代替逐行证明。

新的实验固定三个已训练 joint-digits 生成器，比较同一96→3、288 Linear MAC部署类中的confidence/state/blind actor。先做九次原始坐标训练，再做九次仅用train公共状态统计量的坐标预条件化；每次600步，合计10,800次新更新，初始raw函数和批次成对一致。原始坐标的九个actor仍选择T→STOP，质量不变，仅降低控制费用；预条件化后的confidence三个seed则均超过validation选定的static_T。完整开发测试分布平均为：

| 策略 | 终端质量G | 净效用J | Linear MAC/输入 |
| --- | ---: | ---: | ---: |
| 原1,536 MAC actor，重新按validation选greedy | 0.628632514 | 0.568312514 | 12,064 |
| 原始坐标288 MAC actor | 0.628632514 | 0.580792514 | 9,568 |
| 预条件化confidence | 0.637801223 | 0.600227134 | 7,514.818 |
| static_T | 0.628632514 | 0.583672514 | 8,992 |

相对static_T，平均ΔJ=+0.016554620、ΔG=+0.009168708，Linear MAC减少16.43%。完整路径概率为STOP 59.0873%、T 40.7547%、TI 0.1579%；state和blind消融仍为负。两实验另完成合计10,800条真正单路径执行。新实验5,400条逐条审计了41,256次Linear调用和预算，实际单路径ΔJ平均+0.017804490。模型与指标、全部未选模式、负结果及原件见[低成本阶段](low_cost_control_20261220/README_ZH.md)和[预条件化结果](low_cost_control_20261220/preconditioned/RESULTS_ZH.md)。

这使“任何已执行动态策略都不能覆盖费用”的旧经验状态得到更新。结论针对冻结的数字文字/8×8图像生成器、固定仿射费用目标和已复用开发cohort；78/360个输入的三seed平均净值仍下降，不能把平均正值当作逐输入保证或独立泛化。已检查的误差界与部署收益分别记录。

理论新增公开反馈的信息状态 `(s,p,m)`：公开累计折扣时普通后验足够；隐藏相关折扣须保留物理后验p与折扣加权后验m。54个有限模型、12,690条完整公共策略的精确检查一致。另以包含观察、调用、等待等完整费用的条件Q建立有限矩形误差集下的稳健改进上下界，128个情形、8,192个歧义端点精确一致；高费守卫的负结果完整保留。见[反馈状态](feedback_belief_20261220/THEORY_ZH.md)及[改进判据与结果](policy_improvement_20261220/RESULTS_ZH.md)。

HIA有号F32排序适配器实际完成8,921次原生比较，零差异；blind greedy另通过完整有限状态图编译成静态路径，三份已加载执行的artifact每次省576 MAC，一次编译864 MAC，两次复用后开始净节约。见[HIA数值接口](hia_signed_scores_20261220/README.md)和[静态编译证明](low_cost_control_20261220/BLIND_COMPILE_PROOF.md)。这些分别是原生选择器与静态策略特化，神经tensor/GPU后端仍按其实际实现范围报告。

随后把预条件化三类actor的实际单路径决策接入同一HIA原生选择器：冻结F64 logits显式转F32，由原生返回值真正驱动分支。唯一执行3,240条路径、5,822次原生调用，0失败、0 F32参考差异、0观察到的F64局部动作差异；所有token、图像像素、路线、forced-stop和MAC与先前冻结导出一致。真实路线为STOP 658、T 2,566、I 1、TI 15、IT 0，全部满足18,000 MAC硬预算。见[实际HIA路径与完整原件](low_cost_control_20261220/hia_preconditioned_results/RESULTS.md)。这覆盖本次访问的状态与输出；转换、FFI和记录开销另记，神经层仍为NumPy F64，不将它记为神经原生化或速度提升。

pocket4新隔离checkout另实际执行了`just fmt`，终态exit 0，前后无diff；该命令的changed-file范围为空。完整收据见[格式命令范围](format_gate_20261220/README.md)，不据此宣称全仓Rust格式或测试通过。

下文保留此前合并、原生测试和云请求的历史来源。其固定快照结果不由新的科学实验覆盖，末尾完成判断已按本轮结果更新。

## 1. 判断及本轮实际工作

**方向可行：将多模态输入编码成联合生成过程的初态，在共享预算下动态决定生成、精修、切换通道、验证与停止，用完整任务的递归效用训练和评价。** 组合的对象是实际生成操作及其资源分配。文字、音频、图像和视频本身不能按金融资产权重直接相加。

仓库已有微型四模态重建训练、有限条件生成训练、真实冻结 Qwen 的约束与引导生成、一般递归推导、原生执行接口和 HIA 控制核。达到任务质量的四模态模型、共享状态、原始 NDU 偏好形成、资源控制与普通产品入口尚未全部连通，不能标记为原目标全部闭合。

本轮核对 aa7b639a 基线后，发现并正常合并两条更晚的独有研究线，保留双亲与原件：

| 已发布提交 | 实际内容 |
| --- | --- |
| [d3a255a7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d3a255a772679ec15acc583e0cf3e8652eb97834) | 恢复三个原始归档，重现冻结评分，复算资源二次子问题 |
| [08e867b7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/08e867b7e8d5bcc6e2830b0900eab9de59e29186) | 合并 resource-control 的 42 个后续提交，分别保留两次 QP 执行 |
| [da3f05d4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/da3f05d402d6946f52cc1aab73c442e5a0a50633) | 合并 adaptive-generation 的 45 个后续提交，包含生成、递归理论、HIA 和候选本地完成接口 |
| [0e7efa3b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0e7efa3b065d373d460e8558f753dafd0a2a0b27) | 新增生成机会、可用信息与 critic 误判损失分解，精确核对 35,638 个策略 |
| [e45bf2d8](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e45bf2d8372dd80fb203b633173da53d42a91e5a) | 新增完整 N 分支递归离散化核对、真实 tokenizer / processor 与冻结生产函数 CPU 自动微分验证 |
| [a0775d24](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a0775d24d484d5da9463324b5dbc9feeac4047aa) | 发布独立全树与跨分支审计、评分核对、最终研究源 285 passed / 1 skipped 的完整日志和前后身份 |
| [284a3f3a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/284a3f3a1845e7b03062aab2bdc3801dcfb31c7e) | 在执行前冻结真实小随机 Qwen3 的 CPU 接口协议及检查源 |
| [2b55a58b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2b55a58b305c3ade03786d8e1d0f8602ba96d284) | 正常双亲合并 main e833fb6 的 13 个提交，统一三类 journal 的恢复预留，补组合回归并修正 CLI fixture 顺序 |
| [7fc137fc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7fc137fc80b118c100da7fd0e87f6930f23cc8c1) | 发布真实 Qwen CPU 接口通过结果、原生格式化结果、主线特性审阅及六个固定历史原件的精确路径说明 |
| [1cf39ef5](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1cf39ef572ec7566698754a333c91690277c19f4) | 正常合并 main 新增的异步 Sequence Reader host 两提交，原样保留七文件及两条提交历史 |
| [3ccca6dd](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3ccca6ddcc52382d29dfa4d3090305cc02983a68) | 修复零概率后继求值、通用 NDU 非负贡献域及 canonical 入口的 generation / 候选覆盖一致性，新增九个回归函数 |
| [c2cb2f3c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c2cb2f3cecef6e9ef91f349057b08fb6248559a3) | 保存同次 NDU 回执并让硬可行性约束后续 intuition 选择，新增三项 signed composition 回归，发布普通产品调用链审阅 |
| [0af3b027](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0af3b027629980c912269521c28935b373f9e9de) | 补齐有限仿射内层最优策略与外层参数梯度的包络、并列方向导数及近似内层反例 |
| [33136ec6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/33136ec68171a7a074135ac307884652deda8ee6) | 发布四包 lint 与最终格式检查产生的两处等价方法引用及测试排版，固定后续原生验证源码 |
| [777d0296](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/777d02967052c0a0412c0bcafadac699d29312a8) | 在训练前发布单个 affine arm 的完整协议、直接一阶矩梯度、独立评分器和已通过的人工梯度资格 |
| [fcbc41de](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/fcbc41de516b51dbf8b252f54375fbcc36c3a235) | 在评分前发布实际 100 步更新、最终 float64 checkpoint、384 条新输出及原始过程记录 |
| [60527c7f](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/60527c7f4e0527443b559866a4ae796894dd85f7) | 发布新旧四分支的独立评分，保留主期望收益、实际抽样、MAP、整句指标及参与者差异 |
| [1161e21b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1161e21b71a45a087bb614cb9414fc4da6c1772a) | 新增同一 durable owner 下 native 原候选的 prepare/commit、完整来源和历史回读，统一四类 journal 恢复预留 |
| [f877c747](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f877c747dc56f4b4f795b37d29c000a44b391ca6) | 新增显式 V2 profile、宿主与 CLI 接线，Emit 封存成功 Refine 的原字节，完整配置摘要在首次实际请求中生效 |
| [48964c3c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/48964c3c2ae8bf56b2996ece042beb378bd0935d) | 按原 331 gate 的确定失败补三行候选排序，保持目标 signed 回归的可行性、选择前提和全部断言 |
| [054cc78a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/054cc78a4c32295b627f464f465b5c44ebefd54d) | 发布实际 fmt/fix 的四文件机械后像，作为 native V2 后继独立构建与测试的固定源码 |
| [114c712d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/114c712d5228b0f1c306d08b49bfb837e1cbce0b) | 发布 054cc helper 成功、静态门、workspace 原脚本通过及两例 objective 诊断的执行前规格 |
| [17949d41](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/17949d41a1f1fe599bc1b4571c43574309f7a50a) | 根据 054cc 实际失败补齐混合 journal fixture 的五个 native 来源字段，保留生产校验与全部组合断言 |
| [59395d72](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/59395d7289d05f54dd4830a0a5c2d1843af79cd3) | 同步 signed fixture 的 legal/intuition 候选顺序，并保留后继断言失败的实际错误详情；未改生产选择或目标断言 |
| [930bc64f](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/930bc64fd0802318c3f744ffb446591d106fbd99) | 将 evidence 的 66 项 required-schema 读取合为一次有界查询，保留原校验与首行语义，新增对原 SQL oracle 的完整有序结果回归；原生资格尚待结果 |
| [02c7e2fe](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/02c7e2fe83a216ab91c56d611085fcaac5a30b32) | 在普通 signed objective 入口传递同次认证的原始 envelope、profile、context 和实际持久发布回执；opaque 借用对象与完整输入校验已通过独立静态审阅，原生整包验证另记 |
| [45d60996](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/45d60996366ad2da9e0dd3385a03134d9fe6e0a4) | 在执行前固定原仿射 NDU 的硬预算与未决费用责任合同、公开信息控制核及单次 Fraction 检查源；随后实际检查通过，完整原件另存 |
| [ebe9e509](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ebe9e509b278b929d79d0df110b03ea2445ba024) | 新增 provider 真正返回 Ok 后的 state 交接回归，分别拒绝三类输入替换并保留完全匹配对照；只经过独立静态审阅，原生整包结果另记 |
| [192c61b8](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/192c61b8c72db79583bcd33aa705ba0820325f7b) | 捕获同次真实 cognitive read 的 host-only 材料，以注册时共享的 Arc 区分同值替换，重验完整请求和原有效期；静态审阅通过，原生整包资格待实际结果 |

两条后续分支相对 aa7 分别改变 343 和 502 个路径，彼此无重叠。合并快照 da3f05d4 有 14,147 个 Git 文件；更早基线有 13,294 个文件、239 个 Cargo manifests。已发布源码快照 7fc137fc 的 Git 树有 14,251 个文件、6,927 个 Rust 文件和 239 个 Cargo manifests，见[固定快照盘点](main_integration_20261220/publication_gate_20261220/FINAL_TREE_OBSERVATION.json)。全树盘点、关键调用链与执行证据审阅，不等于逐行证明所有文件正确。

本轮随后固定的源码快照 1cf39ef5 有 14,255 个 Git 文件、6,930 个 Rust 文件和 239 个 Cargo manifests，见[后续合并盘点](main_integration_20261220/publication_gate_20261220/ASYNC_MERGE_TREE_OBSERVATION.json)。报告及执行回执的后续提交不会被算作这些固定源码快照中的既有文件。

新增 native completion 与 fixture 修复后的固定快照 `48964c3c` 有 14,369 个 Git 文件、6,933 个 Rust 文件和 239 个 Cargo manifests；相对 `33136ec6` 改变 97 个路径，其中 15 个 Rust 路径。该数字包含已发布的研究结果与证据，见[新固定源盘点](main_integration_20261220/publication_gate_20261220/NATIVE_CANDIDATE_TREE_OBSERVATION_48964.json)，不表示所有文件都经过逐行正确性证明。

成果位于[研究分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/ndu-completion-control-20261219-ec2b)，由既有 [PR #8660](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8660) 承接。研究分支推送与保护主线合并分别核对。

主线新增完整 Cell 参数表固定、Sequence Reader 的 Q24 score、feature grant 与双 journal 恢复入口。它们已整合进研究分支，可以承接参数版本和执行身份；具体 encoder、联合生成与普通产品调用仍须装配。见[主线研究关联审阅](main_integration_20261220/MAIN_FEATURE_REVIEW_ZH.md)和[持久化整合](main_integration_20261220/INTEGRATION_ZH.md)。

后续异步 host 将已有 Assigned control、Unix acquisition、原 provider 与 worker 串接；首次等待前持久化 acquisition 尝试，取消后保留未决状态。其实际数值仍为 score-only Q24 Reader；普通 Agentd、encoder、token settlement 和完整调用成本仍由后续宿主集成负责。七个文件的独立静态审阅及五个新测试的范围见[异步 host 增量](main_integration_20261220/ASYNC_HOST_FOLLOWUP_ZH.md)。

本轮继续审阅了数值决策与普通产品入口，新增三项功能修复。SNGR 在完整图结构预检之后只对正概率后继求值，零质量不再触发无关决策失败，最小正 subnormal 仍必须有合法后继。通用 evaluator 在聚合前拒绝负的 risk、resource、uncertainty，保留有号 utility 和注册单位，不额外施加数值 1 上界。canonical runner 在任何 owner 工作前核对 ContributionSet 的 generation 与当前 body generation，以及贡献覆盖与合法候选集合；保留原 intuition 顺序要求和同一候选多个 organ 的贡献。九个新回归函数均已在固定 331 的原五包运行中逐项 PASS；完整 suite 仍有 1 FAIL 和 2 TIMEOUT，这些通过结果也不覆盖后继 native V2 或排序修复。

随后确认并修复 utility 回执只传摘要、硬可行性未约束后续选择的问题。Agentd 现在保留同次真实 NDU receipt；全部非 abstain 候选不可行时在 utility 阶段拒绝准备；部分候选被排除时，实际 intuition 选择必须属于本次可行集合。可行但不同于 NDU advisory 的选择仍按原 policy 执行。固定 331 的实际运行中，全部非 abstain 不可行和可行非 advisory 两项新 signed 回归通过；拒绝 NDU 已排除候选的回归则在目标决策之前因测试输入的 `NonCanonicalCandidateOrder` 失败。后继 48964 只补候选排序，保留原约束和断言，运行验证须另记。普通入口、真实 encoder、异步 Cell 适配与完成同一候选的具体装配位置见[产品调用链审阅](main_integration_20261220/PRODUCT_CALL_CHAIN_AUDIT_ZH.md)；数值审阅和两项数值修复见[数值链审阅](main_integration_20261220/NUMERIC_AUDIT_AND_FIXES_ZH.md)。

原始 objective 材料的实际传递缺口也已修复：普通入口以前只向 canonical provider 传编译后的 RunStart，认证阶段持有的原 envelope/profile/context 无法沿同一路径抵达 provider。02c7 的 `AgentdAuthenticatedObjectiveHandoffV1` 在认证、准入、编译、持久发布与回读、currentness 核对之后构造，字段和父模块构造器均受限；生产入口必须先比较完整 owner、envelope、profile、context，再执行原 RunStart/generation/fence 校验。合法重试保留原 durable record/publication，同时传入本次准入的实际时钟。公开 in-process provider trait 的参数发生变化，仓库外实现需要适配；wire、CLI 与 journal 格式未变。新增回归使用真实 signed ingress、SQLite/Fleet，但 observer 在取得材料后明确返回错误，不把其他 owner 证据补成 Ready。七文件经过两份独立静态审阅，尚待原生 `codex-hepta-agentd` 整包结果。

后继 ebe9 的测试进一步覆盖真实 `state.validate_handoff`：同一个 signed SQLite/Fleet fixture 内，provider 返回四个 `Ok(invocation)`，分别替换 envelope、profile、context 或完整保留输入。前三项要求实际 state 返回完整替换错误；匹配对照要求越过该边界，在真正的首 owner 当前性检查返回 `FreshnessUnavailable(objective.compiler)`。每次都核对已持久捕获、没有 run admission、没有 authority 文件；provider 不自行调用待测校验。该补丁未生成后六 owner 证据，也没有执行原生测试。

对其余材料的调用链审阅已明确下一步接口：cognitive 真读的公开 DTO 不包含 host 内部的 request binding，lease key 也不包含 query/request；必须在同一次真实注册时捕获完整 private lease，保留原一秒有效期。普通控制连接的原两秒窗口覆盖整个服务过程，客户端计数不能直接当持久业务身份；现有 after-NDU continuation 的借用状态也不能逃逸所属 blocking closure。prompt 枚举、真实模型 tuple、校准和评价签名仍须由各自 owner 提供。具体来源、最小阶段和缺失接口见[七 owner 材料交接审阅](main_integration_20261220/CANONICAL_OWNER_MATERIAL_HANDOFF_ZH.md)。

192c61b8 将 cognitive 的最小进程内材料交接写入生产接口：旧读取仍投影同一次实际读取的 DTO，新材料借用真实 host/store，保留完整请求绑定与原一秒期限。成功注册只分配一次 Arc，注册表和材料共享该次身份，异步 owner/currentness 重验前后都核对指针身份和期限；同值新注册也不能替代原观察。新增真实 SQLite/Fleet 回归覆盖五类请求错配、自然与同值替换、移除、旧 DTO 入口、真实 tombstone 和实际到期。两份独立静态审阅通过，尚未编译或运行；该接口尚未自动装入 ObjectiveStart，不解决跨 client 身份、共享 deadline 或其余 owner 装配。

继续完成了 native 原候选的 core 与宿主适配：显式 V2 对 Refine 使用既有真实执行路径，对 Emit 只 prepare/commit 同一候选的原字节，完整保留 native 来源与可选 usage。固定 054cc 的实际 gate 已通过三个新增 core 用例及真实 CLI 子进程的组合用例，包括重开、历史回读、模式/任务/utility 冲突与 Emit 无新执行。整个两包 gate 为 325 PASS、2 FAIL、2 TIMEOUT，不能标为通过；两项四类 journal 组合测试在共同 fixture 的来源前置条件失败，17949 已补齐五个字段，修复后验证另记。实际接线和权限、来源、费用边界见[Native exact-candidate 集成](main_integration_20261220/NATIVE_EXACT_CANDIDATE_INTEGRATION_ZH.md)。

## 2. Encoder 应形成可更新的控制初态

输入可用模态与要求输出的模态需要分别表示：

\[
s_0=E_\phi(x^{\rm text},x^{\rm audio},x^{\rm image},x^{\rm video};
            m_{\rm in},m_{\rm out},q,b_0,u_0).
\]

q 是任务要求，b 是资源，u 是偏好状态。之后的状态必须吸收实际输出、观测、费用和缓存更新，不能永久依赖一次编码的同一向量。

| 状态部分 | 控制中的用途 |
| --- | --- |
| 共享语义、公开输入与任务 | 区分已知内容和待生成内容 |
| token 前缀、各通道 latent、音视频时间轴 | 表达真实候选内容 |
| KV / decoder cache、模型和工具版本 | 绑定实际转移律 |
| 已交付且不可修改的片段 | 正确处理重写与交付代价 |
| token、计算、内存、延迟与设备预算 | 定义实际可行动作 |
| 内容不确定性、跨模态一致性、验证结果 | 决定继续、精修、检查或停止 |
| 偏好状态与固定外部任务指标 | 区分改善结果与仅改变内部评价 |

可以先采用离散事件，而无需预设连续 SDE：

\[
s_{k+1}\sim K_\theta(\cdot\mid s_k,a_k),\quad
a_k\in{\cal A}(s_k),\quad b_{k+1}=b_k-c_k.
\]

动作包括下一段生成、扩散细化、重写、一致性检查与完成当前候选。并行输出需要实际联合核；随机路由和同时生成不是同一过程。生成事件索引、扩散内部时间与真实墙钟也必须分开。

### 原仿射目标需要怎样的编码充分性

对有限控制模型，本轮把“encoder 不能丢掉决策信息”写成可核对的条件。令 \(z=E_k(s)\)，定义折扣推前测度

\[
M_k(z'\mid s,a)
=\mathbb E[\beta_k\mathbf 1_{\{E_{k+1}(S')=z'\}}\mid s,a].
\]

同一编码类具有相同合法动作时，逐动作、对全部有界 continuation 的仿射 Bellman 备份一致，当且仅当平均本步净收益与整个 \(M_k\) 一致。再保持终值、活动/完成型别及逐路径硬预算菜单，编码模型的最优动作可无损提升到完整有限模型。该条件针对每一决策层；只有初始输入向量仍不够。完整联合律一致是更强的充分条件，而分别匹配时钟和输出的边际不能代替它。

近似时采用明确的有限测度 L1 误差 \(\eta_k=\|M_k-\bar M_k\|_1\)。若 \(\mathrm{TV}=\frac12L^1\) 衡量真实与参考的概率联合核，则 \(\eta_k\le\epsilon_{\beta,k}+2\gamma_k\epsilon_{P,k}\)。在统一 continuation 绝对值上界 \(B_{k+1}\) 下，

\[
e_H=\epsilon_G,\qquad
e_k=\epsilon_{r,k}+B_{k+1}\eta_k+\gamma_k e_{k+1},
\qquad
V_k^*-V_k^{\operatorname{lift}\bar\pi^*}\le2e_k.
\]

合法菜单仍须精确保持。完成态的 NoOp 取 \(\beta=1\)，所以包含停止的统一图通常只能取 \(\gamma=1\)，有限时域归纳仍成立。开始费用按发生时点进入净收益，不会自动变成结束收费。

一次五组 Fraction 检查全部通过，包含一个两边缘 TV 都为 0、但 refine 值为 \(1/4\) 与 \(1/6\) 的联合时钟反例：同一 STOP 值 \(5/24\) 下应作相反选择。它还核对了 signed payoff 的 \(2e\) 界可达到，以及不同总质量次概率测度不能直接沿用概率 TV 的半 L1 约定。完整证明、适用范围、一次算术原件和经典状态抽象来源见[encoder 充分性](main_integration_20261220/ENCODER_STATE_SUFFICIENCY_ZH.md)。这补齐有限仿射控制的数学接口；真实 encoder 的统一误差覆盖仍需部署数据和执行核来建立。

## 3. 必须明确 NDU 的目标

原 NDU 同时涉及外部状态和偏好形成。按原稿的控制无关扩散写为：

\[
dc_t=\mu(c_t,a_t)dt+\sigma_c(c_t)dW_t,\qquad
du_t=h(c_t,u_t;a_t,\nu_t)dt+\sigma_u(c_t,u_t)dW_t,
\]
\[
dY_t=-[f_{\rm flow}(t,s_t,a_t,\nu_t)-\lambda L(t,s_t,a_t,\nu_t)-\delta Y_t]dt
       +Z_t^\top dW_t,\qquad
Y_T=G(s_T,q).
\]

训练和推理提高初始价值 Y_0，同时满足预算、任务完成与输出约束。原仿射 driver 不依赖 Z；受控扩散和一般 f(t,s,a,Y,Z) 是另行研究的扩展。加入熵风险项会改变目标；偏好形成 u 也不是给 reward 换名字。

当前多数生成实验采用固定风险系数的 entropic certainty equivalent：

\[
J_\rho(\theta,\pi)=
-\rho^{-1}\log {\mathbb E}_{x,\tau\sim P_{\theta,\pi}}
\exp[-\rho R(x,\tau)],\qquad
R=G(\text{联合输出},q)-\text{资源费用}.
\]

它可以严谨研究，但不能自动证明一般递归 NDU 或主动偏好形成已实现。见 [NDU 语义连接](continuation_theory/NDU_SEMANTIC_BRIDGE_ZH.md)、[一般递归推导](conditional_bridge_20261219/GENERAL_RECURSIVE_NDU_ZH.md)和[动态组合](conditional_bridge_20261219/DYNAMIC_PORTFOLIO_ZH.md)。

“全局”要求固定任务混合与评价尺度。先对整个任务分布求指数矩再取对数，与逐 prompt 算 CE 后平均，通常不是同一目标。各模态单独最优也不保证联合最优；字幕、语音、口型和时序之间的关系应进入联合效用或硬约束。

偏好形成必须保留固定外部评价。仓库的有限反例已经说明，内部价值上升时外部任务表现仍可能下降，因此需要同时检验输出、形成费用与可观察动态。

### 原始仿射 NDU 的全有限支持入口

原稿的 driver 为 \(g=r-\delta y\)，其中 \(r=f-\lambda\mathcal L\) 保留净运行效用和偏好形成费用。固定动作、有限联合转移支持与当前已知的步长 \(h>0\)、折扣率 \(\delta\ge0\)，令 \(p_i\ge0,\ \sum_i p_i=1\)，后继值为 \(v_i\)。其隐式 Euler 一步为

\[
y=\sum_i p_i v_i+h(r-\delta y)
 =\frac{\sum_i p_i v_i+hr}{1+h\delta},\qquad
\frac{\partial y}{\partial v_i}=\frac{p_i}{1+h\delta}.
\]

因此任意有限支持规模 \(N\) 下，该 continuation 映射均单调，sup 范数 Lipschitz 常数为 \((1+h\delta)^{-1}\)。它在 \(\delta=0\) 时非扩张，在 \(h\delta>0\) 时严格压缩。固定有限动作菜单上的最大化保留单调性及相应最大 Lipschitz 常数；有限时域反向归纳本身不要求严格压缩。原 driver 的 \(f_z=0\)，所以这里无需噪声基底，也无需正的 \(p_{\min}\)，零概率结果不会破坏该值算子。

这直接保留原始仿射路线。第 4 节的全 \(N\) 概率下界约束针对含 \(Z\) 的一般扩展，不能据此判断原始 NDU 在大词表上不可行。依据见[原稿固定摘录](continuation_theory/NDU_MAIN_REPAIRED_EXCERPT.tex)和既有[仿射 NDU 与联合生成连接](conditional_bridge_20261219/AFFINE_NDU_FORMATION_ZH.md)。

固定参数无关的有限事件坐标与 \(h,\delta\)，令 \(\vartheta\) 汇集明确允许更新的 encoder、generator 与 actor 参数，则

\[
\nabla_\vartheta y=
\frac{\sum_i p_i\nabla_\vartheta v_i+
      \sum_i v_i\nabla_\vartheta p_i+
      h\nabla_\vartheta r}{1+h\delta}.
\]

状态、偏好动力学、实际费用和后继价值的链式导数均须保留。若 \(p=\operatorname{softmax}(\ell)\)，仅改变当前转移 logits、其余量固定时，

\[
\frac{\partial y}{\partial\ell_j}
=\frac{p_j(v_j-\sum_i p_i v_i)}{1+h\delta}.
\]

完整枚举分布已经直接微分时，不再为同一概率变化重复添加 score 项。硬动作最大值在唯一活跃分支等适当条件下使用普通梯度，动作并列时采用方向导数或明确的随机策略目标。该路线训练含前向偏好状态及形成费用的折扣期望，效用与终值仍可具有非线性曲率；它与 entropic 目标不同，也不自动产生指数权重或自归一化分母。若偏好扩散退化，直接学习标量价值及其状态梯度，避免仅由 \(Z=\Sigma^\top\nabla V\) 反推未被噪声观测到的偏好影子价格；这一选择仍须通过实际 Bellman / HJB 残差和策略收益验证。

上述结论对应定义明确的有限离散问题。隐式 Euler 的折扣为 \((1+h\delta)^{-1}\)，不是连续时钟折扣 \(e^{-\delta h}\) 的精确等式；调用开始时支付的费用须放在正确时点，不能被统一延后折扣。随机耗时、费用与后继输出须按联合核积分，不能用平均耗时替代随机分母。连续极限和实际模型最优性仍依赖一致性、正确条件核、充分状态与固定评价；已有 entropic 实验不能重新解释为原始仿射 NDU 的联合训练已经完成。

### 精确内层最优组合与外层参数训练

在固定有限状态、合法菜单、时域和可微联合核下，各完整确定策略的原仿射评价 \(J_\pi(\theta)\) 可微，精确内层最优值为 \(J(\theta)=\max_{\pi\in\Pi}J_\pi(\theta)\)。本轮进一步补齐其自含包络证明、反向折扣占用和并列点方向导数的 Bellman 计算，见 [AFFINE_OPTIMAL_POLICY_TRAINING_ZH.md](main_integration_20261220/AFFINE_OPTIMAL_POLICY_TRAINING_ZH.md)。这是经典有限最大值结论的项目特化；既有文稿已给出唯一活动分支的局部提示，此处补齐并列、零概率和近似内层的完整边界。

唯一最优分支时，可固定已选动作索引，沿真实概率、状态、收益及 encoder 路径反传。并列点的单侧方向导数是 \(J'(\theta;d)=\max_{\pi\in I(\theta)}\nabla J_\pi(\theta)^\top d\)；一个分支的梯度不能代表所有方向。任一精确活跃分支的非零精确梯度在开参数域内给出足够小步的上升方向，但零梯度、近似 critic 或任意固定学习率不继承这个保证。小型两步模型的 Fraction 核对得到分支梯度 \(19/80\)、\(-11/80\)，五个并列方向与理论完全一致；近似内层反例则实际使精确最优值下降 \(1/1000\)。

零概率时可直接对有限和求导，无需除以概率；开域内的非负光滑概率在零点有零一阶导数，参数域边界则可能有非零可行单侧导数。后继值、移动菜单和 encoder 改变可实现策略类的影响必须各自有定义。该连接支持训练接口设计，实际神经 actor 尚未达到内层最优时不能省略其应有的策略导数，也不能把有限模型的最优值等同于真实媒体模型的全局最优训练。

### 质量约束移动时的外层训练导数

生成器和 encoder 更新还会改变每个完整策略的外部期望质量，因此即使物理动作菜单固定，满足质量下界的最优混合可行域也会移动。新增[质量约束推导](main_integration_20261220/AFFINE_QUALITY_CONSTRAINED_TRAINING_ZH.md)将原 affine 净值写为有限策略混合 LP，在可逆基、严格正基变量和严格负非基约化成本下完整证明局部导数为 `sum(w_i dJ_i) + sum(lambda_m w_i dQ_mi)`。这里质量阈值与评分规则固定，物理逐路径预算仍由独立责任合同保证。

新的两策略例在参数 1/2 的正确导数为 3/4，其中固定当前组合的净值导数只有 1/2；余下 1/4 来自移动质量约束。参数 3/4 处最优组合唯一，但左右导数分别为 3 与 1，任意最优对偶的偏导不能称为同一个普通梯度。四份执行输入先发布于 f51fff008，随后一次 Fraction 检查实际 exit 0/PASS，全部预定参数点保留，原输入身份不变；checker 内部 wall 0.005031009 秒包含在子进程 0.282924930 秒内。见[精确结果与原件](main_integration_20261220/affine_quality_constrained_20261220/EXECUTION_REPORT_ZH.md)。此前真实 affine 训练仍没有施加此约束或训练 encoder。有限 LP 的全局内层最优不提供神经参数外层全局最优。

### 原仿射控制的真实硬预算条件

新增合同把已确认消耗 C、尚未结清的责任 L 和必要完成预留 m 分开，逐资源维度保持 `C + sum(L) + m <= B`。新调用必须在产生外部效果前保留真实总责任上界；部分结算只能在 `d + L_new <= L_old` 下更新；timeout、cancel 和未知账单不自动释放责任。开始收费、结束收费和 receipt 到达时点分别处理，预留/释放本身不是效用支出/退款。证明依赖实际可执行的物理上界与真实 owner 事件，不能由一个拒收超额账单的 ledger 代替。

在充分公开状态及真实有限联合核下，该合同导出原有限 Bellman 证明所需的硬可行支持。接受、拒绝、未知结果保持原概率，continuation 只能依赖实际公开的后继状态；策略不能读取事件标签中尚未公开的质量或费用。独立日历条件覆盖真实等待和完成时间，最多 H 次决策不把强制完成变成免费吸收。

固定 45d60996 后的一次 Fraction 检查已实际通过：完整路径收费流与 affine Bellman 均得 REFINE=`109/320`，STOP=`7/20`，应选择 STOP；只保留接受样本、漏掉拒绝费用或延后开始费三种错误目标都会改选 REFINE。两个资源的 14 个责任状态通过检查，错误释放未知账单会允许总暴露 `(13/16, 9)` 超过预算 `(5/8, 7)`。checker 内部 wall 为 0.000386550 秒，含进程启动的子进程为 0.029153525 秒，二者嵌套；这是一个人工精确算例，尚不替代真实模型和账务部署。见[完整合同与证明](main_integration_20261220/AFFINE_BUDGET_LIABILITY_CONTRACT_ZH.md)及[单次运行原件](main_integration_20261220/affine_budget_liability_20261220/EXECUTION_REPORT_ZH.md)。

## 4. Merton 类比怎样成为实际控制

在适当的 Markov 性、可积性、比较性和正则性条件下，一般递归问题满足

\[
0=V_t+\sup_{a\in{\cal A}(s)}
\left\{b^a\!\cdot\nabla V+
\tfrac12{\rm tr}(A^a\nabla^2V)+
f(t,s,a,V,(\sigma^a)^\top\nabla V)\right\}.
\]

若选择扩展 driver \(f=r-\delta y-\kappa(t)\|z\|^2/2\)，上式的 f 展开包含
\(-\kappa(t)\nabla V^\top A^a\nabla V/2\)，不是在 f 外再加一次。
若目标为固定初始风险 \(\rho_0\) 下的折扣总收益 CE，局部单位应使用
\(\kappa(t)=\rho_0e^{-\delta t}\)；恒定 \(\kappa\) 的嵌套递归是另一目标。
当前无折扣实验可取常数风险参数。Merton 思想提供状态、风险、资源与续接价值
共同决定分配的结构；自然生成过程的动力学仍须建立。

资源权重的真实含义决定解的形态：

* 独立通道按时间份额运行时，漂移和协方差可能对份额线性。在 simplex 上最大化线性 Hamiltonian，通常得到集中运行、切换或空闲。
* 幅度控制改变噪声暴露，或局部收益严格凹时，才可能出现带二次风险项的内部组合。
* 共享 cache、通道相关和跨模态质量相互作用，需要联合核及共享预算。

既有局部二次子问题为

\[
\max_{a\ge0,\ {\bf1}^{\top}a\le1}
\left(\mu^\top a-\tfrac12a^\top Qa\right),\qquad Q\succ0.
\]

它是 Q 度量下的约束投影，一般不能逐元素截断 \(Q^{-1}\mu\)。本轮实际执行 33 个四通道数学模型、2,112 项精确有理数 gap 核对，并与独立 SLSQP 比较，最大坐标差约 \(1.88\times10^{-7}\)。见[本轮结果](sealed_evaluation_20261220/results/RESOURCE_QP_RESULTS.json)。

这些 \(\mu,Q\) 是已知数学输入。真实生成器仍需从轨迹估计内容敏感的转移与续接价值，并验证误差范围；四个数学通道不构成真实四模态生成。

### 本轮补上的两类理论结果

**控制信息。** 固定同一初始候选的一次 entropic stop/refine 决策，两动作均可行，
外部评价、风险和费用定义相同。令包含已付及新增费用的指数净损失为 \(F_0,F_1\)，
\(L=F_0-F_1\)，推理可见信息为 \({\cal G}\)。可执行的指数损失矩改善为

\[
I_{\cal G}={\mathbb E}[({\mathbb E}[L\mid{\cal G}])_+].
\]

更丰富的可见信息 \({\cal H}\supseteq{\cal G}\) 带来的机会差恰为

\[
I_{\cal H}-I_{\cal G}
=\tfrac12\{
{\mathbb E}|{\mathbb E}[L\mid{\cal H}]|
-{\mathbb E}|{\mathbb E}[L\mid{\cal G}]|\}.
\]

critic 的额外损失只在判错处积分真实条件差。它区分生成器没有改善能力、状态遗漏可识别信息、critic 估计错误三个问题。未来输出 oracle 不能用于在线选择。[精修信息分解](continuation_theory/REFINEMENT_IDENTIFIABILITY_ZH.md)已用 128 个有限模型、5 个反例和 35,638 个策略精确核对。

\(I_{\cal G}\) 不是直接的 CE 差：若 \(W_0=E[F_0]\)，CE 改善为
\(\rho^{-1}\log[W_0/(W_0-I_{\cal G})]\)。精修不可行时需加入可测可行掩码；
该分解不自动延伸到任意一般递归 NDU。

**从二元事件扩展到全结果。** 对 \(N\ge2\) 个正概率活动结果，固定 \(p,h\)，
在完整噪声基、整个有关续接值域内均存在唯一隐式根且 \(D=1-hf_y>0\) 的前提下，证明

\[
\|B_i\|^2=h(1-p_i)/p_i,\qquad
hL_z^2\le p_{\min}/(1-p_{\min})
\]

给出覆盖所有指定导数范数 driver 的单调性保证，且在这种统一意义下 sharp。固定 driver 仍应检查逐边条件，不能由该统一界失败直接判断它非单调。均匀 N 结果时阈值是 \(1/(N-1)\)，二元条件不能原样用于完整词表。零概率结果先从活动支持中删除；单点支持单独退化处理，不使用上述含 \(p_i^{-1}\) 的公式。

精确三结果反例的边权为 \((-1/15,8/15,8/15)\)：子值提高反而降低父值，破坏依赖单调比较的 Bellman 替换。另推导了递归误差放大及一种不同目标的全结果 CE 反馈算子；后者明确不冒充原 tanh 算子的等价实现。见[递归组合复核](continuation_theory/RECURSIVE_PORTFOLIO_REVIEW_20261220_ZH.md)。

## 5. 训练与推理的实现顺序

以可用 encoder / decoder 建立统一轨迹，先接通至少两个真实同步输出通道，核对共享条件、联合输出和一致性，再扩展四模态。这是实现依赖顺序，最终目标保持四模态。

当前 native completion profile 主要以字段完成 mask 为状态，同样字段下的不同内容可能合并。部署状态需要实际候选内容、质量相关信息、模型版本和被评价载荷。

生成参数、控制策略和递归价值分别训练并记录更新。任务完成与质量下界独立存在，不能靠少调用掩盖无法完成任务。离散 token 使用包含竞争项和 EOS 的完整路径 score；可重参数化 latent 可用相应路径导数，避免重复计算同一参数依赖。

局部合法 token softmax 与基础模型在完整合法输出事件上的条件分布不同。令 \(h_\theta(p,x)\) 为给定前缀后最终满足完整合法输出事件的条件概率；在 \(h_\theta(p,x)>0\) 的前缀上，若其可精确计算，转移是

\[
q_\theta(a\mid p,x)=
p_\theta(a\mid p,x)\frac{h_\theta(pa,x)}{h_\theta(p,x)}.
\]

训练必须对归一化项求导。有限二阶生成器能精确算后向 h，真实 Transformer 前缀不能自动压成二阶字符状态。Qwen guide 实验保留近似与精确条件律的区别。一般递归 driver 还需要局部伴随与概率律导数，见[有限递归模型](conditional_bridge_20261219/discrete_recursive_20261220/THEORY_ZH.md)和[连续极限](conditional_bridge_20261219/continuous_limit_20261220/THEORY_ZH.md)。

每次实际观测后重新规划：核对预算与动作，比较当前候选完成价值和续接价值，保存决策与执行身份，观察输出、费用和终态，再更新状态。停止应完成被评价的候选；若停止会重新生成，就必须把该随机核和费用写入模型。

普通 RequestRecord 已有 opt-in 本地完成接口，见[普通来源完成记录](../../codex-rs/hepta-infer-core/src/local_candidate_completion.rs)和[普通 worker 接口](../../codex-rs/hepta-infer-worker-host/src/model_worker_local_candidate.rs)。本轮进一步新增了独立 native 来源记录与显式 V2 宿主；其 Emit 不再调用 decoder，完成的是成功 Refine 后被评价的原候选。V1 的再次生成行为保持原样，不能混用两种动作的效用与费用解释。CLI 的 V2 接线已写入，但默认入口、学习型 encoder、普通 canonical provider 和真实资源结算尚未全部装配；见[新 native 完成路径](main_integration_20261220/NATIVE_EXACT_CANDIDATE_INTEGRATION_ZH.md)。

### 联合训练的具体接口

生成器参数、动作分配策略和价值估计应分开保存为 \(\theta,\psi,\omega\)，encoder 参数为 \(\phi\)。一次训练样本是一条完整任务轨迹，包含原始任务与输入身份、各模态共享状态、实际动作、条件 log probability、已交付输出、费用和终态。仅收集最终输出不足以重建动态分配梯度；仅收集控制器意图也不足以证明模型实际执行。

原始仿射 NDU 已有覆盖 actor、generator、共享 encoder、真实时钟、费用和停止的联合梯度，见[形成文稿 F5–F6](conditional_bridge_20261219/AFFINE_NDU_FORMATION_ZH.md)。这里的“固定策略”是评价已指定的参数化策略族，并非冻结 actor。固定原始历史和事件坐标、任务分布 \(\mu\)，将允许更新的参数记为 \(\vartheta\)，完整路径律及折扣收益写为

\[
P_\vartheta(\tau)=\mu(s_0)\prod_{k<N}
\pi_\vartheta(a_k\mid h_k)K_\vartheta(z_k\mid h_k,a_k),
\qquad
F_\vartheta(\tau)=\sum_{k<N}\Gamma_kR_k+\Gamma_NG_N,
\quad
\Gamma_k=\prod_{j<k}\beta_j .
\]

在固定有限标签和可微局部量的条件下，直接概率导数为

\[
\nabla J=\sum_\tau
\left[F_\vartheta(\tau)\nabla P_\vartheta(\tau)
+P_\vartheta(\tau)\nabla F_\vartheta(\tau)\right].
\]

正支持条件允许进一步写成完整路径 score 形式，包含每步 \(\nabla\log\pi_\vartheta+\nabla\log K_\vartheta\)。共享 encoder 同时影响两者时必须保留两个通道。真实时长标签取 \(\beta=e^{-\delta\Delta}\)：开始费用不乘本步折扣，结束费用按结束时点折扣；时长分布的参数变化若已进入联合核，就不能再把同一变化作为完整 pathwise 项重复计算。停止动作及终止结果属于路径概率，吸收后的填充步不再生成、收费或再次计终值。

直接有限和不需要除以概率，但零概率标签仍需有定义完备的后继值。在约束参数边界，当前分布的普通 score 采样可能漏掉尚未出现标签的可行方向导数。学习中的 actor 梯度与精确内层最优包络也有不同条件，详见[最优策略训练文稿 §§3、5–6](main_integration_20261220/AFFINE_OPTIMAL_POLICY_TRAINING_ZH.md)。既有 33 条有限路径及漏项负控已经核对该数学接口，本次没有重复计算。

早期真实 affine arm 更新的是固定条件生成器：保留完整条件配分的导数，使用固定偏好、\(\delta=0\) 和固定长度费用。该早期阶段未联合学习actor／encoder／动态停止；后继joint臂已补上微型模型的这些参数，随机时钟及一般递归仍未闭合。下一步联合实现需要记录参数相关的完整执行核；只有生成概率与参数无关的后续执行核确实分解时，token score 才足以替代联合核 score。

已有 entropic 对照试验使用另一目标。固定正风险参数 \(\rho\)、任务分布及输出支持，在可交换微分与积分的离散轨迹模型下，令 \(\vartheta=(\phi,\theta,\psi)\)，可用

\[
M(\vartheta)=E_{x\sim\mu,\,\tau\sim p_\vartheta(\cdot\mid x)}[e^{-\rho R_\vartheta(\tau)}],\qquad
\nabla M=E\!\left[e^{-\rho R_\vartheta}
\left(\nabla\log p_\vartheta(\tau\mid x)-\rho\nabla R_\vartheta(\tau)\right)\right].
\]

这里直接收益导数按固定抽样轨迹求导，条件轨迹密度应包含所有受参数影响的随机决策；确定性内部状态的参数依赖不能遗漏。若固定轨迹坐标时整个 R（包括费用）均不直接依赖参数，则其直接导数为零。最小化 M 与最大化该 CE 具有同一优化目标；二者的梯度尺度、裁剪和 Adam 更新过程仍可能不同。连续 latent 的重参数化路径可以使用相应路径导数，但同一依赖不能同时作为 score 项和路径项重复计算。该式不直接覆盖参数改变支持或扩散路径测度的任意连续时间问题。

用当前同一 batch 的指数权重和作分母，会形成有限 batch 的自归一化估计；不能称为无偏的全局 CE 梯度。本轮冻结 CPU 自动微分检查实际测到该偏差，并分别核对 M 目标、归一化估计、梯度裁剪与 optimizer 更新。一般递归 NDU 则使用其离散递归的局部伴随与概率律导数；不能把上述指数权重公式直接改名后套用。

实现顺序是先建立能产生合格联合输出的监督基线，在同一生成器上训练动态分配与停止策略，再按冻结目标和费用联合更新生成器、encoder 与 controller。每轮保留基线和更新后的完整参数表，评价实际质量—费用前沿、跨模态一致性、任务完成率和新任务泛化。critic 先估计可执行动作的续接价值，再由真实结果校准；HIA 接收的是已绑定状态与参数版本的有限选择问题。

若只使用缓存 encoder 表示而不重建计算图，encoder 参数 \(\phi\) 在该轮保持冻结。联合更新 encoder 时须让输入重新通过实际 encoder，并让缓存的来源版本和失效条件与新参数一致。

### 风险尺度和约束的实现条件

entropic 路线还必须固定净收益的单位、任务时域和风险系数。若 \(R\in[R_{\min},R_{\max}]\)，其指数权重的最大可能比值不超过 \(\exp(\rho(R_{\max}-R_{\min}))\)。稳定的 log-domain 运算可以避免数值溢出，却不能消除稀有轨迹带来的统计困难；按输出长度重新归一化 reward、裁剪指数权重或改变 \(\rho\) 都须明确它们对目标与估计量的影响。把多个 token 合成一个决策步也会改变每步收益范围，不能仅凭步数减少便宣称风险学习的样本难度下降。

Essakine 与 Vernade 的 COLT 2026 正式论文研究有限时域 entropic 最优策略识别，给出的匹配样本复杂度仍带风险参数与时域的指数依赖；这是其有限 MDP 设定的结果，不能直接作为当前神经模型的下界或上界。它支持在本项目中把风险尺度、收益范围、独立轨迹数和估计误差一并报告，而不把数值稳定等同于统计充分。[正式论文](https://proceedings.mlr.press/v336/essakine26a.html)

同样，资源的逐路径硬预算与 entropic 风险阈值属于不同约束。前者可进入已定义的剩余预算状态；后者通常不能直接并入一个普通加性 reward 后继承风险中性的 primal-dual 保证。Ghosh 与 Moharrami 的 ICML 2025 工作通过扩展预算状态处理其“期望回报目标、entropic 效用约束”问题。本项目若采用类似风险阈值，需另行写明状态和约束递推；该论文的目标并不等于本项目的原始 NDU 或当前直接最大化 CE 的试验。[正式论文](https://proceedings.mlr.press/v267/ghosh25c.html)

## 6. 实验实际说明什么

### 早期 S32 四模态重建

S32 使用缓存的真实四塔 encoder 表示，训练 adapter、flow、policy 和四输出
head，共 827,123 个 F32 参数，实际产生文本、RGB、PCM 和视频。基础 encoder
没有更新；代表性文本退化为常量、图像 / 视频近灰度，任务质量未达到目标。
这项实际四模态训练历史不能被抹去，也不能代替有任务质量和真实资源对照的联合模型。
原始批次与直接监督对照见[历史结果](RESULTS_ZH.md)。

### 旧 free-generation 控制

本轮恢复原件后，online NDU 与 always-initial 在 32 / 32 个上下文的初始 token、最终输出及质量上完全相同：均 32 次调用、261 个输出 token。always-refine 为 64 次调用、513 个输出 token，逐样本质量仍相同。三者整句正确 0 / 32，缺字正确率为 0。

离线 23 策略中，11 个 known-projected 策略逐样本质量等于零调用 input-copy。在这些样本、声明质量和任何正输出-token 费用下，input-copy 严格支配它们；结论不扩展到后续不同的生成器。

adaptive 分支此前已完成同一旧 online 评分。本轮是恢复后的独立再现，不是全项目首次评分。见[评分复现](sealed_evaluation_20261220/README.md)。

### 有限条件生成器

真实参数分别做 conditional NLL 与全局 entropic 训练。开发测试完整条件分布 CE 从 0.3926659619 提高到 0.4031141153，期望缺字正确率从 44.8508% 到 45.9431%。固定 checkpoint 后新增 6 名参与者、48 个上下文，主 CE 差 +0.0016776562；参与者 3 增 3 减，实际三次抽样缺字正确率略低。

完整分布积分、实际抽样、参与者差异需要共同报告。见[训练与新增参与者评估](conditional_bridge_20261219/README.md)。

### 本轮新增：原始仿射目标的实际参数训练

在上述同一个 848,350-logit 有限条件生成器上，本轮新增了一个直接优化仿射期望收益的分支。它从原 initial checkpoint 出发，按先发布协议执行 100 步 full-batch Adam；实际改变 370,854 个坐标，保存最终 float64 权重并生成 384 条输出。原 initial、conditional_nll、entropic 三个对照沿用原 checkpoint 与 1,152 条既有 bridge / MAP 输出，没有重训或重采样。新权重和输出在评分前已推送至 fcbc41de。

该分支固定偏好、delta=0、无额外 h 缩放，收益为缺字正确率减去固定长度费用 len(mask)/256。实现直接计算条件律 q=P/H 下的第一矩及其梯度，保留合法事件配分和完整 softmax 行归一化导数，没有以小风险系数近似原目标。一次独立人工枚举资格覆盖 28 条路径和全部 48 个参数坐标，最大有限差分误差为 3.5768e-12；省略两类归一化项的负控均产生明显误差。

预定主指标是在已复用开发切分 sealed_test 上的平均精确条件净收益。新分支相对 NLL 为 **+0.012193607661012684**；相同 context 的费用相消，对应期望缺字正确率提高 **1.21936 个百分点**。

| 同一开发切分，32 个 context | 期望缺字正确率 | 期望净收益 | 质量 CE，rho=2 | 实际 bridge 缺字正确率，96 draws | MAP 缺字正确率，32 条 |
| --- | ---: | ---: | ---: | ---: | ---: |
| initial，既有对照 | 43.556304% | 0.366349175 | 0.384601762 | 43.477704% | 46.961852% |
| conditional NLL，既有对照 | 44.850823% | 0.379294360 | 0.392665962 | 44.094567% | 47.025932% |
| entropic NDU，既有对照 | 45.943097% | 0.390217098 | 0.403114115 | 46.794452% | 46.486497% |
| affine expected return，本轮新训练 | 46.070183% | 0.391487968 | 0.404738097 | 45.463396% | 46.452836% |

完整分布主指标与实际抽样的排序不同。新分支的期望净收益较旧 entropic 高 0.001270869746，96 次实际 bridge 输出的平均缺字正确率却低 1.331056 个百分点；其 MAP 正确率也略低。开发切分的平均整句条件概率为 affine 0.0430921202、NLL 0.0460945875、entropic 0.0409901937；实际 bridge 整句正确数分别为 3/96、4/96、5/96。不能把主均值收益改善扩大为所有生成指标均改善。

该开发切分的四位参与者中，affine 相对 NLL 的期望收益是三增一减，P21 为 -0.007808222854。把训练、校准和开发测试三个既有切分全部保留并作回顾性合并时，affine 相对 entropic 的平均期望收益差为 -0.000569826439；这个 96-context 汇总包含训练数据，不能当作额外独立测试。预定主比较、其他切分和参与者差异分别保留，范围与完整数值见独立结果文档。

新独立 scorer 在四分支乘全部 96 个 context 上，用 sparse 与独立 dense-state DP 交叉核对 384 组完整分布值；最大误差 3.3473e-14，小于事前固定的 5e-12。初末训练 loss 与独立评分的差均为 0。完整训练/生成进程 wall 为 109.763016 秒，其中训练 105.128597 秒、生成阶段 3.093433 秒；后续评分完整进程为 7.961656 秒。这些内部阶段已包含在相应进程时间内，不能重复相加，也不是匹配硬件条件下的加速比较。

这是一次固定偏好、delta=0 子问题的真实参数更新与条件生成闭环。固定长度费用的参数梯度为零，当前实验没有学习动态资源分配或停止。原 sealed_test 早已复用，三个采样种子属于同一 checkpoint，不是三次独立训练；偏好形成、真实 encoder、联合四模态控制和新数据泛化仍需各自验证。全部原件见[执行与评分目录](main_integration_20261220/affine_bridge_training_20261220/execution_once/)，方法、各参与者差异和完整解读见[本轮仿射训练结果](main_integration_20261220/affine_bridge_training_20261220/RESULTS_ZH.md)。

下图同时展示完整训练轨迹、四分支的开发切分期望指标与真实输出指标；指标坐标轴均从 0 开始。图只读取已冻结结果，没有增加训练或抽样。对应逐项数据及作图源见[图表说明](main_integration_20261220/affine_bridge_training_20261220/figures/README_ZH.md)。

![单次 affine 训练、完整分布期望及实际输出比较](main_integration_20261220/affine_bridge_training_20261220/figures/affine_results.png)

### 真实冻结 Qwen

| 已复用开发测试切分，32 个上下文 | 缺字正确率 | CE，rho=2、fee=0 | 整句正确 |
| --- | ---: | ---: | ---: |
| v2 局部 FSA，跨运行参考 | 5.7705% | 0.0465536924 | 0 / 32 |
| v3 初始计数 guide | 16.1392% | 0.1308021076 | 0 / 32 |
| v3 NLL guide | 18.3498% | 0.1437236204 | 0 / 32 |
| v3 NDU guide | 20.3215% | 0.1607816788 | 0 / 32 |

v2 完成 96 次 Colab T4 生成，v3 三臂完成 288 次。v3 NDU−NLL 差 +1.9717 个百分点，32 例为 2 胜、29 平、1 负，全部输出整句正确仍为零。这是训练有限 guide 改变冻结 Qwen 行为的证据；Qwen 权重未更新，也不是新盲测。

v3 有 20,079 个输入 token、2,804 个输出 token；生成 129.2414 秒、准备 151.1346 秒、完整 actor 497.9732 秒。阶段包含在总量内，固定臂顺序的墙钟差不能证明加速。执行、收回与 runtime release 均有原件。见[v3 执行](generative_controller/guided_generation_v3/RESULTS_ZH.md)和[完整评分](generative_controller/guided_generation_v3/semantic_scores/results/RESULTS_ZH.md)。

### 本轮补齐的实际 CPU 运算

在固定 Transformers 4.51.3、tokenizers 0.21.4、Torch 2.14.1+cpu、NumPy 2.4.6 环境，使用回收的真实 tokenizer，corrected resource v3 的完整 tokenizer 与 processor 检查退出 0。它覆盖 85,170 个 ordinary token、333 组全表拼接、8,836 个单字节有序对，以及 NFC 的 16,384 个 ASCII pair；processor 覆盖 96 输入、75 位置、3 条最长路径和 5 个拒绝检查。真实上游配置继承的阳性对照及显式隔离也通过。

同一隔离环境实际执行既有冻结 v4 生产函数 autograd 资格：4 条固定路径 × 60 参数坐标、8 条生产 sampler 路径、4,096 个分组联合 batch、4 次 optimizer step 全部通过。真实 Torch 图使用原代码、容差与 seed；冻结特征为明确标记的小型 fixture，没有加载公有 Qwen 权重或调用 GPU，不等同于 v4 神经训练完成。

第一次 tokenizer 检查的临时原件随 executor 重连丢失；第二次是单独命名的新执行并完整保留。恢复观察与新结果分别记录，见[CPU 检查目录](tokenizer_cpu_validation_20261220/)。

随后在先发布的固定协议下，原 `tensor_checks.verify()` 与真实 Qwen3 库的小随机模型接口检查一次通过。扩展两层模型的 float32 / float16 共 252 组数值对照；连原门共 171 次 Qwen 前向。实际 DynamicCache、attention、完整前缀、same-logits 和 A/B 梯度均达到冻结门槛。表格精度指 backbone/cache，adapter 为 float32、路径 log-softmax 为 float64。原门的 SDPA / sliding-window 警告原样保留；扩展模型使用显式 eager、无 sliding window。此结果不涉及公有 checkpoint 训练或原云请求重试，见[真实 Qwen CPU 接口](qwen_cpu_interface_20261220/README_ZH.md)。

### 较早固定研究源码的实际 Rust 验证

固定最终研究版的 7 个 Rust 文件，在 Desktop 的既有隔离 checkout 实际执行 core 与 worker-host 两包的必要 scoped suite：**285 项运行并通过，1 项 skipped，nextest 61.389 秒**。测试前后 7 个源码及 Cargo.lock 的字节身份相同，断言、watchdog、重试和默认跳过设置均未改变；完整日志的 285 条 PASS 序号和汇总一致。该结果覆盖 aa7 基础与最终研究源码，随后 main e833fb6 的 feature-grant 增量需要合并后另验。

见[完整执行与源码身份](continuation_audit_20261220/NATIVE_FINAL_SOURCE_GATE_ZH.md)。这次新成功不追溯证明旧失败的原因。仓库结构、跨分支增量和原始评分的独立核对见[审计目录](continuation_audit_20261220/REPOSITORY_AUDIT_ZH.md)。

### 主线合并快照 7fc 的实际验证

在另一个隔离 checkout 固定 `7fc137fc` 后，正常构建 `codex` 与 `hepta-cell-population` 均退出 0，分别耗时 902.786 秒与 30.824 秒。实际 CellPopulation Python 子进程 suite 的四项用例全部通过，用例汇总 0.850 秒。这些是必要 helper 构建和 CLI 行为验证，不能计作 Rust suite 已通过。

同一快照随后执行 core、worker-host、neuron 三包 `just test`，单线程、重试 0，313.036 秒后退出 254。完整日志没有测试启动或汇总，因此没有可报告的 nextest 通过数。完整 stderr 的第一条错误是包装器返回 254，下一条为 Broken pipe；此前没有记录更早的 rustc error。原监督器确认未超时、未取消。该任务自己的 systemd 历史窗口也没有 signal、kill、timeout 或 OOM 记录，内层退出原因仍未确定，不能把一种相容解释写成根因。

243 项输入源码和 Cargo.lock 在门前后逐字节不变。完整原始日志身份、公开脱敏日志、失败定位和所有准备记录见 [7fc 原生门](main_integration_20261220/native_gate_20261220/NATIVE_7FC_GATE_ZH.md)。后续异步 host 与新功能修复需要以其自己的固定源码另行验证；先前的 285 项成功和这里的四项 CLI 成功均不自动转移。

### 固定 331 的完整五包结果与后继源码

固定 `33136ec68171a7a074135ac307884652deda8ee6`、tree `f13a41c519659c42c23bb6c3d8a63e71a83776ab`，使用原 `just test`、单线程、重试 0 和既有 watchdog，实际完成 core、worker-host、neuron、NDU、agentd 五包运行。nextest 汇总为 **1,171 项运行：1,168 PASS、1 FAIL、2 TIMEOUT，另 7 skipped**，测试阶段 971.251 秒；整个 just 进程 1,724.576258 秒，退出 100。metadata 子进程退出 0、nextest 和 just 均退出 100；不是原 7fc 那次没有测试汇总的退出 254。

唯一断言失败是 `intuition_cannot_select_an_ndu_rejected_candidate` 的 fixture 在追加 `action.other` 后未恢复严格候选顺序。后继 48964 在重算 completeness 摘要前排序，生产校验与最终 `IntuitionDecided / Rejected`、无 run 等断言未改。两个 60 秒超时属于 objective-input capture/replay 用例，尚无阶段计时或确定根因；一次资源快照显示 I/O 等待，不能据此归因。静态成本展开见[超时路径审阅](main_integration_20261220/native_gate_20261220/TIMEOUT_OBJECTIVE_INPUT_STATIC_REVIEW_ZH.md)。

HEAD/tree、482 项输入、Cargo.lock、观察器及 codex helper 在原 gate 前后均未变，完整终态、失败和原日志身份见 [331 原生门](main_integration_20261220/native_gate_20261220/NATIVE_331_GATE_ZH.md)。新 V2 与三行 fixture 修复属于 331 之后的后继源码，未包含在该 gate 的固定测试输入中；它们的 054cc 结果在下节单独记录。后续诊断保留原断言、fixture 和时间限制；插桩运行单独标明，不代称未插桩 331 已通过。

### Native V2 后继源码的实际准备

在独立 48964 检出上完成三包 `just fix`（263.33868560008705 秒）和前后两次 scoped `just fmt`，均返回 0；没有把 Clippy 的 `--tests` 检查目标误计为测试执行。493 项输入的前后路径集合一致，只产生四个 Rust 文件的机械排版变化。完整原流、源清单与退出 witness 已保留，见[准备阶段证据](main_integration_20261220/native_gate_20261220/native_v2_preparation_20261220/REPORT_ZH.md)。

机械后像已发布为 `054cc78a4c32295b627f464f465b5c44ebefd54d` / tree `f060280a92bba94f7b4be2ef5ddb76e6cba2e198`。在固定检出上，正常 codex helper 构建一次返回 0，实际 Cargo 子进程耗时 439.90533251781017 秒，493 项输入及工作树前后未变；二进制 565,222,704 B 的摘要为宿主观测结果。见[helper 原件与公开表示](main_integration_20261220/native_gate_20261220/native_v2_helper_20261220/REPORT_ZH.md)。

模块派生索引、development 文档、调用边界和 CI 汇总规则检查均通过；development 门没有重验历史 evidence，也不授予运行权限。本地 workspace 清单检查因缺少 Cargo 返回 1，随后在原生环境用同一原脚本完成并返回 0，0.833831334952265 秒，223 项输入前后身份一致。见[静态审阅](main_integration_20261220/native_gate_20261220/native_v2_static_review_20261220/REPORT_ZH.md)及[原生 workspace 与阶段规格](main_integration_20261220/native_gate_20261220/objective_phase_diagnostic_20261220/execution_054cc_20261220/README_ZH.md)。

### 固定 054cc 的两包完整结果

原 `just test`、单线程、重试 0、既有 60 秒 watchdog 完成 **329 项：325 PASS、2 FAIL、2 TIMEOUT，另 1 skipped**。core 为 117 PASS、2 FAIL、1 TIMEOUT；worker-host 为 208 PASS、1 TIMEOUT。nextest 阶段 250.822 秒包含在 just 的 695.496955 秒内，不相加。完整源码、helper、launcher 与锁前后保持一致，没有阶段插桩或测试重试。见[两包完整原生结果](main_integration_20261220/native_gate_20261220/native_v2_infer_20261220/REPORT_ZH.md)。

新增 native-candidate 的三个 core 用例全部通过。CLI 主组合用例通过，实际运行九个 generation 场景和一个 capacity 拒绝场景，共十个 worker 子进程；它断言三次 mocked provider/final-use 调用，包含 V1 两次、V2 一次，V2 Emit 的 execution 为 null。未知 usage、历史 receipt、重开、模式和任务/utility 冲突均在真实通过路径内；这不是线上模型质量或权限服务验证。

两个组合 FAIL 均在准备 native dispatch 时得到 `InvalidIdentity("native codex extended dispatch binding")`，尚未执行后面的组合断言。共享 fixture 填了 witness/frontier，却缺少同组五个来源字段。后继 17949 只补完整的 fixture admission/home digest、connection、session 和 deadline；生产检查、预留公式和全部断言均未改，后继两例结果不能预填为通过。

两个新增 TIMEOUT 分别是 core 的 pending neuron receipt 预算用例（60.009 秒）和 host 的满 metrics WAL 前置拒绝用例（60.019 秒），与旧 331 的两个 objective-input TIMEOUT 不同。当前失败块没有内部阶段或进度，不能据此判断具体瓶颈。旧两例 objective 插桩诊断、修复后 signed 单例、17949 的组合验证，以及这两个新增超时的定位分别保留源码身份与运行范围。

固定 054cc 的 signed 单例随后实际运行 **1 项 FAIL，334 skipped**；nextest 0.074 秒、单例 0.040 秒，整个 just 428.648 秒，均为实际不同包含范围。它已经越过原 `NonCanonicalCandidateOrder` 前置错误，但 `IntuitionDecided / Rejected` 断言未满足；日志没有打印 result 的实际变体。静态展开同一固定源码可确定：fixture 的 legal 序列仍为 `[abstain, action.read, action.other]`，intuition 已排序为 `[abstain, action.other, action.read]`，runner 在任何 owner 工作前严格比较两个 Vec 并拒绝。59395 同步排序 legal 输入，并让保留原条件的断言在未来失败时输出 Debug 详情。原失败与该源码推论分别保留，见[signed 单例完整结果](main_integration_20261220/native_gate_20261220/native_v2_signed_20261220/REPORT_ZH.md)；修后固定源的实际结果见下节。

### 固定 59395 的三个 fixture 回归已通过

在三个旧门均已终态且原件完整回收之后，固定 `59395d7289d05f54dd4830a0a5c2d1843af79cd3` / tree `ebb3f3afdb65f217a43c0dbf047c202583f60734` 完成原 `just fmt`、两个修改包的 `just fix` 与最终格式检查，均返回 0，实际 patch 为 0 字节，493 项输入前后逐字节一致。该准备过程没有执行测试；随后正常 helper 构建一次成功，原 Cargo 调用 457.668953 秒。见[准备原件](main_integration_20261220/native_gate_20261220/fixture_repair_preparation_59395_20261220/REPORT_ZH.md)与[实际 helper 回执](main_integration_20261220/native_gate_20261220/reservation_metrics_phase_20261220/execution_59395_20261220/HELPER_RESULT.json)。

未插桩固定源的三个精确回归实际 **3 run、3 PASS、0 FAIL、0 TIMEOUT，453 skipped**：signed 的 NDU 不可行候选拒绝 0.172 秒，四类 journal 各自重放/释放 5.287 秒，混合预留下全部四类终态写入 7.106 秒。nextest 总计 13.787 秒，包含编译的 just 为 744.500797 秒；nextest、just 和外层任务均返回 0。原单线程、零重试、watchdog 和目标断言均保留，493 项源码、Cargo.lock、helper、observer 在 gate 前后保持一致。完整两条日志、逐例计数、exit/witness 和派生关系见[三项回归原件](main_integration_20261220/native_gate_20261220/fixture_regressions_59395_20261220/REPORT_ZH.md)。

这次关闭两类 fixture 的三个已知断言失败，不重分类旧 331/054cc 的完整 suite，也不代表四个不同的超时用例通过。容量阶段诊断、930 evidence 改动以及 02c7 普通入口接线各自绑定后续独立结果。

### 59395 容量阶段诊断仍有两个超时

保持原容量、断言、同步持久化、线程 1、重试 0 与 60 秒 watchdog 的独立诊断实际为 **2 run、0 PASS、0 断言 FAIL、2 TIMEOUT，328 skipped**；nextest 120.660 秒包含在 just 768.680756 秒内，外层任务完整退出 100。core 最后可见 128 pending，发生于 15.815417 秒；host 最后可见 1,024 个 256 帧群组，发生于 59.865019 秒。两项均没有 fill end 或末尾容量拒绝断言的标记，不能当作断言已通过。

完整 11 条阶段标记与 stderr 逐项对应。受检原始和插桩清单、锁、helper 及 observer 前后不变，未因回收连接错误重跑测试。粗阶段没有分解 CPU、clone 或 fsync 时间，因此尚不能将某一项认定为耗时根因。完整日志、计数和投影关系见[容量阶段结果](main_integration_20261220/native_gate_20261220/capacity_phase_results_59395_20261220/REPORT_ZH.md)。

### 两个旧 objective-input 超时的阶段观察

同一固定 054cc 基线的独立插桩诊断完成 2 项：0 PASS、2 TIMEOUT，333 skipped。原 60 秒 watchdog、断言、fixture 数量和故障分支未改；nextest 122.540 秒包含在 just 的 863.376365 秒中，两者及外层执行均退出 100。插桩的 494 项输入、原未插桩检出的 493 项输入，以及 helper、observer 和锁的前后身份一致。完整流中有两个进程、各 62 条阶段标记，共 124 条；summary 重列不代表重跑。见[完整阶段结果](main_integration_20261220/native_gate_20261220/objective_phase_results_054cc_20261220/REPORT_ZH.md)。

capture 用例前两次 fixture 构造分别为 24.655121 秒和 22.609667 秒，相关请求与 server join 已结束；第三次 fixture 在累计 49.814201 秒进入 evidence.open，未观察到结束即于 60.488 秒被 watchdog 终止。第四次 fault_bytes fixture 尚未到达。replay 用例的首次 fixture 构造为 36.433015 秒，receiver 的新 evidence open 为 9.577504 秒；首次 iteration 连同局部析构在 49.971543 秒结束，第二次 fixture 在 54.809152 秒进入 evidence.open，未观察到结束即于 60.355 秒终止。

这些原件将耗时定位到重复持久化存储初始化的粗粒度阶段，不能据此确定迁移、SQL、磁盘、fsync 或锁的具体根因，也不能把未到达断言视为通过。初始 evidence 的 drop 与显式 await close、state 中另一个 attach pool 的存活分别记录；尚无充分证据认定资源泄漏。

静态审阅发现 evidence schema manifest 每次 open 仍按 66 个既定对象逐项读取，cognitive 的 131 项读取已批处理。后续候选 930bc64f 已发布，将 evidence 的读取往返合并，同时保留原对象顺序、未排序首行选择、type/table/SQL-fragment 校验和错误分类。原大文件减少到 906 行，新增逻辑与测试分别置于私有模块；完整有序结果的新增回归使用原逐对象 SQL 作参照，覆盖合法额外对象、同名 trigger、缺失和错误类型。派生索引检查返回 0，原生 fmt/fix、语义回归及原负载测试仍待结果；观察到初始化较慢不等于候选已经消除超时。

### 930 准备的失败与后继实际结果

准备程序 V2 的唯一运行真实 exit 1：旧 helper 路径在最初身份读取时返回不存在，程序尚未执行 import、checkout、fmt、fix 或 helper build。完整 traceback、原退出回执和 0 字节逻辑 stdout 均保留，缺失原因未知；见[V2 原始失败](main_integration_20261220/native_gate_20261220/evidence_preparation_v2_failure_20261220/REPORT_ZH.md)。V3 只区分旧 helper 的真实缺失与不可读取/悬空链接，不把缺失视为新 helper 已取得资格。

固定发布的 V3 随后实际 exit 0：严格 import、固定 930 检出、初次 fmt、evidence scoped fix、末次 fmt 和差异检查均返回 0。两个 fmt 分别为 0.379725、0.373247 秒，scoped fix 为 176.167390 秒；实际补丁 0 字节，549 项前后清单逐字节相同，并逐项匹配已发布 930 Git blobs。该准备运行没有构建 helper 或执行测试；完整前后来源、原件投影与步骤回执见[V3 准备结果](main_integration_20261220/native_gate_20261220/evidence_preparation_v3_930_20261220/REPORT_ZH.md)，后继正常 helper 和必要测试的实际结果另记。

### 原 v4 神经训练仍需对账

v4 冻结 rank-4 输出头四臂协议。原请求确认 T4 分配和绑定，最后可引用的 router 历史观察为 RECONCILIATION_REQUIRED，更新时间为 2026-12-20 05:39:09.390622 UTC。没有收回合格 checkpoint，实际历史更新、GPU 工作量、费用和释放状态仍 unknown；它不是可赋零分的模型负结果。

56 更新、256 训练采样、384 评价是协议计数，不能当实测。第二阶段未物化。原身份未决期间，不能换 key 重复提交同一业务操作。见[原请求对账](generative_controller/neural_adapter_v4/runtime_train/recovery_20261220/RECOVERY_REPORT_ZH.md)。

原 provider observer 的同一历史退出结果已取回；随后原单行 observer 的五次同身份回读只得到目录或宿主连接错误，其历史执行仍 unknown。11:38 UTC 的固定健康检查确认 ROG 恢复连接后，另一次独立只读程序在 11:40:21 UTC 成功读取了同一个原业务行：原 ID/原 provision 双重匹配、query_only=1、进程 exit 0。读到的 controller 状态仍为 RECONCILIATION_REQUIRED，行更新时间仍是 05:39:09.390622 UTC；该行没有 outcome 或 outputs 登记，缓存的 binding/submit lookup 不是新的 provider 查询。这恢复了原行读取，实际云训练及释放仍无权威终态。新程序仅执行 SQL 读取，未调用 provision、submit、reconcile 或 release；旧 observer 的未决历史保持。见[本轮只读回查与恢复记录](generative_controller/neural_adapter_v4/runtime_train/readback_20261220_42f4/README_ZH.md)。

12:44:13.944339–12:44:17.285663 UTC，另一次固定身份的只读 observer 成功通过当前已安装 SDK 调用一次 `list_assignments()`，返回总数 0，原 endpoint 的精确匹配数为 0。observer exit 0、输出完整且持久，原 provision/profile/session state 与 job ledger 前后身份一致；未调用 session GET 或 artifact 下载。这个新观察澄清了当前匹配数，不能回填旧 05:52 观察的数量，也不证明历史未训练、零费用或已释放。原行仍为历史 RECONCILIATION_REQUIRED；没有当前已验证的原 runtime proxy，历史结果继续未知。见[当前 provider 观察与原件身份](generative_controller/neural_adapter_v4/runtime_train/readback_20261220_42f4/provider_observation_20261220T124417Z/README_ZH.md)。

## 7. HIA 的作用

HIA 适合边界明确的预算检查、候选可行性、定点效用比较、平局规则、有限动作选择、状态机和可恢复完成。

已有四候选核的 376 个唯一输入实际 ABI 调用全部匹配独立整数参考；另一个 17 状态求解器到 HIA 接口保持有限 Bellman 模型的精确最优值。后者恰好零量化误差，不能推出其他模型也如此。见[原生复核](hia_portfolio_requalification_20261220/RESULTS_ZH.md)与[组合接口](hia_portfolio_bridge_20261220/README_ZH.md)。

这些结果不证明 critic 校准、encoder 充分性或真实联合生成核。376 调用含日志和 fsync 的总时长不是微基准；同一原件作为 baseline / candidate 不能证明加速。远端历史 measurements 分页的 unknown 与完整新本地结果分别保留。

大张量算子、自动微分、GPU / NPU、分布式训练和权重更新需要各自的真实实现。HIA 不会让 NDU 自动替代反向传播。可先在已有张量框架验证数学和数据，再把明确的算子与控制逐项迁移。

## 8. 剩余工作和完成判断

| 工作 | 具体缺口 | 完成判断 |
| --- | --- | --- |
| 联合状态与 encoder | 已补原仿射控制的折扣推前充分性与值误差界；内容、跨模态状态、cache、预算、偏好仍未形成统一部署状态 | 同一真实任务逐事件对应联合输出、时钟及费用，建立实际编码误差覆盖并保持硬菜单 |
| 四模态生成与训练 | 已有微型四模态重建、文本实验和本轮文字/8×8图像条件控制正结果；真实音视频与自然内容质量仍缺 | 在固定质量目标及完整成本下扩展真实四模态联合任务 |
| 原始递归 NDU | 固定偏好、delta=0的微型θ／φ联合训练7200更新、完整pathwise+score推导及1362项有限检查已完成；偏好形成、随机时钟与一般递归未统一 | selected-path实际Torch资格及训练、部署目标检查，再接真实联合状态中的形成动力学与离散算子 |
| 动态精修收益 | 旧冻结策略在3823外部输入有平均正增益；新joint在359开发输入上随机期望小幅胜generator_only，但greedy及若干actual／seed比较为负 | 同时报告随机、greedy、实际路径和全成本；扩展独立自然任务，校准Q和逐状态改进条件 |
| v4 原请求 | 12:44 的单次只读 provider 查询已明确当前原 endpoint 匹配数 0；历史效果、checkpoint、费用和释放仍未决 | 原身份权威终态、原件及历史效果核对 |
| 普通产品入口 | native 同候选完成的 core/显式 V2 已写入；普通 canonical provider 的真实七 owner 输入、每步绑定与资源结算未装配 | 相同状态、候选、权限、预算和 owner 的完整调用与恢复 |
| 原生最终源码与主线整合 | 固定2bc原四项精确回归4通过；infer-core默认完整包125通过／1原ignored；agentd补齐同版本codex后332通过／6原ignored；Bazel锁检查0且无差异。旧FAIL／TIMEOUT／OOM未知、首次缺前置程序失败均保留 | 其余真实owner输入、默认产品接线与目标main required checks取得实际结果；已闭合固定范围无需重复测试 |
| 实际费用 | 已完成48个独立worker的183,504条正式路径计时；confidence在固定任务上MAC更少但比static T平均wall慢56.26%，HIA诊断桥另慢21.28%。传输、持久提交、能耗、自然模态与云费用仍缺 | 在真实部署分布中纳入全部成本并重新优化，保留重复测量差异、避免嵌套或代理成本重复相加 |
| 泛化及性能 | digits新增完整3,823外部输入与不同官方写者群；Qwen cohort仍已复用，无自然四模态泛化及HIA加速证据 | 扩展自然多模态任务、独立任务单位及匹配全成本对照 |

更多数学核对不能代替真实媒体输出；更多模型调用也不能代替正确目标、梯度和状态推导。报告随实际结果更新，历史失败、未决状态和已完成原件分别保留。

## 9. 相关已发表研究

以下说明方法背景，不替代仓库实现和实验：

1. Merton (1971), Optimum Consumption and Portfolio Rules in a Continuous-Time Model, Journal of Economic Theory。[论文](https://www.sfu.ca/~kkasa/Merton_71.pdf)
2. Duffie and Epstein (1992), Stochastic Differential Utility, Econometrica。[作者版本](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)
3. Zhang et al. (2023), Tractable Control for Autoregressive Language Generation, ICML。[正式论文集](https://proceedings.mlr.press/v202/zhang23g.html)
4. Wu et al. (2024), NExT-GPT: Any-to-Any Multimodal LLM, ICML。[正式论文集](https://proceedings.mlr.press/v235/wu24e.html)
5. Transfusion: Predict the Next Token and Diffuse Images with One Multi-Modal Model, ICLR 2025。[正式论文集](https://proceedings.iclr.cc/paper_files/paper/2025/hash/12678c3948153f4bc391f51e2082bd6e-Abstract-Conference.html)
6. Ghosh and Moharrami (2025), Online Learning in Risk Sensitive constrained MDP, ICML。[正式论文集](https://proceedings.mlr.press/v267/ghosh25c.html)
7. Essakine and Vernade (2026), Tight Sample Complexity Bounds for Entropic Best Policy Identification, COLT。[正式论文集](https://proceedings.mlr.press/v336/essakine26a.html)
