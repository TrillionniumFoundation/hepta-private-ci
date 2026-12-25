# 完整策略列 v3 与 fixture overlay 独立静态复审

## 结论和来源

限定范围内未发现新的确定阻断。v2 的 F1 在 v3 中闭合：同一完整已观察历史上的行动须一致，且索引须映射到冻结行动身份。此结论相对于独立冻结的信息投影，不认证真实事件披露或模型目录。

完整读取 candidate_v3 14 件、candidate_v3_fixture_revision_01 7 件和 3 件 v2 父源，共 24 件、167519 B；首末全文、SHA256、版本相同。40 项仅作源码和手算审查，未运行。没有 H 作业、import、AST、fixture、LP、模型、decoder、exp/log、Rust 编译、Git。薄入口尚不在本报告范围。

v3 根为 /home/qian-qi/.cache/ndu-complete-policy-column-source-282018167c22-v1/candidate_v3；SOURCE_MANIFEST.json 为 4118 B / 368d92362eb90e1b6461c860fa6b7165ef095dcf6ed10cbee454b54cf39c010e。overlay 为同级 candidate_v3_fixture_revision_01，其清单 2030 B / 570464d0b23eb9987bc818e8a7d620ec8bd4972e6087f56fb11dba1f46c79f66。逐文件 pins 在 READ_IDENTITIES.json。

独立重构 v2→v3 两文件，共 11 hunks、+25/-7：export 6 hunks +19/-4，fixtures 5 hunks +6/-3，完整字符均相等。math/law/trace 三核逐字不变。overlay 2 hunks +27/-2 完整重构 247 行 helper，生产核不变；CASE_PLAN 除 schema 和追加说明外，原字段全部相同。v3 五发表组为 387/351/462/424/365 行，overlay 为 311/391，均小于 500；实际 Git numstat 仍由 Root 核验。

v2 原件及 F1 反例保持。原 core_v2 独审 MANIFEST 为 703 B / 8dd32446bb5aa3c7d4982c84ced7123b36213677857e45fd304298a4c7699017。五个不变 Rust 文本沿用该历史范围，本次未重新取得 Git 内容或编译；两个 capability gate 仍 Unsupported。

## 信息一致性的证明范围

information_contract 位于独立 SHA 固定的 law 中。旧 full-tree.v1 明确 Unsupported；新版 full-tree.v2 配 joint-counts.v2。缺契约、目录或投影均拒绝。初态表逐 context 对接公开 input_sha 和初始观测 digest，并检查恰好完整消费；context_id 仅用于证据定位。

行动目录绑定 model/source SHA、state_index、预算、horizon、eta 和投影 SHA。每个节点的 state/index、Refine 局部 index 或 Emit、action_id、modeled_units 须命中目录。同一 action_id 全局仅允许一种 kind/descriptor SHA/parameters SHA/modeled units，不能用相同局部编号伪装同一行动。

投影表覆盖每个给定正质量 law atom，无遗漏、重复或额外项。旧完整 owner_trace 检查后，每个 Refine 的观测 digest 须等于该独立投影。信息键只含公开输入、初始观测和完整过去 action_id/已揭示事件序列；不含 context/node/state/index/atom/world/session、权重、未来 reward/output。先核当前行动，后追加当前结果，Emit 也核一致性，且保留 perfect recall。

旧核已验证完整正质量有限树。新核遍历所有叶路径的所有决策，因此每个出现过的完整可见历史有唯一行动；按该映射可定义有限支持上的确定适应策略。目录与旧 trace 分别验证每个 occurrence 的本地合法性，不需假设 state_id 可见。未出现的历史、真实目录生成及事件披露语义仍未认证；producer_or_disclosure_authenticated 明确 false。

## 新案例与物理数值契约

隐藏/可观察成对例的根质量均为 3/8、1/8、1/2。隐藏版本在相同根后事件分别选择 Refine a1 和 Emit，必拒 nonadapted_policy_same_visible_history；state 标签不分割信息集。可观察版本两事件确有不同冻结 digest，三路径成本 8、9、6，期望 57/8、最大 9；总 return 全 0、叶 moment 全 1，故 root moment 1。访问数 3+2+1=6，信息集 5，模型预算 4/horizon 2 满足。

perfect-recall 正例成本 9、7、6，期望 29/4、最大 9、根 moment 1；访问 4+3+1=8，信息集 7。最近 action/event 相同但更早事件不同，允许后继行动不同；最长四个决策恰耗四个 modeled units，三次 Refine 满足 horizon 3。

其余新拒绝逐项核过：相同可见初态仅改 context 标签仍拒；缺信息契约和缺目录 Unsupported；伪造策略事件而未改独立投影拒绝。overlay 注册 slot 0=a0、slot 1=a0.alternative 并更新合成模型和目录身份；节点与每条相应 trace 都 index=1，而 action_id 保持 a0。三条旧 verify_path 在预期拒绝 catcher 外先须返回，随后新目录门拒 frozen_action_index_binding，排除了旧轨迹门本身失败的解释。三次前检不增加 Fraction 运算，但属于实际时间工作。

原 32 项的名字、顺序和预期保留；按新版检查先后，原数值/路径/decoder/区间/输入错误仍命中声明的拒绝。位帽例仍为 attempted=3、returned=2、第三个检测值 6142 bit 超 4096 帽。总 40 项为 5 正例和 35 指定拒绝，均未运行；不得把旧 32 项历史声明当作新版资格。

路径概率仍是 context 权重乘完整 joint counts。root moment 与期望物理 MAC 用同一质量，且每路径 MAC 上限独立检查；没有把风险 tilt 或 modeled units 当物理概率/成本。reward/successor 配对、完整正质量枝、终止 decoder/owner trace 门不变。

saved_interval160 保留原叶证据，精确加权后仅根端向外投影。exact 适配仍重读冻结输入，拒任何 interval（含零宽），遵守 128-bit 下游帽。信息核不作 Fraction，也不认证给定 moment、decoder 或真实模型投影。合成 catalog 正例不是实际 producer。

## 资源及后继入口

新信息核上限：256 states，每 state 至多 8 Refine+1 Emit（2304 项），16384 atom 投影，512 初态，4096×33=135168 决策访问，8192 信息集。旧每文档 8 MiB、输入整数 2048 bit、返回 Fraction 4096 bit、单 Work 250000 次不变。

旧成功算术界 3+2N+11L，在 N≤8192、L≤4096 时为 61443；exact 适配每列另至多 2 次，八列最多 491560，但这是多个 Work 的合计范围。目录/tuple/SHA/JSON/三次旧 trace 前检不是 Fraction 工作，不能藏入该计数；失败路径也不能用成功界冒充实测账务。

CASE_PLAN 声明 work/final/H=20/27/30 s、512 MiB、CPU100，仍待薄入口执行。直接调用 fixtures.run 的入口须自己拒 -O；候选模块只在 __main__ 拒绝。未知异常、全局截止必须失败，不得吞成预期拒绝。新入口必须绑定 v3 加本 overlay，不能沿用 v2 未冻结草稿冒称新版通过。

结论限于 F1 的源码修复及 40 项手算预期未见确定阻断；真实有限资格、薄入口运行时与真实 producer 各自仍待核验。
