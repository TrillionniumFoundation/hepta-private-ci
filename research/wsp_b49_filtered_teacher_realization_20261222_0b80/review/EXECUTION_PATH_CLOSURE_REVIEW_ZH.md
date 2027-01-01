# B49 固定 filtered teacher：输入绑定执行路径闭合复核

## 结论与审阅范围

**本次指定的五项输入绑定要求已进入实际调用路径，未发现剩余的输入来源阻断。** 结论仅针对下面固定源码的静态接线。预检尚未由本审阅者运行；这不是 177 世界预检通过、teacher 可实现、模型质量改善或运行资源合格的结论。

前一份 8,170 B《INDEPENDENT_INPUT_BINDING_REVIEW_ZH.md》已经独立核对原 metadata。此次接续不重复读取那些 metadata，也不查询 H；只读取新增/修订源码及其字节身份。不读取 708 个科学载荷、不导入目标模块、不计算 BFS、g 区间、模型、LP、DP 或 PMF。已有 metadata 结论沿原报告及其固定 SHA 引用。

## 五项要求在执行路径中的位置

| 要求 | 已审实际接线 | 范围与判据 |
| --- | --- | --- |
| 必须使用原 seal 的 filtered B49 角色 | `precheck_inputs.bind()` 同时核原 GLOBAL_FILTER_SEAL、filter manifest、CASE_INDEX、RESULT；逐 case 把 `filtered.direct_belief49` 与所选 teacher 文件、长度、SHA 相连 | 角色明确为 `filtered_direct_belief49`，不是 raw B49，也不沿用旧 q147 teacher。某 case 的 filtered 与 raw 恰好同字是允许事实，不用“SHA 必须不同”错误地否决 |
| 四角色和 177 状态轴一致 | `bind()` 核 case 字段、ordinal/output_name、唯一 case_id、分组、split 和状态总量；reward CASE 项与其 manifest 的 OWN 条目相等；`load_case()` 再核 OWN 轴及 H/Q 引用与长度、mask、teacher 合法性 | 恰为 177 世界、76,984 状态、最大 1,035 状态、708 个唯一载荷路径；角色仅 teacher、Own、H、parent Q。索引/manifest 来自原有生产者，不读取新世界 |
| reward CASE/RESULT、三个 durable 和 producer/profile 链完整 | `predecessor_checks.verify()` 先核 filter、reward_export、parent_producer 三个原回执及 producer RESULT；返回其已经读取的 source/metadata/body 绑定。`bind()` 再比对 reward 三 metadata、profile、parent body、seal reward 两 metadata | 新增联结使用原已读取的 producer 字段，没有再读 producer 或增加数组。sealed E6 parent action pin 与 reward 的 parent action manifest 条目相等；不为此打开 parent action 载荷 |
| 历史选择记录不能成为未核隐式来源 | 新执行 `bind()` 不读取旧 q147 `SELECTED_INPUTS`；仅以冻结新 index 的四角色，逐项连接原 filter/reward manifest 和完整 seal | 原准备器中旧选择记录的身份已在前一轮独立 metadata 复核确认；新执行不把该历史中转文件当额外真实输入权限 |
| 严格分阶段白名单及有界读取 | `run_once.main()` 在资格阶段不给 predecessor/payload 路径；之后 `precheck_pipeline.run()` 首句为 `bind()`。`bind()` 开始只开放固定 metadata/receipt，所有轴/角色/producer 比对完成后才统一开放 708 路径；`Reader` 再逐文件核固定字节、完整 SHA、稳定 FD、总额与次数 | 任一绑定失败不会走到 `load_case()`；后续失败保留为不完整事件，不能解释为无冲突或不可实现。白名单仍限已冻结固定输入 |

## 已闭合的具体遗漏

初版 inputs 虽分别核过 producer 完成记录和 reward manifest，却未显式把二者的 metadata 身份连起来；现已要求 producer `metadata_inputs.reward_manifest/reward_case_index/reward_result` 与本事件相应三项完全一致。producer 的 `source_files.ORIGINAL_NUMERIC_PROFILE.json` 与新 index 所声明的原数值 profile 相同，producer parent body 与 reward manifest 的 `PARENT_BODY196.f64le` 相同。seal 中 reward manifest/case index 的 pin 也必须一致。

另补了 177 个唯一 case_id，及 seal `source_actions.E6_BASELINE` 与 reward `PARENT_ACTIONS.u8` 的逐 case 身份联结。以上是对已存在且前一轮核过的数据链加执行断言，没有改候选、状态、teacher 或角色。

准备器原先生成 `INPUT_INDEX_DRAFT.json` 远端路径，而 runner 仅接受 `INPUT_INDEX_FROZEN.json`。最终准备器现在逐字复制原 index 到后者，并在协议中记录同一路径、长度及 SHA；runner 对路径和全文件身份再核。修订保持 index 原始字节不变，消除了预检开始前的机械文件名失败。

## 调用顺序和结论边界

runner 先读取并核冻结 protocol、执行源和固定 input index。随后才建立封闭白名单，执行纯内存资格；该资格完成后才能进入 `precheck_pipeline.run()`，其第一步是 `bind()`，再允许逐 case 读取与支持遍历。因此准确表述是“资格先于外部前序 metadata 和科学载荷开放”，不能说整个事件在资格之前没有读取任何 metadata：冻结 index 已在启动时读取。

`load_case()` 核四角色的完整长度及 OWN 引用，pipeline 对真正支持行的 48 个 H 和固定 Q0–Q3 进行有限性/范围检查。它没有重新逐值核全部 76,984 行的 H/Q 有限性；已有原生产者记录可提供历史身份，但不能把这次局部有限性检查改称全缓冲数值重新验证。

profile 的联结证明本事件引用的是先前已验证的 producer/profile 记录，不等于新机器环境被再次复现。三份 durable 回执的完整日志、同步及无取消/超时条件在输入链内验证；本审阅没有重新调用原 job 或查询当前 host。

本复核只签署所列源码的输入身份、阶段接线和必要调用接口。完整数值区间数学、资源/终末实现及最终运行批准另由 ROOT/HIA 负责。`ExactBudget.result()` 在固定复制源中存在，与 pipeline 的收尾接口相符。

## 固定源码身份

完整八文件长度与 SHA 见同目录 `EXECUTION_PATH_CLOSURE_INPUT_PINS.json`。关键修订为：

- `precheck_inputs.py`：8,798 B，SHA `208726914abd7c59710aad51afa96862b51825aae1ea3ff429a316c7fb51bef3`。
- `predecessor_checks.py`：3,082 B，SHA `f765f101bcb31e7a6b1e098579dc5c176d3bfc1e8cf4c1394c4dad55a85473f9`。
- `precheck_pipeline.py`：9,514 B，SHA `e8cf025895727941dd6082701d8912a91266262a463810267951e903cc062c07`。
- `run_once.py`：18,910 B，SHA `2bb450911cf29fbd347b3ef30bef7c7c9e842185bc33308a95deb9f7ad55c8d0`。本轮对这版追加核入口、冻结路径及资格到 pipeline 的调用段；完整运行封套仍以 HIA 审阅为准。
- `prepare_execution_protocol.py`：4,343 B，SHA `61b4c1e49625af1dd1d3a501c21d45c15ae0c4f9feec7b3479838d3c16414abe`。

所有科学计数仍为零。本报告是只读源码复核，不授权或代替唯一正式事件；后续封版须记录实际执行源身份，不把复制来源的旧 pin 当作当前源码 pin。
