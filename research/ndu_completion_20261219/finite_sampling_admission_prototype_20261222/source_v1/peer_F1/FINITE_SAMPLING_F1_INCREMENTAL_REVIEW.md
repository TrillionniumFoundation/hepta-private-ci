# 有限条件采样 F1：相邻层后继独立增量审阅

## 结论与审阅边界

原F1在新的相邻层限定profile内已闭合；未发现本次修订的确定新增数学/接线阻断。该结论不删除旧v1/v4的问题，不把新prototype的11例记为已执行，也不把本次邻层审阅扩大为整个新BigInt算术核、全部11个oracle或全部来源的独立全面资格。

绑定最终INDEX79d4cf4ed206a6628f020192c7e0179740b23219（7589 B/SHA bc822baf715d90232702bf52225a132e18d8a906394fcf70476b1876b842d7f7）。14新对象301245 B完整读取；加4个准确旧父，18对象410572 B首末全文/长度/SHA相同。语义重点为r2/v5两补丁和影响段、PROTOTYPE §5、prototype完整atom邻层门、C11及其固定entry接口。未执行Function(kernel)、fixed entry或任何候选，0模型/H/host/ref。

原v1独审保留：REVIEW991656c261579a4a80ea1547da59fe62d217fbbc，STATIC26a30612930b3f54e8464c079b1c9b12225cb0f7。原TV/置信常数的已完成窄审不因rank修正撤销；旧未限定跳级的t+1结论仍不能直接使用。

## 精确修订

- sampling r2正文 a5db59e9e6c5473387866edb8d9cbf1176449d37、合同67ac2612599a7c0d5ca09e2fcea1f806bf3475e8；patch1db45e9445ca15952c62bf309c39519a1906a51d，10hunk +23/-9，两个文件正反完整字节重构相等。
- encoder v5正文9510d42c23872e3f8f0ec90f284d1c3da4eb8700、合同49b074ea25880c4071479cf8b595d62cdbf178b6；patch8f86cc76ab7ec9b283056cd2d6d0846ce3a37c47，7hunk +14/-9，两个文件正反同字。
- 原sampling parent仍按历史v4 pins记载；本包独立提供v5并明确r2更强的邻层前件。没有静默重写父文或把历史例重跑成新证据。

## F1为何被这次前件关闭

原rank严格增加允许跳过层；若某被跳过层L<1，则Delta_(t+1)不能自动包住更远child。旧报告中的非终端反例仍有效：T=3，root的一个action直达rank2的identity节点，另一个到rank1常量0；L=(1,0,1)、d=0、terminal error1。旧层式给root界0，实际identity路径误差1。它不依赖“提前终端是否默认补齐”的解释。

r2 §1.1 L13和§1.2 L33、S12/S13证明L190–205，及v5 §2 L41，明确每条传播continuation边必须相邻rank+1。跳级需在冻结/采样之前显式identity展开，并重算层、目录、共同盒、L和误差maxima；不沿用旧L。早停分两种互斥归属：
1. terminal child若使用e_T，必须identity吸收到T；
2. inline terminal assessment差进入本步epsilon_term/d，不重复放入child终值误差。

因此每个受传播child确实在t+1，三角不等式及Lipschitz归纳可用；S14的乘积展开和S19的critic/actor递推不再漏层。identity的原费用、执行状态、信息、物理时间保持，不新增paid Emit、driver flow、观察、操作或policy自由度。跨深度状态副本必须保留原policy限制；这一点未被“证明用补齐”省略。

这些前件是使用修订定理的义务，不是prototype已自动证明任意原DAG的合法展开。现有相邻层旧有理例的源码/实际无需改变。

## 真实源码邻层门与C11

finite_sampling_admission.js 8e45796ac2b1b72c66b1aa58a8b5675bbacf4bd4：
- L149–157先校完整层action目录。
- L176–190保留每个atom的count，包含0；归一化不删除它们。
- L212–222遍历整个row.atoms，L216核child rank域，L220无条件要求childRank===row.rank+1；没有count>0的guard。路径预算也在该完整循环内。
- L269–275的Delta/Enew/Eold仍是相邻层递推，入口已拒绝未补齐skip；没有谎称已实现一般DAG nodewise算法。
- L218先记录当前atom，拒绝时保留current_row；L284–289在全部最终门完成后才设置complete/accepted。

FIXED_INPUTS的C11使用rank0/a0→child_rank2；q0=1，另两atom零频。声明预期NonAdjacentRank于structural_budget/r0L/a0，parses1、rows_entered1、rows_completed0、counts3、atoms1、rank_steps0，与源码控制流相合。固定entry逐项比完整semantic及structural字段，C11并非空过滤器。C11本身不是“零频skip”的直接试例；零频也必查的结论来自无条件完整atom循环静读。未运行该例，也未补造额外测试结果。

## 一般DAG推论与统计范围

PROTOTYPE_ZH.md §5.2的nodewise推论正确地改为Delta_v=d_v+L_v max_all_structural_children Delta_child，终端e_v；critic递推对应增加rho/alpha。逆拓扑归纳和共同菜单max给相应误差/regret；空continuation集max取0，inline终值误差归d。该推论不沿用旧层级product公式，不放宽合法lift、pasting、精确预算及跨副本一致性。文档明确它未由当前JS原型实现。

两补丁逐字重构确认TV/S7/解析样本量块未变。原有限alphabet单侧union (2^k−2)exp(−2nε²)、S7的20na²≥7(k+q)b²、固定n行内iid/行间无需独立、同批全盒uniform以容纳后选critic/actor、独立risk representation和零频硬门仍保持。原型accepted只表示条件于外供误差/目录/witness的精确算术，不证明iid、表示充分性或真实runtime identity。单risk列不升级为全部逐输出约束，样本外/数据重选目标也不在保证中。

## 限定建议

无需为本次F1再改r2/v5。Root若决定执行，仍须独立接受完整新prototype和固定11输入/预期；本报告只给F1语义闭合与邻层接线结论，不能替代实际11返回、预算计数或全新算术核全面审查。
