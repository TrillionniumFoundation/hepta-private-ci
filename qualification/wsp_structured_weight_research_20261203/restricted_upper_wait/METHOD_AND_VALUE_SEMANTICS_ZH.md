# A阶段：一次已证 WAIT 切削后的精确上界传播

状态：源码/协议准备，0次执行。原finite-cover科学输出不变；完整独立WINNER5核验收据、root审查和冻结身份是本阶段前件。

## 精确价值语义

U、C和L均不是F64 DP近似值。原GRAPH.json中的p、fee、terminal先逐个解码为对应binary64字的精确有理数，随后所有Bellman乘加、比较和max都使用Fraction。

U来自 `representation_v2/actual/ORACLE.private.json` 的 fixed_B 数组，元素是十进制整数 numerator/denominator。原geometry.load_worlds逐项精确验证

    U(s)=max_a T_aU(s)

并验证全部相等动作集合，不以容差判断unique。C来自固定0cc的 `recovery_v1/actual_v1/VALUES_PRIVATE.json`，candidate_values是规范约分后的 numerator_hex/denominator_hex。其实际动作由保存的3条RN score字及固定终止score字在原合法mask上first-index选出；逐状态精确检查 T_pi0 C=C。L在M取U，其余取C。显示float、旧ORIGINAL_KEEP_values F64或网络Q分数都不参与替代这些精确价值。

有限DAG和非负边系数允许逆拓扑归纳，故任意固定-B-cover策略的精确价值V<=U；若V>=L，实际选中a必有T_aU>=T_aV=V>=L。这就是N必要性，不依赖DP舍入包络。本阶段仍验证上述完整8688个存储等式，但它们是等式检查，不是重新求原U/C。M的唯一性、正概率闭包和根等式都来自精确有理比较。

## 分析动作域与唯一新DP

先令各状态分析动作域为完整旧N。所有旧U最优动作都在N，因此这种必要删减本身不改变U。然后只将IID_006 / state7的域从[1,5]变成[1]，依据独立接受的WINNER5必要OUTER原球排除证书。其他2130个多动作状态不选任意witness。

这不是修改真实合法mask。旧N只是目标可行策略必须满足的分析限制。以后构造每条score-OUTER，仍然对原fixed-B cover内全部实际竞争者比较，包含被分析切削排除的动作。

在改变的IID_006图中，用分析动作域的正概率边构造state7祖先集，只按逆拓扑顺序更新该集合，其余状态/其他15图复用原U。保存每个访问状态的全部动作价值、完整argmax、旧/新上界和严格改变清单。明确记 **new_restricted_upper_DP=1**；没有新策略价值DP、模型、RN或优化器。

每个根在M；M内旧N是唯一oracle动作且其正概率后继闭合，所以祖先集不能交M。逐状态查表策略“在M选oracle、外部选0cc”仍在所有分析域，且在state7已是WAIT。它给出V>=L的策略存在性，因此本阶段必须验证L<=U_cut<=U、M和全部根的上界不变。失败只意味着前件/实现问题，不能当作新的目标不可行证书。

## 新必要动作与权重行

一次传播后，对全部状态形成

    N_cut(s)={a in analysis_domain(s): T_aU_cut(s)>=L(s)}。

逐状态验证其非空并为旧N子集。原6557个单例不能改变。每个新单例产生原Q147、原cce6中心和同source49误差域的必要比较：

    (A_a-A_b)delta >= mu_b(q0)-mu_a(q0)-E_a-E_b。

不加入正margin或solver guard。相等first-index条件只放宽，不强制可选性。全部旧2729父行和M190按原H及精确RHS重建并保留；矩阵F64字仅用于逐字身份，每个系数必须能精确转换。新行另存源state/动作/H行SHA和原行到新行的映射。

报告同时区分“已经知道的WAIT1压终止5那1条必要比较”和“上界传播额外带来的比较”。如果后者为0，结论就是此次传播没有得到额外单例权重信息，不追加搜索或重跑。全部多动作N_cut保留为析取。

## 资源、准入与限制

外部总预算10CPU/20wall。内部9.5CPU/19wall检查留出退出开销；RLIMIT_CPU soft10/hard11，watchdog19秒。任何prefix、失败、超时都保留，不延时重跑。外部成本完整包含waited child和owner从进程启动到最终收据前的RUSAGE_SELF，wall从owner导入后开始且包括prevalidation；收据装配写入和owner退出另述边界。

前次全输入/N/行检查约5.4CPU为成本数量级参考，本阶段没有测得耗时或实际规模。标准库精确算术和缓存原件不占GPU、不启动其他云owner。只有完整source/protocol/独立cut证据经root审查并先保存后，才可唯一执行。

本阶段不投影lambda、不调用LP/QP/SOCP、不生成候选、不给新可行/不可行结论、不使用fresh128。若产生新必要行，下一凸松弛或有限分支研究另立协议。研究图动作5是固定终止通道，不是金融Put证明。
