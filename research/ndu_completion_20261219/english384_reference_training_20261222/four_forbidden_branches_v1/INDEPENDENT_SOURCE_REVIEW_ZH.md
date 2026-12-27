# Four-forbid-target FIT64 risk search：独立源码审阅

## 结论

本次发现 1 个确定的正常路径阻断：已封 risk_entry.py 要求一个新的 INPUTS schema，但 INPUTS.json 被逐字保留为旧 schema。它会在导入 adapter、读取三份科学输入并调用 oracle 之前失败。最小修复只恢复 entry 对原 schema 的检查；原 INPUTS 字节、三科学文件、oracle、clock、base adapter 都不需要改。

除这项已定位问题外，在下面明确的固定源与有限 profile 范围内，未发现第二个确定正常路径阻断。本文不声称源码审阅证明 H 必然完成，也不声称任何新分支已产生科学结果。修复后的预期 entry 已在审阅缓存中逐字构造并给出 SHA，未执行。

## 审阅对象与读取范围

Root 授予一次 immutable GET；已全文核 EXECUTION_BUNDLE：
blob 1ca32a23dc7ec9088c92df799368a3b23b6e11d5，
1,498,738 bytes，
SHA256 a357677b88baa8dcb254ee1e4125d7e6609b9307aaabbcfaae902ae5c14f6fe2。
GET 后立即交回窗口，余下均为缓存内审阅，0 Git/H/host/fit/model/rollout。

22 个内嵌 payload 的完整 UTF8 bytes/SHA 全部与清单相等。完整读取新增 fit64_restricted_risk_adapter.py、risk_entry.py、risk_start.py、risk_runtime.py、materialize_risk_run.py、CONTRACT、BUDGET、AUTH、输入/限制/源冻结、完整两份材料化模板和科学请求模板。原 finite_risk_oracle.py、common_clock_reference.py、fit64_risk_oracle_adapter.py 与本审阅者此前完整缓存逐字相等，分别为 47,205 / 18,142 / 29,744 bytes。

附加完成 51 项纯结构接合：SOURCE_BUNDLE 中的 12 原件与外层 payload 同字、11 项 freeze pins、全部 source byte sum、config 中完整 bundle 字串、AUTH、原 INPUTS/restrictions pin、三份原 H sidecar 全字与 53,453 byte 合计、request 的完整 config stdin 和 materializer 源串、相应 pins、science freeze 参数。把 PARENT_DELTA.patch 的全部 5 文件 hunks 反推为父全文，分别核得其声明父 bytes/SHA；所有 child 上下文逐行相等。这些是源码/字符串核验，不是 Python compile 或候选执行。

## F1：确定 INPUTS schema 不相容

包内 source/INPUTS.json：
- 1,425 bytes；
- SHA256 ed77432d5536b7c293985c4e905a9fcf5ba4be589e892d192be9b4e6150abd0b；
- 原 blob eaad4b1296ddb3c1e0c9dd9bed722952ee56dd0d；
- 实际 schema 为 hepta.fit64.risk-run-inputs.v1。

已封 source/risk_entry.py 的第 115 行却比较
input_spec["schema"]=="hepta.fit64.risk-four-corner-inputs.v1"。
故必失败；它与 Python 语法、内存、数学结果无关。该 entry 原字 23,210 bytes，SHA256 352912e7485a43a66e560ed702374316ffdfa73cfa75d8ed0ceb9ac7368e6edb。

最小修复仅把该一处字符串恢复为 hepta.fit64.risk-run-inputs.v1。完整预期修复版：
23,202 bytes，
SHA256 93045a239e5b796ca8c66b4ca8778c4d1b0f93f5f44c63a8bfce41773ed2830f。
审阅者已经在缓存保存这份完整原字。原 INPUTS 与 pins 保留；freeze、嵌套 bundle、materializer 中固定 bundle/freeze pin、config/request/清单等派生身份按实际 entry 改动重建。建议作者静态接合显式比较 INPUTS 的实际 schema 与 entry 接受值；这不是新增实验或资格。

本报告的修复意见只覆盖上述精确一个字面替换。后续若重封 source hash 不同于此预期，不能自动套用“只有该修复”的结论；如果全文相等且派生身份已由 Root 核回，原有科学源码审阅结论无需重做一次科学调用。

## 四分支覆盖与上界

新 adapter 19–57 行由实际 800 Q24、原 Boolean legal4 构造原 canonical key，检查旧排序编号 223/222/233/232 与目标 1/2/2/1，核完整两个左 packet 等号、两个右 packet 等号、非退化与共同 controls。审阅中也独立解析源中四个完整输入，核 4×800 有界整数、这些 whole-packet 等号、共同 controls 和原全 true mask 全成立。

79–120 行从 queried T2 roots 沿原强制服务走到首 choice，检查没有先前选择，首 choices history=[]、局部 t=1，32 个 cell 对 64 worlds 正质量互斥覆盖，四角各 2/64。它依赖完整公开 packet 算序的加性不变量，不把普通向量平行四边形当成单侧 RNE 后仍成立的等式。

221–234 行每支先复制 adapted node map，再独立复制被改 node 与 actions；只删除该角原目标，保留其他原合法 0/1/2/3。其余三角不受修改。原 legal mask 与 query_input_q24 明确保持；没有为未来 native reader 隐藏被删的竞争动作，也没有把 audit key 当额外模型信息。

完整 native 类必避开至少一个旧目标，故包含于四个受限确定性公开表类的并。重叠 OR 的最优上界是各分支有效上界的最大值，不能相加或做免费 I0 动态选择。上界只约束原 paid queried native program；独立无 query 的 cheap fixed_LR_emit 是比较程序，不被偷换为 queried slot0。

每支返回 registry 后保原 canonical key→原 key_id→branch key_id 的 join，避免结构剪枝导致重编号后把另一个输入当原角。原 solver admission 只从保留 roots/actions 访问结构闭包；未访问 raw nodes 和多余原 choice_keys 可保留。每张返回 selected policy 的 admitted choice map、shared key 一致性、原/受限双菜单、整数双风险≤(10,11)及 mass/64 条件风险都核回。

### 独立 scalar-teacher fallback 的准确来源

_solve_branch 309 行不把 oracle 的 null upper 冒成 oracle 已认证 0。它使用 base._saved_ep11_value 读取原完整 scalar teacher 在 queried 程序的 I0 EP11 上端；该函数核 prefix_L 的正质量 64 加权和与原 episode value 相等。原 teacher 放宽了当前 key 兼容和双风险约束，且保同一程序、law、两段 nonlinear prefix、service 与 terminal assessment，所以它独立上界每个受限表类。

当本支 oracle 给出合法 upper 时取 min(saved_scalar_upper, oracle_upper)；如果本支 admission/work 限制未给 oracle upper，仍可明确使用这个已保存完整 teacher 的独立上界。科学输入身份、基图及 prefix 接合在调用各支之前由原 base admission 核过。CONTRACT 已说明这个来源，最终结果保留 saved_scalar_teacher_EP11。

仅完成且明确 infeasible 的分支可从并集中省略。WorkLimit 不会被省略；lower 仍可为 null，oracle_complete=false。最终 max 只作为 native upper，任何返回 finite-table lower、positive_lift_witness 或没有 rectangle 的情况都不冒称 native lower/参数实现。若全部分支报告 infeasible，代码保 native_upper=null 并明确报告该状态，不伪造有限最优值。

## 风险、prefix、seed 与计费

原两风险质量与 support/branch 计数逻辑完全沿用原 finite_risk_oracle；全程单 law、确定性策略类，不扩 randomized 或 multi-law。

_prepare 与 _prefix_graph 各做一次；后者沿原 I0→prefix_L→prefix_R→T2 接回两次 duration1、P0 的原服务，再交原 oracle 先条件均值后 flow。它不改成一次 duration11，不把 nonlinear prefix 的正权均值换成普通 node 平均。所有其他服务 callback 也强制原 duration1/held_P，调用原 clock.flow。

seed_by_gid=None 明确仍会触发原 solver 内部 sorted-allowed 首项表评价。四角只删 1/2，因此初始 slot0 保留，内部 seed 走原 charged LR。每支 fresh meter，seed 和 frontier 都纳本支 4096 flow / 196608 exp-term 预算；4 支总上限 16384 / 786432。基线风险不另外调用 _fixed_route_risk；cheap 的既存 EP11 值和风险来自同次保存 teacher。所有内部 seed 仍是新 DP 工作，未被说成“没有计费”。

无需改动风险 oracle、flow 核、scalar teacher、readout 或候选模型。真正的参数实现与外部部署均未发生。

## Rectangle 扫描的结论强度

返回 policy 只扫描正质量可达 choice keys。它不假设仍是旧 88 choices，也不假设初始只选 1/2、后续只选 0/3。按完整 controls/mask 分组，检查互异非 3 slot 的交替四角；这是确实足够排除原 native 加性 reader 的必要条件反证。最多240 keys、192000 feature words、28680 left pairs、65536 rectangles，最多保存32个例证并保总计数。

没有 rectangle 不证明可实现；它还会漏掉没有完整四角的更长有向 cycle。源码与结果字段已明确 necessary-only，未把零 blocker 升格为参数成功。该 scan 不计算新 native scores，也不调用 model/teacher。

## 执行壳、输出与材料化

warnings preload 保持在 risk_start 的首批 import，原 runtime 模块/文件/map before-after 观察、原三科学输入和 old RESULT/MF、三份 H sidecars、source/AUTH 首末原字/metadata 核验均保留。所有候选模块在完整 source snapshot 后导入；当前 4 个 pinned import 与 freeze 接合。只有独立新 root/run 写入，不改 old scientific artifacts。

每个完整 branch 先单独 create-only 写入并全文回读，再继续下一支；若后续失败，已持久化 prefix 保留。current_branch 仍属于 caller 的 owned adapter state；未写成完整 branch 时由 SCIENCE_STATE 保存可捕获的现有前缀。不可捕获的 host kill 只保证此前已写原件，源码未承诺恢复一个尚未返回的 oracle 的完整内部状态。

正常12输出的逐件 cap 总和 32,899,072 bytes，小于统一 33,554,432-byte write cap；每次写前进行整件 reservation。SCIENCE_STATE/终端 RESULT/manifest 的首错和晚错仍可令总体失败；in-memory complete 不覆盖写入、close 或回读错误。H0 与 oracle exhaustive、native realization、正增益分别记录。

材料化器保持 create-only 新 root、12 source＋AUTH＋3原H sidecar＝16 payload，另一个 receipt＝17文件。7个 Python 源仅 compile 后丢 code object，发生在任何目录/文件创建之前；材料化不 import/run 科学代码。两次完整16件回读、固定路径集合、模式/metadata/pin、run_v1不存在与首晚错误保留均核。全部材料化模板的原源串、config stdin、sidecars及pins已比对。Root仍只填已声明AUTH四字段和相应完整实际digest；本审阅没有伪填未来 H0、branch结果或采用状态。

H120/work90/final110、512 MiB科学壳、256 MiB材料化等预算是有界调用合同，不证明平台一定能完成四次搜索。此次不新增任何执行或资格要求。
