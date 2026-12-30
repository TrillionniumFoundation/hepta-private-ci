# 精确保存来源与 gate 输入合同

## 一、外部实际输入

`EXTRACT_INPUT.template.json` 只接受唯一父 MF bfd325。外部输入包括原独立 DS reader 的完整单档 ZIP、report、receipt、request/start/status/logs 四原件，以及根独立实际准入。所有 descriptor 是完整 `{path,bytes,sha256}`；原 reader ZIP 至多 3 GiB+16 MiB，原 report 至多 128 MiB。

原 reader archive 已保存原 producer 的 receipt/report/sourceZIP、四份 normal envelope 和 reader 自己的完整 input。新提取器从这些**实际原字**取得原 producer 的两片描述，而不是从源模板推测未来值。producer manifest 仍是固定 DS 路径，含 35 GiB/data 与 16 GiB/home 两片，第二片即使为空也要实际存在并核 token/SHA。

两份原 archive 的全部成员均流读 SHA/CRC/EOF。原字 `dsr_archive.py`、`dsr_segmented_reader.py` 和 `reader_io.Archive` 完整复制；原 report、两片 logical SHA、物理 manifest、source/binding SHA 分别绑定，不把 manifest 的 SHA 当 logical ZIP SHA。无第三份整档，无生成/修改原件。

root admission 的 `input_identity` 为新 extract input 删除 `root_admission` 后，按 sorted-key、ASCII、紧凑 JSON 加一个 LF 的完整 SHA256。`witness_path_source_manifest_sha256` 另绑定本包唯一新 MF。五个 root flags 必须由 root 审实际原件后填写；模板全部 false。两个实际 job id 均须与完整 normal 连接，`actual_new_witness_execution` 保持 null。

新入口不把 root flag 当字节读取替代：再次读两 archive、原 sourceZIP、全 source-close、正常退出、完整 stdout/stderr 和实际 receipt。物理模型、全部 codec/ABI 等语义资格继承**此唯一父独立 reader**，不在新提取器重新执行。

## 二、normal 与源闭合

reader normal 由原字 `templates/SAVED_NORMAL.template.json` 的三个唯一空槽填入：source SHA、input path、input SHA。其余 argv/env/executable/key/resources 必须全字相等。producer normal 由实际 binding 的 `normal_contract` 和原 `REQUEST.json` 严格重建。job id、launch argv/env keys、exit0、完整 durable terminal、no-timeout/no-retry、两个流的 offset/next_offset/EOF/bytes_hex 均核。

H `content` 中唯一 text 以其原 UTF8 字节另存，整数由 Python JSON 保留，不信 JS 重序列化。没有 text 的 `structuredContent` 不能替代原字。完整 stdout 解码后必须等于原 receipt；stderr 原封不丢。

父 sourceZIP 固定 8,319,381 B / `c0d1c322a69952b826dec3baa3602cb4739cbd4f363fbf71b43a428bc5c43e8f`，完整 765 成员与 bfd325 file map 逐个核；reader source-before/after 必须等于该完整 source summary，producer 两次 own summary 及 reader 返回的 own summary 也必须相等。

## 三、实际记录映射

| 规范化字段 | 唯一保存来源 | 新检查 |
|---|---|---|
| row/key/identity/history/flow/reset/cash/entry/ticks | 两条 `ds.complete_generation_row_index` 的完整 summary | 固定 current/W/origin；完整唯一节点与合法 rank/history/cash 后继 |
| current ACK | index 的 `receipt` | 全六字段 ACK + 完整 entry pin；不把摘要当物理重新验证 |
| action children | index 与 `ds.complete_node_children` | 全字段、子 identity、实际 predecessor、顺序、所有 legal action 一致 |
| law | `jw.complete_current_signals` | 同 actual parent，T,A,I,V 项序、16 正概率完整归一、全部 law 无闲置 |
| fees | `ds.original_and_new_fee_contract.new` | 四费用原 Fraction；decision/entry/reset 严格为 1/2000 |
| hard | dynamic class 的原 `hard_receipt` 指向 `ds.bound_hard_return` | 同 row/key/node；四硬值、原 mean/min 合成；bundle/seal/target/hard/value 顺序 |
| 原 teacher | 全五类 node value，动态全动作包络与 comparison | 不改原选择；全部相同节点；完整 `RESULT.comparison_values` join |

节点 current ACK < 完整 children 返回 < row index < generation seal；bundle ACK < generation seal < 同一原 target release < hard ACK < class value。新风险输入仅使用被上述关系绑定的 hard、law、费用与图。

`SELECTED_SOURCE_MAP.json` 保存每个实际读取的 entry 的**完整原 descriptor**和每个被读取原 member 的 SHA/bytes，包括 compressed CAS；未以 key 集/序号集代替字段身份。它是选择性 scalar projection 的来源图，不声称重新跑了原物理验证器。

原 `Retained.decode` 的三项返回被显式解包；重新解码的记录保存完整 typed/dense 报告。只有 ACK/header 接回而没有重新 materialize 的物理记录单列 `ACK_only_sequences`，其完整物理语义资格仍由所绑定的原成功 DS reader 提供。两类范围不能合写成“所有 selected graph 在此再次完整验证”。

## 四、GRAPH 与 VISIBLE_GRAPH

`GRAPH.json` 含两个完整 row；每 node 的门字段恰为 key、identity、history、两资源计数、cash、entry、physical_ticks、hard、完整 children、p。p 在没有 flow 的节点为 null。归一化 JSON 将原 tuple/Fraction 变为明确 list/`{n,d}`，完整原类型与字节仍由原 Retained/CAS pin 连接，不反向把该投影冒作原件。

`VISIBLE_GRAPH.json` 只有当前 metadata、legal mask、两 row identity 和固定 μ。没有 hard、p、孩子、teacher、target 或 node reward。actor 不把 row 序号或 node identity 转成特征；这些仅是来源连接键。

费用决定 mask，但 mask 来自原先 target-free 当前预算。原 root fee 的扣款有两个位置：生成状态现金先减 root；价值在 root-own 完成后再减同一个规范化 root fee，这是原 DS 的值定义，不能因“现金已减”而再删价值费用。

## 五、own witness 与原 gate

每 node 三张表独立按 rank 从后向前：baseline 和 proposal 只取自己的已算孩子，optimal 对全部合法 action 取上下端最大。即便 own 选择 Stop，其未选 flow 的 Q 仍使用同一 own 子表生成见证；这正是原 gate 的完整输入要求。

固定实现：

\[
Q_{stop}=H-f_e,\quad Q_r=V(child)-P,\quad
Q_{flow}=\tfrac45(G_{1/4,1/2}(p,V(children))-f_{flow})-P\mathbf1_{\neg entry}.
\]

节点末端扣 `P` 当且仅当还有 flow 时钟；root 后扣原 root fee。initial 使用两个 row-own 值及固定 `μ=(1/2,1/2),h=1/2,β=1/4`。

generator 在 72 位 dyadic 网格上，用 centered variance 和整数 isqrt 生成 `lower`/`upper` 两条 sqrt bracket。原 gate 用 pairwise variance 与平方不等式验证同一 bracket，再逐节点重建全部 Q/value。因此新数据不能只给一个“风险区间已通过”字段。

新增 optimal 每节点/initial 的值必须与原 dynamic 全动作 envelope 逐分式相等。此处是一个额外一致性门，不把 original selected-own upper 当 optimal upper；也不把旧 teacher 动作当新 actor。

最终 `GATE_INPUT.json` 是原 gate 精确五字段 schema：schema、bfd325 SHA、八 prerequisite、两 rows、三 initial。`VERIFY_ROUTE` 独立接回所有原 graph 字段，单独实现同一 visible 特征/共享线性分数及 first-max tie，以覆盖 generator 到 gate 的来源连接。

`ALL_ACTION_Q.json` 是 generator 的完整诊断显示。route 核其完整文件身份，但不独立核该显示文件的每个 Q；原 gate 直接从标准输入重建 Q 并核区间，不以这份显示作为证明依据。它的范围在结果中明确为 false，不能把显示摘要当另一套独立数值资格。

