# 固定主线原始 NDU 全局训练审阅与严格支配发现 V1

## 1. 审阅结论

这条主线已真实实现一次有界、端到端的全局有限 NDU 训练：
不是只有零 critic 玩具、静态90维head或纸面自动微分。
四个训练臂共24次真实接受更新，输入 encoder、recurrent body 和输出 decoder 有实际参数变化；
context 两臂的 persistent ContextHead 也得到梯度和更新。

同时，当前结果没有证明 NDU 比 mean 训练更好：
两个架构的 NDU 臂在 validation/test 的共同 beta=.1 效用都略低于 mean 臂；
四臂的最终64条语音逐条劣于静音。
本审阅新增一个严格保存数据结论：保持各臂自己的图像输出、将语音统一换为静音，
在同一个原 mean−sqrtvariance / implicit-H 目标的精确实提升下，八组均严格改善。
这是无需再次模型计算或求根的有限反例，不能把它包装成新部署或成本优势。

原目标是独立图像任务、独立语音任务组成的128原子混合法。
没有把同一输入的文字/声音/图片/视频联合输出 law、动态资源配置、STOP、费用反馈完整接入本训练。
应保留“真实全局有限梯度已有”与“原用户完整控制目标尚未闭合”两个同时成立的事实。

## 2. 固定来源与阅读范围

仓库 TrillionniumFoundation/hepta-private-ci；固定 main commit
31c70c29434b8b7a9a356b827a359b0cbcb4e429；
根tree 8999c782a847fb357697e079f20b6b3eeb434c42；
本轮目录tree abf4c83c550b2eefd60431e1e6d44e0d2ac0cc46。

定义 P=research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/。
README的真实位置是 P/README_ZH.md，不是仓库根下 natural_inputs。
本轮完整取回P的220项库存，未截断；没有据此声称全仓已经再次全读。

完整读过科学包33个文本文件，共201926 B，包含保留的6件源码历史。
这些文件的实际 Git blob/字节/SHA256 分别与原 SOURCE_FREEZE 及 SOURCE_BEFORE 全部核同；
SOURCE_AFTER 与 SOURCE_BEFORE 是同一 Git blob 6df6443feac3bceeded62aa439764b2ce1fac685。
READ_SOURCES.json保留47个来源的具体阅读范围，SOURCE_JOIN.json保留33件逐个接合。

关键原件：

| ID | P下相对位置 / 原包源码名 | Git blob | 字节 |
|---|---|---|---:|
| R1 | README_ZH.md | 52ab9f0c56a00ab682935a4216e07a8873f0ca53 | 18385 |
| R2 | actual/results/RESULT.json | 04d40769c513e279ea3b4175e9b48ccda83dedda | 391831 |
| R3 | actual/RUN_RECEIPT.json | 8c436c8982433bf4591801260a32d1d8ed7840cc | 38034 |
| R4 | independent_review/actual_v1/results/REVIEW.json | 5b77283e53979be5acedcc8515120b8d1b13df0a | 123366 |
| R5 | independent_review/crosslink_actual_v1/results/REVIEW.json | e86bcb6b89014dbbe89b4fce0636497e44229e0e | 8510 |
| S1 | METHOD_AND_PROOFS_V1_ZH.md | 8d6a299634e1537610955ba53c43a036583faec6 | 5647 |
| S2 | PRE_RUN_PROTOCOL_V1_ZH.md | c0cd0f295f9a07103db39c6d5b8818bec4ac5294 | 6411 |
| S3 | training_implicit_ndu.py | e24be0aae02ec02382e52550e06acbc50ba30943 | 6473 |
| S4 | training_law.py | 67482e7c0fa2e59d43c9f976e9ff8fb27e6fb3f6 | 5339 |
| S5 | training_cotangents.py | 35469162017d013d1292e272db494ce98e47194f | 8679 |
| S6 | training_passes.py | 5f90fd569677e946addcf39e16463b1cfa40f77e | 5611 |
| S7 | training_updates.py | 1200279374cac9897298dc594b0dd40d8a08d98f | 5697 |
| S8 | training_update_utils.py | a906e1a8a9a38a63fdd4a61498610ba55988af9a | 2291 |
| S9 | training_models.py | 77a119db5359172231959ec154464404a806fa60 | 8586 |
| S10 | context_stream.py | 7c8b77c7327e9d8fc296a2a195f0ca90265b6daf | 12478 |
| S11 | training_baselines.py | bfcf27c87700871db07e5e018c441f1a3f041ee8 | 2103 |
| S12 | upstream HCSN model.py | 36f6c71d0b01cfab16bb28f2d6e22041587444cd | 13012 |

S1–S11的发布原件在 P/sources/science_repo/ 加各自原仓库路径；
S12的原仓库路径为 tools/hcsn/direct_stem_20261227/upstream/model.py。
完整无歧义路径见READ_SOURCES，不省略为另一个同名文件。

R2全文取回并解析；全部24更新、72试探、group norms、参数变化、质量/费用计数均已读，
所有八组终态保存标量进入本轮独立精确审阅。
R4全文取回，读其检查类别、汇总和范围；282项identity表解析但未将每行都作为人工语义审阅。
R5全文读完。原7.5MB事件段未重新全取/重跑，28件私有PT、14件私有输入未重新加载。
因此不能称本轮独立重算过384次私有梯度。原208966与3593 checks的PASS属于其原执行；
本批新增2628 checks是另一份保存数据精确算术。

## 3. 相对原 NDU，真正已经训练了什么

### 3.1 同一128原子目标

每个实际训练step先用两个独立predictor生成 image64、speech64的continuations。
p_i=1/128，目标是

F=mean(Y)-beta*(sqrt(1+Var(Y))-1)，
H(U)=F，H(u)=1.02*u+.005*logcosh(u)，delta=1、rate=0。

image Y=-.25-MSE；speech Y=-.25-.5*MSE。
统一-.25是固定终值项，不是此step实际MAC、延迟、搜索次数或setup的函数。
四臂beta分别为0/.1；共同评价一律beta=.1。
这是训练源S3/S4/S9的实际profile，不能拿后续四原子head的beta=1/8 profile覆盖它。

### 3.2 全局cotangent与真实模型梯度

S6先完整生成128 Y，S4/S5只对完整law建立一次cotangent。
每块8个样本再次前向，使用冻结alpha对Y作线性surrogate；
torch.autograd.grad沿实际encoder/body/decoder计算图回传，再把16块梯度求和。
不是16个minibatch独立求根后平均梯度，也没有把critic AD当真实credit。

Fence把参数对象/版本/内容、数据、配置、RNG与generation绑定；
重放chunk须与同generation保存的Y字节一致，并核对覆盖分区。
对固定有限确定分布，这种冻结cotangent链式法则等于完整目标的一阶导数；
其有效性依赖实际同点重放，不是自动授予任意自适应样本分布无偏性。

S3另有logits/rate输入导数，但训练调用始终使用zeros_like(y)和rate=0；
因此本轮训练了内容计算图，尚未训练参数化law/actor的概率credit。

### 3.3 参数范围与算序

原始checkpoint为step100，FP32参数提升到CPU FP64。
同架构mean/NDU初始化逐位一致；不是四臂从完全相同架构初始化。
可达且活跃的input_encoder、recurrent_body、output_decoder全部更新；
最后一层不参与读出的gate/out共4 tensors每模态固定，原报告显示其逐位不变。
ContextHead在context两臂各模态有真实非零参数移动。

S8先把g_U乘D=H'(U)得到g_F，再按组以
max(1,||theta_G||)/max(||g_F,G||,1e-8)缩放。
S7固定六个候选eta=2^(-6-j)，j=0..5；逐个实际前向，
首个满足 observed DeltaF >= 1e-4*eta*slope+8e-12 的候选接受；
拒绝恢复原参数，异常路径保留原错误及失败记录。

8e-12裕量、2e-12根残差和80二分是原浮点执行诊断；
没有完整outward浮点误差界，不能直接称严格实数S23。

### 3.4 外层H在这个精确更新规则中的作用

H严格增加，所以固定beta、delta、rate时argmax U=argmax F，
且D*grad U=grad F。
当前算法明确使用g_F构造方向、用F回溯；
在精确算术中，固定其他因素，rho/lambda不会产生另一条精确更新轨迹。
浮点舍入、有限根求解、记录的U值仍可能受它们影响。
该限定已进入采用版S1；source_history保留了先前过宽说法，不能用旧稿覆盖修订。

这不意味着递归NDU的H无用：本轮仅单终端混合法，
没有各层H、动态费用、STOP选择与未来law共同反作用的完整递归训练合同。

## 4. 实际资格与质量必须分开

R2/R3记录真实原ROG CPU执行，Torch2.9.1+cpu、Python3.12.3，
不是本轮Colab完成的实验，也不是本审阅新运行模型。
四臂各6更新，总24；72总试探、48拒绝；384 model backwards，
2176 B8 predictions、11105730560 dense MAC、1601536 block events、
339804160 logical output bytes；135 scalar forwards、28 scalar backwards、10800二分迭代。
科学报告写入前87.60708648秒，原whole tree88.87365903秒。
原supervisor记录subreaper/ECHILD与整树quiescence。
R4原208966 checks/R5原3593 checks都为0 fail；R5接合24更新/72试探/384反向到同generation原事件。

共同beta=.1的终态效用：

| 架构 | split | mean臂U | NDU臂U | NDU减mean |
|---|---|---:|---:|---:|
| original | validation | -0.2775873822391294 | -0.27758901955210136 | -1.63731297198e-6 |
| original | test | -0.27712947687622347 | -0.2771299194832766 | -4.42607053119e-7 |
| context | validation | -0.27876764816264277 | -0.2787770823139518 | -9.43415130905e-6 |
| context | test | -0.278047655408285 | -0.2780505511791248 | -2.89577083978e-6 |

所有臂都比自身initial共同U好；context初值更差，
所以较大的自身改善不能证明context优于original。两个终态架构比较仍为original更好。

最终speech平均MSE：

| 臂 | validation | test |
|---|---:|---:|
| original_mean | .0008973431063187809 | .0007522108317642969 |
| original_ndu | .0008973471933044434 | .0007522147484893148 |
| context_mean | .0012507014578009377 | .0011199199358114587 |
| context_ndu | .0012507064646441548 | .0011199513179730553 |
| 保存静音基线 | .0003065045499297425 | .0001626565077991375 |

original初始speech为validation .00037239308774690354、test .00023034214739253136；
终态比自身初始更差。Context语音比其差初值大幅改善，但仍劣静音。
图像终态比训练均值图像基线好，因此替换图像的旧双模态baseline不足以反映保留图像的可行比较。

## 5. 新增严格发现：八组同图像/静音支配

独立程序只读R2，逐个精确提升保存binary64值，输出1024项全映射。
在八组中全部512个语音MSE严格劣于静音，continuation逐点严格改善；
512个图像项原样保留。不是只看均值，也不是每例挑最优分支。

完整证明见 SAVED_DOMINANCE_PROOF_ZH.md，核心是共同完整cube：
原F在[-9/4,-1/4]^128上满足
partial_i F >= (1-beta W)/128>0；
DeltaF >= (1-beta W)*meanDelta。
原两根严格位于(-4,0)，H'<=a，故DeltaU>=DeltaF/a。
每组精确有理下界为正，约在1.42087e-4到2.30590e-4之间。

独立算术结果 RESULT.json：
24368 B，SHA256 1aefa7bed556605216f38fd08effc43baf08c8329cb532343e4acc567898bcdf；
ATOM_MAPPING.jsonl：
760693 B，SHA256 d2f8c2dfcc41b76882074b23b0e76f8347e1ed78c1996c972c766c9a843066a6。
2628 checks/0 fail，owner .589563538秒，stderr0；源和输入全量before/after一致。
这是保存数据精确计算，不新增任何sqrt或根。

严格范围：真实新策略setup/硬件费用、部署可行性、波形级机器重跑均未验证。
它揭示当前终态在固定输出集合的原有限目标中不是不可改善，
不据此宣称网络参数空间可达更优点、任何分布全局最优或听感提升。

## 6. 两个能解释现象但不能扩大目标的数学诊断

### 6.1 总方差中的任务标签差异

对于固定两个模态混合法，

v=.5*v_image+.5*v_speech+.25*(mu_image-mu_speech)^2。

精确保存值分解已进入本轮输出。终态between部分比例：
original两臂validation约74.98%/74.99%、test约72.61%/72.62%；
context两臂validation约77.59%/77.62%、test约74.00%/74.01%。
这表明当前任务尺度/条件均值差是混合方差的重要组成。
它不是“给定同一输入、多模态联合输出”的协方差或风险，
也不能代替真实联合law qualification。
单独修改Y的模态尺度会改变定义的偏好，不应以“归一化”之名悄悄更换目标。

### 6.2 分组归一化会消去部分全局混合系数

令pi_m固定，theta_m不与其他模态共享，mu_m=E[Y|m]、v_m=Var[Y|m]，
mu=sum pi_m mu_m，s=sqrt(1+v)。直接求导：

grad_{theta_m} v
=pi_m[grad v_m+2(mu_m-mu)grad mu_m]，

grad_{theta_m} F
=pi_m[A_m grad mu_m-beta/(2s) grad v_m]，
A_m=1-beta(mu_m-mu)/s。

整盒单调性给A_m>0。若某参数组所有相关项只属于模态m，
g_F=pi_m A_m [grad mu_m-beta/(2s A_m)grad v_m]。
在两边范数都高于1e-8门时，原方向规则的正标量pi_m A_m被组归一化消去。
这仅是同一点方向代数，不是两个臂在不同点上轨迹相同的证明；
gv_m非零项仍在，Armijo、步幅和后续点也仍受风险影响。
范数门不具有尺度不变性；A_m为零/负、共享参数、可学习pi时不能套用。

已保存168个实际组范数最小.0003460623353617868，均大于门；
这是读原记录，不是重新加载私有梯度独立计算。
不得由原cotangent数值接近或NDU/mean终态接近，直接推出梯度角度相近。

## 7. Encoder完整初值与真实模型的接合边界

S12是输入条件化的 frozen-rate Erlang renewal 近似，
每步由输入形成rate，再做仿射scan；不是本会话此前native400-state/166参数QVI，
也没有真实首达随机路径、触边时间或完全物理reset核。

Original架构沿28/64个输入frame逐步注入input projection。
Context架构的encode_once读取整幅28x28图像或4096采样语音（64frame），
先projection、再flatten、线性ContextHead与tanh形成C∈R32。
每个后续step持续使用C；两层b/ready共128维，初值.5；
并有slot/valid_frames元数据。ContextHead未detach，原actual显示它和inputencoder都已训练。

若把实际完整状态定义为(C_theta(x),b,a,slot,length metadata)，
对该有限确定生成图而言，输入编码成完整计算初值这一接线已部分真实实现；
不能再把它列为“完全没有encoder梯度”。

但奖励target仍在terminal外部直接使用x。
两输入编码C碰撞可以有相同生成动力学、不同target误差和动作排序。
因此“生成状态足够”不等于“reward/control Markov状态足够”。
源码尚无覆盖全部可行动作、STOP、budget和未来联合law的sufficiency界。
本轮固定完整28/64步、fixed law、固定终值；未训练动态NDU调度策略。

## 8. 剩余缺口与最小可实施后继

### 8.1 先补当前代码可见的质量保留，而非重复抽象KKT

最小源码位置是S7中candidate=forward_dataset(...)之后的accept判据。
S6已经返回candidate["losses"]["image"/"speech"]和first["losses"]；
这些是本来就计算的逐样本损失，不需为了质量门另跑一次模型。
可以在新的、独立预冻结训练菜单中同时要求全局F上升与每模态质量不退步；
拒绝仍走现有exact restore及全部工作计数。
若声称严格实数损失保证，必须另加损失算术误差边界；
只有机器比较时就明确保证的是该机器读数合同。

绝对“优于静音”门与相对旧点“不退步”门不同。
当前original初态已劣静音，不能把不退步门写成已经可行的静音质量约束；
需要先提供明确可行的baseline/门控动作，或处理初态不可行。
本轮仅给源级接点，不修改旧代码、不重跑新训练。

### 8.2 原用户目标所需的后续接口

- 同一context下显式联合output law、共享latent/依赖结构、联合payoff和联合费用；
  现有image/speech独立任务混合法不提供这个对象。
- 编码状态同时充分支持生成、终值、可行动作、STOP和budget，
  或给全动作统一的state/model误差；不能只有已选策略上的重建效果。
- 真实action改变生成law时的参数/score credit，以及未来continuation的完整反向链；
  当前zeros logits、rate0的一阶接口没有承担这些项。
- 全时域递归NDU与实际成本进入同一目标，包含setup和被拒绝搜索的真实开销；
  当前MAC/bytes计数是审计证据，不等同于目标已定价。
- 保留质量约束和共同可行域的策略改进；已有retained-policy/质量约束理论可接，
  但不能把当前有限混合终值的优化结果改名为动态最优portfolio。
- 根/浮点/实际parameter write误差和独立梯度资格范围必须如实接合；
  原functional PASS不能代替全局最优或未测数据质量。

这批工作关闭的是“当前实际训练到底做到了什么”的来源歧义，
以及一个可计算、无需新增模型的严格终态支配反例。
不重复已完成的Merton局部KKT，不把延长同一训练步数视为自动解决上述目标缺口。

## 9. 本批执行记录和来源保全

本批仅从已授权正常Git connector读源码/原报告及保存不可变blob；
没有改普通ref、没有provider/H调用、没有原训练模块导入或PT加载。
审阅器在执行前完成源码冻结及不可变blob全读回；执行仅使用stdlib Fraction与保存标量。
首次大命令传输被操作系统argument-length限制拒绝；随后create-only分块复制原输入并核同。
一次V8 TextEncoder不可用发生在第一块已复制后，按该块准确hash/长度核对后继续；
均为文件准备事件，无科学candidate执行。原输入最后全字节与固定pin相同。

SAVED_DOMINANCE_PROOF_ZH.md给完整数学证明；
AUDIT_PROTOCOL_ZH.md给固定菜单、输入身份和失败保存合同；
READ_SOURCES.json与SOURCE_JOIN.json逐项保留完整源身份/阅读范围。
本证明与审核原件单独版本保存，不改写任何原训练失败或负结果。
