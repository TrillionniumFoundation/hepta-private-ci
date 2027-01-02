# HIA 原始 artifact 作业的只读诊断 V1

状态：**UNKNOWN 保持；已定位观测失败阶段，尚未确定首次启动的根因。**
本报告只分析已经提供的原始返回与固定 Git 源码，不启动、重放、修复、退役或重新观察作业。
独立审阅者：general_ndu_solver。原始运行观察由 ROOT 提供；本轮没有新 H/provider 调用。

## 1. 原请求与可证明事实

唯一请求为 `hia_artifact`，key 为 `ndu-hia-drift21-ca8ebade3ce1-v1/retain-source`。
返回绑定为 host `x230`、job `1a2caebc15c-13a23-22c2`。
HIA request SHA256 为 `b7085b98122d6db245e4264bf853e10787221e77418d2d176a9aa5b9f7201273`。
首次调用与唯一一次同参观察均返回 `HIA_OPERATION_UNKNOWN`、phase `runtime_observation`、`retry_action=observe_original`；外层错误为 `INVALID_ARGUMENT`。
完整原始字段转录在 OBSERVATIONS_FROM_ROOT_V1.json，来源明确为 ROOT 既有消息，不冒称本审阅者重新调用取得。

原 process_status/read 返回的 Python traceback 在 `private_job_directory` 第 25 行，对上述 job 名发生 FileNotFoundError。
这与已检源码的逐段目录描述符打开路径一致：`jobs.rs:2420–2475`，其中第 2444 行打开目录分量。
错误提供的是相对 leaf 名，没有给出完整绝对目录，也没有原工作进程的 stdout/stderr。
因而只证明：**该次远端观察器无法在其当时的文件系统视图中打开原 job leaf。**
它不证明原进程从未启动、artifact 从未写入、运行无副作用或历史已结束。

原 inventory 的最终错误是 `durable inventory source row bound exceeded`，没有可用 cursor。
这个失败也不提供该单作业的首次 launch ACK、完整 JobRecord 或终态。

## 2. 源码版本与观察范围

源码固定于 `TrillionniumFoundation/hepta-runtime@aa477e92f51562b90824619d19287f32532156f4`。
已先读该版本 AGENTS.md 及相关架构/工具约定。13 件完整内容的 Git blob、SHA256、字节数和实际阅读范围见 SOURCE_IDENTITY_V1.json。
较大的 provider、jobs、server 文件只对本问题相关段落作语义审阅；不声称全库审核。

该版本 `src/mcp/hia_tool_catalog.json` 的 SHA256 与 ROOT 提供的 catalog SHA 相同：
`e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9`。
这只绑定 catalog 字节，不能证明服务器、remote helper、selected worker 或安装二进制等于本次 Git main。
ROOT 另一个 source_scope commit 的 provider 路径返回 404；不能据此猜测实际安装版本。
ROOT 的 effective_config 显示 host=x230、registered_contract=default、native_helpers=true、worker_release=false，并明确 worker_probe_performed=false、installed_identity_verified=false。
这些是 loaded profile，不是目标探测、安装身份或实际 worker 选择的证明；已有 effect owner 与 release 分支仍需按实际记录区分。

## 3. 固定源码中的请求、作业与报告链

| 段落 | 可核对的行为 | 对本故障的解释范围 |
|---|---|---|
| jobs.rs:4868–4911 | 先持久化原 job 身份，再调用远端 launch | 已返回 job_id 不等于已确认启动或已确认未启动 |
| jobs.rs:4265–4316 | 不完整 ACK / launch 传输错误可进入 launch_unknown，并保存 launch 错误状态 | 是可能路径；缺原 JobRecord/ACK，不能判定本例确实走此路 |
| jobs.rs:4531–4563 | 已有同请求的观察分支复用原作业，不能当成新启动许可 | 保持同 key，不能以新 key 替换未知作业 |
| jobs.rs:4360–4375 | 远端 status 失败保留 status_unavailable | 无 terminal witness |
| native_observation.rs:140–159 | 不充分的状态材料不能生成确认终态 | UNKNOWN 的传播方向符合源码 |
| hia_provider.rs:2407–2463 | 没有确认原作业终态时返回 HIA_OPERATION_UNKNOWN | 原响应不是源语言语法/编译器已拒绝的证明 |
| hia_provider.rs:2228–2662 | 成功报告另有完整性、请求、profile、catalog、worker 等关联门 | 仅看到 request SHA 不足以证明报告或 artifact 状态 |

provider 构造 operation 时 report_artifact 为 null；该字段单独不能证明磁盘上没有 artifact。
worker state_root 与远端 jobs 目录是不同概念；不得用一个目录缺失推断另一个目录也无记录。
x230 是配置 host 标识，x230-ts 可以是 SSH 目标标识；仅凭两个字符串不同不能断言错主机。

## 4. 最小根因候选与验证条件

| 尚未排除的候选 | 已有依据 | 能区分它的原始证据 |
|---|---|---|
| 首次 launch 未到达远端 job 目录创建，或 ACK 未确认 | 本源码允许先记身份后 launch_unknown；当前 leaf 不可打开 | 原 JobRecord 的 launch_state/launch_error、首 launch ACK 或传输错误 |
| 原目录曾存在，后来丢失，或观察器 namespace/挂载/目标视图改变 | 当前 FileNotFoundError 与历史执行不矛盾 | 原 remote_job_dir、最初 host/job 绑定、已有文件身份及实际安装/主机映射 |
| 实际安装的 runtime/helper/route 与所检 Git main 不同 | 安装身份未验证；catalog 一致不绑定二进制 | 受支持的 installed build/helper/worker 身份与原 launch 材料 |

本报告没有证据把其中一项提升为已确定根因，也没有依据提供可直接触碰原请求的修复补丁。
“失去 job 目录”与“从未执行”必须继续分开。原 source、job、UNKNOWN 与 inventory 失败均保留。

## 5. 是否存在受支持的单 JobRecord 只读入口

**在本次检查的公开工具接口与固定 main 实现中，没有找到只按 host/job_id 返回一个 controller JobRecord、且不访问远端的入口。**

1. `process_status/read/wait` 先取得本地绑定，再调用远端 observation；远端错误经 `?` 返回，未单独把本地完整 JobRecord 返回。见 server.rs:3175–3220 与 jobs.rs:4935–5031。
2. `process_list/page` 只接受 host、cursor、limit，不接受精确 job_id；其投影不包含 remote_job_dir、request_digest 或完整 launch_error。见 jobs.rs:221–237、5297–5367。
3. inventory 源扫描/容量门早于 host 过滤与分页。降低页面 limit 或加 host 过滤不能被宣称能解除已有 source-row-bound；见 jobs_inventory_source.rs:312–452 与 jobs_inventory_cache.rs:317–380。
4. 内部 `load_record/read_record_at` 有有界文件读取、owner/inode/type/size 与前后稳定性检查（jobs.rs:468–563），但它不是公开 MCP 入口。
5. 内部 `observe_request` 需要精确原始 ProcessStartParams，并非独立公开的 controller-only receipt 工具；本报告不调用它，也不以 process_start 替代读取。
6. `process_checkpoint` 是已知 PID 的 CRIU checkpoint 契约；`hia_inspect` 是既有 immutable 程序/降层材料检查；都不是此单 JobRecord 入口。
7. 通用 file read 只有在实际授权且已观察到精确路径时才有用。当前没有该路径，不猜 controller 私有目录。

因此，恢复所需的最小观测接口缺口是一个**仅 controller、单记录、有界、无副作用的 receipt 读取接口**，而不是重放或放宽全库扫描限制。

## 6. 可审查的最小接口提案，尚未实现

拟议 `process_record_observe(host,job_id)` 仅打开已经存在的一个绑定记录，验证 id/host、普通文件、owner、单链接、inode、长度及读取前后稳定性。
成功返回允许公开的原始绑定字段、record 字节身份和原 launch 状态；明确 `status_authoritative=false` 与历史结果仍 UNKNOWN。
不默认输出 stdin、环境值、完整命令或无关记录；敏感目录字段必须沿现有权限和受保护交付规则处理。
不扫描 registry，不 SSH，不创建目录，不启动/取消/退役，不改变状态或租约。

一个实现陷阱必须预先避开：当前 `load_record→record_path→jobs_dir` 会调用 `create_dir_all`（jobs.rs:358–368）。
所以不能直接包一层 load_record 就宣称严格只读；新接口须使用明确“不创建”的现存目录打开路径。

必要测试设计（本轮全部未执行）：正确绑定；错误 host/id；symlink/hardlink/owner；超长记录；读取时改变；远端不可用但零 SSH；目录不存在且零创建；无关巨型 registry 不扫描；旧记录缺 digest 时保留 null。
这只是接口设计和测试清单，不是已实施补丁、服务能力或恢复成功声明。

## 7. 退役与摘要不能补造终态

`process_retire_unobserved` 是未来执行 fencing，不证明历史未执行；它需要原 job 的 request_digest。
HIA request_sha256 与 jobs 对完整 ProcessStartParams 绑定计算的 request_digest 属于不同对象（jobs.rs:1897–1946、5181–5196），不能替代。
release/ledger 摘要也不能当作零副作用或业务完成回执。
本轮不调用 retire、不猜 digest、不改 inventory cap、不删除记录、不新建 key、不发布代码。

## 8. 最终处置与范围

保留原作业 **UNKNOWN**。当前可确定的是观察失败位置和公开单记录观测接口缺口。
下一步只有在受支持且已授权的途径提供原单 JobRecord/launch 材料或 installed 身份之后，才可再判定上述候选；本报告本身不授权任何新调用。
本审阅完成源码/原日志文字核对及13件固定内容身份核验；新 H/provider、Python/AST、候选、编译、测试、native、媒体、Git ref 修改均为 0。
