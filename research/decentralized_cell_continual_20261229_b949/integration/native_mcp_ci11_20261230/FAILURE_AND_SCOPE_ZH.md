# CI11 原始失败与受限后继

## 固定执行与原件

只收取既有执行，不 rerun、不投递科学任务。仓库 TrillionniumFoundation/hepta-private-ci，源码 `1526946ea08eeb388925e570ac286d2c4ae7acb2`，tree `d9533222d8db19dfc33c21418ccbc178d012c885`，run `52884739967`，job `163721927327`，attempt 1。原生步骤于 2026-12-31 02:56:02 UTC 失败，证据收集/上传成功。后继结果不能倒记到此执行。

原 artifact `18299125646`：`cell-ubuntu-52884739967-1-1526946ea08eeb388925e570ac286d2c4ae7acb2`。ZIP 115,724 B，SHA256 `82c7022bcc3384e2676e88aac7a3c1aa3fa6210ac6bf5172c11ab329e276f2a9`，28 个文件完整保留。所有八阶段 receipt 指定 log 的大小/摘要独立核验。另取完整 job log，精确保留连接器返回文本：1,113,809 UTF-8 B、1,112,079 字符，SHA256 `b2c4b57fc8ed1330db2f18e276e38e7f0c7e8b2f2a7c9cf353f57d9d4049ee94`。根代理本地物化原件另有一个尾部 LF；去掉该物化多余 LF 后逐字节相等。原始 ZIP 与八个阶段 log 不涉及此差异。

| 阶段 | 实际结果 |
|---|---:|
| 00 Python 资格控制 | 13 passed，单列 |
| 01 semantic/publication | 32 passed |
| 02 Neuron | 480 passed |
| 03 Artifacts | 219 passed、2 skipped |
| 04 Agentd lib | 330 passed |
| 05 同源 Codex CLI | build exit 0，非测试 |
| 06 Native | 20 项：15 passed、5 failed、0 skipped |
| 07 Worker capture | 6 passed |

Rust 合计 1,082 passed、5 failed，另 2 skipped；实际运行 1,087 项。各阶段 before/after 均为同一干净 source/tree。CLI 563,573,520 B，SHA256 `07cf57528cc502636478cf98e9b59210d7231b55f939323076f8d42c0539d565`，Native 后读回 unchanged=true。

POSTPROCESS_NOT_STARTED.json 原值为 status=not_started、reason=all_native_stages_must_pass；原 POSTPROCESS.patch、.stat 均 0 B。just fix 与 just fmt 均未执行。

## 全部五失败（均有原 nextest 两次尝试）

1. native_public_mcp_projection::actual_native_mcp_public_projection_replays_exact_observations_and_refuses_cancelled_use：0.683 s、0.661 s；router 报 unsupported call: mcp__native_projectionvisible_add；native_public_mcp_projection.rs:89 物理调用实际 0、预期 3。初始化/枚举断言已走过，后续正例未走到。
2. native_q24_encoder::adoption_tests::adopted_native_use_rechecks_training_source_next_source_and_actual_withdrawal_owner：16.597 s、17.773 s；support/native_q24_adoption_controls.rs:44 完整历史收据 Eq 失败。原左右对象全文保留；根代理独立修复，本后继不改 adoption。
3. native_q24_encoder::adoption_tests::published_head_adopts_same_owners_and_next_original_request_consumes_new_generation：17.053 s、17.002 s；同一位置完整收据 Eq 失败，下一请求正例未通过。
4. native_q24_encoder::mcp_training_tests::actual_single_mcp_call_trains_one_row_through_selected_q24_and_dual_owner：0.750 s、0.728 s；同 router 拒绝；support/native_q24_mcp_live_fixture.rs:65 物理调用实际 0、预期 1，尚未进入真实 MCP 标签/双门更新。
5. native_q24_encoder::mcp_training_tests::actual_zero_multi_and_failed_mcp_calls_reject_without_entering_selected_encoder：17.258 s、16.955 s；Wiremock 析构显示第二模型服务期望 2 请求、实际 0。下述源码核对确认重复 home 初始化问题；原 stderr 没打印被析构 panic 遮住的 AlreadyExists，静态定位与原 stderr 区分。

## 实际 MCP 权限阻塞

固定 native_app_server.rs 的真实 connect 固定 client_name=hepta-infer-worker。core/src/session/turn.rs::built_tools 在 MCP/connector/dynamic/extension/core 规划前调用 hepta_model_only_tool_router；core/src/tools/spec_plan.rs 对此 deny-only 身份直接返回空 ToolRegistry 与空 specs。

FINAL_USE_AUTHORITY_PORT.md 第 5 节明确：模型 turn/start 许可不授予工具效果；外部工具必须另有受治理 effect-owner、独立 final-use 权限。实际 0 次 HTTP tools/call 与此门一致。初始化/tools/list 不是执行授权。

少分隔符的日志不是命名根因：protocol/src/tool_name.rs::Display 原样直接拼接 namespace 与 name；canonical_tool_name/现有 core fixtures 使用分开的身份。补 __、换 client_name、移除空路由门、把 mock 输出当执行收据都不能关闭缺口；本后继均未做。

正确路线是其他已有授权 agent/MCP 的原受治理工具 owner 执行，再以公开观测、原来源许可/Memory 进入训练。当前尚未证实完整可复用的外部 effect-owner 观察接入。已写 parser 保持有界生命周期/标签/原 request 绑定的组件范围；不能称 MCP 正向物理集成通过，digest 不授予执行或训练权限。

## 独立的 home 生命周期修复

utils/home-dir/src/lib.rs::set_process_codex_home_override 使用进程 OnceLock，仅允许重复绑定同路径；不同路径返回 AlreadyExists。native_capture_driver_host.rs 每次建新随机 home 后调用此入口，shutdown 不重置它。原第 5 个顶层测试在一进程顺序初始化 Empty/Multiple/Failed 三宿主，第二套违反契约；它先挂好期望 2 请求的 Wiremock，再进入 DriverHost，因此无请求的析构诊断覆盖错误返回。

唯一 Rust 后继将原循环拆成三个顶层 nextest 测试，复用同一 run_rejection/reject、原场景、原期望、原 encoder/权限/成本/WAL 全部断言。仓库 just test 使用 nextest，每顶层独立进程，每进程只绑定一个 home。没有重置 OnceLock、改环境、增依赖、ignore、删断言或放松生产权限。

仅修隔离；Multiple/Failed 仍受 model-only 缺口阻塞，不宣称通过。MCP 训练顶层由 2→4；其他源不动则 Native 20→22。根若同时拆 adoption，最终数量须另核。未运行 Rust/CI/fix/fmt，未派新队列，原五失败保留。
