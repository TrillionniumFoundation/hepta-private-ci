# H36 权重终值族 V1：有限 API 与普通验证入口

状态SOURCE_ONLY；仅纯记录算术可调用API，实际执行须由Runtime绑定。没有owner控制器/runner或source自动获取。
所有入口必须提供同一个原inherited_work.Work与fresh dict trace。Work上限/绝对期限沿原代码，family冻结其limit/deadline_ns/started_ns。

## 公共签名

prepare_recorded_family(binding_raw, member_records, *, expected_binding_sha256, work, trace) -> PreparedFamily
evaluate_point(family, weights, *, expected_family_digest, work, trace) -> PointEvidence
new_cover(family, *, expected_family_digest, work, trace) -> CoverState
sample_cell(state, index, weights, *, work, trace) -> CoverState
split_cell(state, index, coordinate, cut, *, work, trace) -> CoverState
prune_cell(state, index, *, work, trace) -> CoverState

输入原字严格bytes，members严格tuple，weights严格tuple[Fraction]。布尔不能替代整数或Fraction。
binding严格canonical ASCII JSON，无重复/多余字段；所有顶层字段由binding.FIELDS闭集检查。
SHA字段必须64位小写十六进制；identifier至多96个ASCII字母/数字/_.:-。
schema=hepta.h36-weight-terminal.v1；purpose=RECORDED_OUTPUT_ARITHMETIC_ONLY。
evidence_kind只允许PROVIDED_RECORDS_UNAUTHENTICATED/SYNTHETIC_ORDINARY。
family_id、parent_generation、source_generation、task_digest、owner_snapshot_digest、execution_budget_digest、objective_version_digest、law_digest、
fee_clock_digest、base_graph_digest、target_tuple_digest、owner_run_id/epoch/revision、slot/progress/tail_mode、members、paid、epsilon全部显式提供。
这些源/owner摘要都保留原声明，只有输入bytes与预期SHA、真实fee_clock定义、目标tuple相等做内部核；它们不是运行来源认证。

member记录沿原QualityEvidence的全部两模态字段，不得提供一个scalar loss替代F32原字。
K=1..4，每份<=131072B；image784、speech4096、有效speech前缀1..4096。exact目标和资源/请求scope必须一致。
各member id唯一，重复原字允许表示冗余同分量。未知真实caller成本不能被填0。
paid非空完整K个bool；unpaid weight=0，paid weight>=epsilon，0<=epsilon<=1/paid_count。
单Fraction<=128bit且共同权重LCM<=128bit；epsilon/split端点<=512bit，拒绝而不舍入或隐删轴。
slot0..35，progress四原轴界；未TAIL需sum(progress)=slot，已TAIL允许更早冻结进度。

## 返回与原始证据

PreparedFamily保存原binding、members、精确Gram/den、原生成节点、ID映射、prepared原字摘要、同一Work和Journal。
它的私有构造token不是认证边界；新namespace根本不提供owner操作。
PointEvidence保存同点原权重、整数W/Q、tick_value、唯一Cn/T修正、当前完整路径、全图政策、三件原字和Work snapshot。
result的work_before在98,304入口预留后；entry_units_before保留此前计数。result的work_after在编码内部，final snapshot在point_return内部，均可能早于末check。
current_path对已TAIL输入只包含真实剩余WAIT，不能拿全图的自由策略重新规划。

CoverState保存全部非空/empty cells、父原件引用、实际已返回点、best point及原状态JSON。
每个empty含精确sum_lower_gt_one或sum_upper_lt_one证据；只它们排除global upper，仍完整保留边界。
非空pruned/unprocessed一律保留upper；没有point时lower/gap为None。不可把None转0。
new_cover只允许family当前没有头；各后续调用只接该Journal当前头。不同Work、family、声明版本不得拼接。
旧状态及失败子状态都保留，当前头只在记录与末check通过后更换；这只是进程内顺序，不是持久化anti-rollback。
不允许caller提交一个外部point cache来跳过重新收费的evaluate_point。

## 首错、未知与容量

trace保留inputs、原Work、primary对象和原traceback、partial_operations/原quality traces、完成Gram/节点/点/记录前缀及provisional。
最晚返回check失败可能原字已进Journal；returned=False，旧cover头仍有效。原字不回写为成功，不自动retry。
Journal只在内存保存原bytes、长度、SHA和顺序；64MiB/128件为新记录日志cap，不保证整个heap或真实owner存储。
82个预定名字含4point attempts与64cover attempts；失败也消耗对应形状计数。不保证所有形状能在100M/300s完成。
source_authenticity、actual_owner_admission、physical_bank_cost、natural calibration保持None；execution_permission=DENY_ALL。
普通验证只能说明声明算术路径，不证明真实银行存在、同自然联合law、隐式free模型调用或全参数训练。

## 普通入口

tests/test_terminal_family.py::TerminalFamilyTests，8个方法，无main guard；使用标准unittest module模式。
tests/synthetic_inputs.py只有明确synthetic canonical I/S fixture工厂，不保存或生成生产bank；其源码只有未来Runtime会执行。
旧source129全部原件逐字保留，新production9模块及普通2模块独立存放；完整import roots见ORDINARY_BINDING_V1.json。
计划：8 prepare（5返回/3拒绝）、4 point入口（2返回/1假prepared拒绝/1末检查失败）、9 cover入口（5返回/4拒绝或晚失败）。
sample_cell包含的point已计入4，不能再次加计；总公共调用21，返回12，拒绝/晚失败9。
3次原numeric.sweep均计划完整返回，其中一次public point末检查失败；原inverse/tree/native/model调用0。
另有7次权重辅助准入、3次mask算术辅助，均同原Work计量；不写新测试runner。
真实计数、时间和成功与否必须以未来Runtime原件为准；原300秒class Work不是保证在较短外层ordinary期限内完成。
