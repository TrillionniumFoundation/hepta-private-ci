# 全θ原实际实验：独立有理接收阶段 2

## 当前状态

仅静态源码和固定合同。未执行、import、AST或compile；无H、项目测试、科学作业、ref修改。程序只依赖标准库，不import原producer、Torch、模型、adjoint或原interval kernel。INPUT/PROCESS的execute_now=false保留准备状态；ROOT完整审阅后是唯一launcher。

原111件119505796B在接收前后各自完整核bytes/SHA与精确名称、原写入顺序。manifest SHA固定fe18c36851b20d97e39b3662a9e3ee6ce4934997bd5fb07470cb5bcc78a607ce。数学部分读取baseline/mean/NDU各train/eval的48棵树，432个policy节点，6个完整cohort。32份cold参与身份检查，其逐字hot/cold相等和完整参数更新由阶段1正常收据证明；本包不假定阶段1已通过，也不把48棵树说成80次新推理。

阶段1 v1确有receiver层级误读而失败，已在独立v2中修正；保留失败pin。本程序从保存assessment逐字段核自己的实际数据结构，不把任何接收失败归给原producer。

## 概率、真实公开分组与原质量门

从实际五个F32词精确归一化p，再按固定“余数大优先、同余数action index小优先”重建三law：

- Hamilton16：每个合法动作1单位，余下16−|A|分配；
- continuous：1/16+11p/16；
- fine64：先在N=2^60 latent单位分配p，再以(N+11w)/2^64生成动作概率。

后两law只在原五动作合法时定义。核总和、下界及TV≤33/(40N)，再沿原两次各1/2创新构造完整73叶；Hamilton每叶必须等于保存count/1024。

每个新的checkpoint各自重建真实公开partition。root key是保存initial的h0和mask的F32 bytes；child key再附action与第一次实际媒体payload bytes。字典键使用完整literal tuple，hash只作记录一致性核对。不能用context ID、摘要近似或隐藏创新标签条件化NDU。同一literal公开history必须有同一完整保存actor。

73叶的payload indices和path必须符合原物理位置。四项保存exact quality都在[0,1]；重算joint=sum(q)/8+min(q)/2，扣原depth费用10/64、15/64、19/64；结构不完整时payoff必须−1。以整数quotient/remainder重算Q32 ties-even，并核绝对误差≤2^-33。raw payoff与Q32值都须在共同[0,1]域；所有domain failure或incomplete path原样保留，不clip、不删坏叶、不做部分平均。

原32个train κ直接来自固定original_inputs_v2.zip中mapping.json的kind=quality RHS，mapping SHA为f01eab5190e4ce0cb02c93e6f3cdd02776dae1f02f566969fc92e2e2d05067e5。坐标严格覆盖8context×4modality。三law分别重算32期望质量及exact margin。eval使用同一law、同一live baseline的32个nonregression条件，不拿train κ替代它。

## 局部证书：只检查保存端点

权重w≥0、W=sum(w)>0。本接收器使用第二原始矩式
μ=sum(wv)/W，Var=sum(wv²)/W−μ²，
与原producer的central-squared-difference式独立对照，所有Fraction结果必须精确相同。固定三个profile：

1. mean：α=0，值精确为rhs=μ；
2. recursive_mean_variance：α=1/4，值精确为rhs=μ−Var/4；
3. implicit_cubic_q8over9：α=1/4，H(u)=9u/8+u³/64。

implicit只核原lo、hi：都在[0,1]和2^-80网格上，H(lo)≤rhs≤H(hi)；若H(lo)=rhs则hi=lo，否则hi=lo+2^-80。H′=9/8+3u²/64>0，所以这足以认证唯一原根区间，无需重做80步求根。

每个local保存的weights、values、normalizer、mean、variance、rhs、interval、inverse完整字段都必须匹配。原inverse中的comparisons=80是保存工作记录，接收器自己只做2次端点多项式求值。实际local和implicit计数遍历后与原RESULT的计数核对，不预填成功。

## root/global包围与量化误差

在共同[0,1]域，CE对v_i的导数为p_i[1−2α(v_i−μ)]。α≤1/4保证非负且行和1；implicit再除H′≥9/8，因此固定law的局部映射单调且不扩张。该结论不外推到域外或概率参数优化。

同一root类A内context prior为1/|A|。所有root STOP质量与全部child group质量之和必须1。每个group包含其literal公开key对应的全部物理叶；零质量组保留且不除零。用child下端作为root lower local输入、上端作为upper输入；单调性保证root真值夹在lower.low和upper.high内。外层按|A|/8相加得到固定经验cohort的global enclosure。相同上下端输入必须保存相同证书，按原producer规则只计一次local。

共同域和不扩张给global raw-vs-Q32误差≤2^-33；比较两个checkpoint仍使用原2^-32 margin。这个界不包括未知目标评分误差、codec导数误差或总体泛化误差。

## 冻结选择与负结果

程序先只构造三个train assessment，再计算原资格：完整、域有效、三law各满足全部32κ，以及continuous/implicit严格未量化提高。唯一合格者可选；两个合格者必须用认证区间严格排序，重叠不得新增选步或tie-break。整个TRAIN_DECISION_FROZEN包括原mean/NDU比较、质量负margin和reason必须相等。

然后解释eval，核两个候选原32nonregression、primary NDU、distinct旧CE和uniform-content B；selected_before与selected_after保持原冻结选择。最终未部署/未宣称全局最优和总体泛化旗标保留。原实际selected=null不是源码预填结论，必须由原数据的门槛重算产生。历史8baseline树的全部指定字段与payload也重比，保留differences；不迁移旧fixed-catalog上界。

## 未证明部分与失败保全

legacy CE只重构全部正count atoms和8192总count，绑定原η、canonical input SHA、保存区间的代数关系与门槛比较；不重算exp/log包围。因此旧CE门是“绑定保存证书后复算比较”，不能称新exp/log严格证明。新NDU端点证明独立于旧CE胜负。

数学认证对象明确为“保存F32 policy words和保存exact payload qualities”。没有重新前向、VJP、生成head或相对raw targets评分。bank接收目录可见的BANK_FILES仅是size/hash元数据，原raw target bytes须另接收；ROOT已在保全它们。未来独立decode/quality另需固定数据处理菜单，不暗增本包工作。无法从只有SHA的head/逐context VJP承诺恢复其原值。纯数据程序也不独立观察远程job终态，必须由ROOT原同一job正常记录提供来源。

全过程不改变原科学菜单、预算或输出。CPU工作90s/wall150s，RLIMIT95/96和alarm155，单件8MiB，总读512MiB，最多4M checks，RESULT≤2MiB；无子进程/网络/H/求根迭代。新输出目录exclusive。普通异常及已装handler的信号在可行时写FAILURE后抛出；硬kill不能保证Python收据，ROOT必须保留原session终态和stderr，不能凭未出现FAILURE认定成功。阶段1 v1/v2默认signal路径也有同样限制，本说明不改其已冻结源码。

当前静态冻结没有任何新的normal执行结果。ROOT唯一实际调用完成后，才可报告实际检查计数和已通过范围。
