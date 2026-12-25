# Mixed96 保存候选准入与有限搜索独立静审

## 结论与范围

本轮全读 endpoint_admission_review_v1 的 12 件（87,081 B），包括四个 Python、两份完整差分、MIXED_INPUTS 与来源协议。首末全文一致，另以读取文本重算 UTF-8 长度和 SHA256；SOURCE_MANIFEST 为 e97676071a6c98341d778b4f7147d93db115436c71e672a3d0fc6ed0995cdc87。在本批已交接口及所读依赖范围内，未发现新的确定阻断。

本轮只读文件、比较文本、核字节身份及手工推导控制流；0 import、0 AST、0候选函数调用、0 Fraction/LP/秩/exp/log、0模型/NPZ解码、0资格/科学、0 Git。额外只读实际 sparse RESULT 与三份 CHECK 的原文，用于确认其保存字段和原身份，不重新验证科学值。未对104件科学输入重跑准入，也未把Root报告的实际24项通过算作本审新执行。

## 逐项审阅

1. e96_endpoint_inputs.load_tables 首先读取固定 execution/MIXED_INPUTS.json，再按明确相对名读取104件。清单静态核为每遍6,116,642 B、最大单件908,030 B、104个互异合法相对路径；连同31,664 B计划首末两次，完整读取为210次、12,296,612 B，落在256次/32 MiB帽内。每文档仍≤1 MiB，计划≤128 KiB。没有从目录发现额外输入或替换缺件的逻辑。

2. 原 strict 的32成员+index保持原 index_check/publication_check；三份admit包含原输入与完整proof，24份candidate仍调用原字值验证，并检查完整wrapper。按原实现共有3 input_parse、3 independent_proof、24 independent_slot，即30个原ProofArithmetic实例。本接口没有重新求LP或形成旧slot。

3. sparse总结果/manifest、每seed的INPUT/CONSTRUCTOR/CHECK/MAPPING与原实际input pin相互绑定；E96原reservation/full21角色、mixed原56件对应的候选/verification/original words/RESULT/manifest也通过全字节pin衔接。每seed八槽实际调用e96_pair_slot.verify，并核保存候选、保存原始64/32基点和原slot。24次新verify分别保留完整observations；0新form、0新sparse constructor/checker。保存status没有替代当前字值重核。

4. 若任意读取或数学准入失败，第一异常锁存、后续清理错误单列，finally仅重读已成功登记的输入与计划。成功才要求全210个读取complete且close_returned、首末相等和三表完整。compare只移除经过非负整数检查的wall_ns/cpu_ns/elapsed_ns；其余费用、失败、返回次数和确定性字段走原identical递归类型检查。父端新复核费用因此仍须单列，不能称与child成本相同。

5. 原 weight_inputs.inputs_snapshot 固定三seed的generator/actor/checkpoint和数据十件容器pin；admitted_model仍从这些原NPZ按固定源码载入。新prototype在任一trial前再核实际模型完整21角色与E96保存基点一致，旧64、新32参数的F64 hex同时匹配ORIGINAL_WORDS和固定表。它不是把802B等NPZ容器当512B参数，也不拿原已编辑模型替换STEP600。完整21角色约束实际值，原容器SHA由原loader和首末input snapshot承担。

6. Search仍为k-major/seed升序的24槽，只接受本批明确mixed96 schema且全部qualified的固定表。每seed首次实际accepted后，其余槽只标not_run_after_first_accept；构造qualified不等于真实五门通过。complete须处于running、已恢复、证据关闭、完整五键，并调用原validate_decision。任何技术失败锁存failed_incomplete与not_run_due_failure，已选择值在整搜索未完成时仅provisional，不能产出all_rejected或已完成接受。

7. 三seed各首个实际trial仍必须执行，故原BaselineReuse.finish要求三个已闭合origin在这一固定全qualified表下成立。origin只有在trial、模型恢复、34件原输出和16卷均完整关闭后可复用。新prototype继续在physical前保存RESERVATION，先close_trial再Search.complete；并未为补origin另做baseline。hit的实际forward/copy为0、缓存节点重构与IO另记，均由未改原BaselineReuse/staged_work承担。

8. e96_work仅派生原费用字段：已完成原64 reference的4,608次加E96的4,608次，合9,216 upstream reverse；新endpoint仍0 reverse，不把两次上游当本轮新调用。forward/MAC/节点/cheap/条件CE计数及帽原样，双参数copy由已审core_v2 MODEL_ROLES单列。本批没有增加预算；新增准入计算占用原科学时间，超限仍incomplete。

9. 两份差分均从固定父全文机械反构成功：Search为4个hunk、+6/-9；prototype为7个hunk、+28/-20。Search去掉的原no_common_strict_reference_direction分支，仅因为本批明确绑定三seed全部positive且24槽全qualified，并非一般声称κ=0不可能。prototype其他异常/恢复/数组首末/observer/grad/最终输出路径继承原字节。

## 仍属后续装配的边界

本批已明确execution_ready=false。父端两个candidate数组/两角色复制序列、full96 Armijo独立重折叠、来源发布授权和完整最终库存尚未在此批交付；本审不将未交部分判为通过，也不增加另一套owner或资格。Root实际H0/双EOF和发布回读继续由原正常派发链负责，纯文件JSON不负责查询或伪造终态。

新的96维候选不继承旧64历史candidate相等结论。原staged TRACE缺失及robust保存值诊断H1保持原状，本批不修复它们，也不读USPS或据其选rho/k/seed。本轮认可的是已交准入/搜索接口的静态一致性，不是新96端点质量、NDU或泛化收益。
