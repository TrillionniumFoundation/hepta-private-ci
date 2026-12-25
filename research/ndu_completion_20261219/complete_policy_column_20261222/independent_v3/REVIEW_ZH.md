# Policy-column v2 → v3 信息结构独立静审

## 结论与范围

完整读取 v3 全14件105748 B、v2 的9件64371 B，共23件170119 B；首末全文、版本、大小、SHA相同。v3清单为368d92362eb90e1b6461c860fa6b7165ef095dcf6ed10cbee454b54cf39c010e。
原 math/law/trace 三源逐字相同；REVISION_03.patch 的11 hunks、25增/7删精确重建 export 与原 fixtures 两件。
在已读信息结构源码范围内，未发现 v3 确定执行阻断。相对于独立冻结 catalog/披露投影，动作 index→稳定身份与全可见历史选择一致性已实际接线，Emit 也受检查。
有一个窄回归覆盖建议 C1：新 index 反例仍带旧 trace 不一致，不是“旧 trace 自洽、catalog 映射错误”的独立反例。指定错误码能核新门先触发；不能因此声称该反例完整区分旧 F1b。建议仅在 create-only 后继修 fixture。它不是本次发现的生产核误放行。
未读 materialized Rust五件和 patch applicator，不扩大为这些源已独审。0 H进程/import/AST/候选函数/fixture/模型/LP/exp/log/SMT/Native/Rust build/安装/Git；只有读取、手推、字面patch核与报告保存。

## v2 的确定原缺口

v2 export第44行只核 action_index 为0..7；第102行以(state_id,action_id)查law。law第33行也只按state/action_id建key。
trace第54行仅比较该路径 Decision.action.index 与node.action_index，两者一起填错不能由相等门识别。
export第94行 history只是node-id路径，未建跨叶的可见信息等价类。每条trace合法，不能推出整树是单一非预见政策。
这是源码证据，不是声称执行过v2反例。

## v3 catalog、投影与实际接线

export先核两份完整SHA，要求law v2含information_contract；旧full-tree.v1明确Unsupported。原joint count/reward/successor/sample仍经未改law核。
information.py第28–60行把model/source/budget/horizon/eta/states绑定到projection_sha；state_index等于目录顺序、state_id唯一。Refine列表下标为slot，Emit单列。
每个稳定action_id跨状态复用时，kind/descriptor/parameters/modeled_units必须相同。第86–94行同时核node state/index，以及(state,kind,slot)对应(action_id,modeled_units)相等。
export在建立每个node时调用node_action；原verify_path把实际Decision.index接到node.index，路径信息核再使用同目录。因此不是未消费的metadata。
稳定行动语义仍条件于真实catalog producer。原owner缺action_id/descriptor投影接口；摘要身份不是执行器语义认证。

第68–81行核完整initial表与每个law atom恰一条projection，多个hidden atom可映到同一digest。
第118–122行由当前path的child反查唯一atom，并核trace event等于独立projection。修改policy trace不能另造披露。
初态context_id只用来查证据，不进信息键；key使用声明为公开的input_sha及initial_observation_digest。实际输入含隐藏部分时必须先有对应真实投影，不能无条件套该profile。

第109–123行key=(initial,ordered history)，每次行动前比较，Refine之后才追加(已核action_id,已核event_digest)。它保留全部过去，不缩成最近observation。
node/state/atom/session/context标签、权重、未来reward/output不进key。同key在整次export共享choices表中必须同(kind,action_id)，包括Emit；不同policy的export彼此不混。
原全正支持、有限tree、全node可达及context终态质量保证成功时所有正质量前缀都被检查。verify_path先核完整records，再进入information.path，finish核initial集合完整。
故成功时choices给每个声明的可见历史一个单值选择；每个支持内前缀在某条完整被核路径上，这证明有限支持内适应性。不能扩为真实披露认证或未声明支持外的政策证明。

## 新 oracle 的独立手核

hidden分支从同一r开始，两个atom投影均为visible.same；left选Refine a1、right选Emit。root后key一致而choice不同，必须报nonadapted_policy_same_visible_history，未依靠缺枝、预算错或pending。
同公开初态但不同context的反例同步修好owner trace，根动作却Refine/Emit不同；context标签不能掩盖。
伪造event反例同时修observation/after/下一before/最终snapshot，保留独立law投影；旧trace自洽仍须报policy_invented_revealed_event。缺合同/目录有各自Unsupported码。

公开投影确为left/right时，允许不同动作。三路径物理成本8、9、6，质量3/8、1/8、1/2，故期望57/8、最大9。净return全0、factor全1，root moment为1，不需新exp/log。
三个叶路径长度3、2、1，总访问6；root重复一次，信息集5，与固定oracle相符。
perfect-recall正例更早事件left/right不同，最近event与前一步action均相同；当前允许a2/Emit不同。路径成本9、7、6，质量同前，期望(27+7+24)/8=29/4。访问4+3+1=8、信息集7，与oracle相符。
这些预期来自显式路径/成本手推，不把producer passed当真值。两个正例均为synthetic，不是科学接受点。

## C1：action-index 反例的隔离度

information_fixtures.py第202–203行仅将root node.action_index改为1，base两条root trace的Decision.action.index仍为0。
当前新node_action先报frozen_action_index_binding，错误码断言能核这条门先触发；若仅删除新catalog门，旧verify_path仍会因0≠1报refine_action_binding。
因此它没有构造“旧trace完全自洽、独立catalog错配”的旧F1b反例，不应如此描述。
最小后继可保持case数与生产核，独立冻结一个已有slot1→另一action_id的catalog，同时将node及所有root trace index改为1，而node仍声明原action_id。
这样旧trace不掩盖身份错配，新门必须按原错误码拒绝。原v3必须保留；本报告没有执行或代写修订。

## 数值、费用与未闭合范围

原math/law/trace三件逐字相同；exact/interval160区分、leaf原证据、root向外投影、物理joint counts、initial/逐步MAC、path budget、modeled budget/horizon与decoder门保持。
新信息核不创建Fraction。离散帽为256 states、每state8 Refine+1Emit、16384 atom投影、512初态、8192信息集、4096×33=135168路径决定访问。重复历史仍计数且比较，超限为incomplete。
原8MiB单输入、250000 Fraction尝试、2048输入位、4096返回位帽不变。规范SHA/字典/tuple开销不等于零CPU，且与Fraction计数分开。
40声明cases为5正/35指定拒绝，尚无本次执行。后来runner的实际资源/H终态、真实catalog和披露、反事实全支持、物理observer/decoder/moment数值来源均须另有真实证据。
当前actual Rust owner仍缺完整producer，authority=deny_all。静审不把pending来源或来源SHA变成数值/语义认证，不提升whole NDU或生产权限。
