# b05b25 原生六阶段验证：完整结果

## 固定来源

受测提交：`b05b25b1fd5481637bcc5d2122c0f88c82228bd7`；Git tree：`07a27b662c6b43e68dc807b2ea6dc5eeb610bada`。本目录只证明该版本的真实执行；后继修复、bootstrap、Q24 polish、owner memo 和 Native typed Replay 另记。早先 `4195f9c6841e8089a19ff9c2832b0171c151cda7` 只封存前两阶段，本提交补齐其余四阶段并保留原检查点。

主机 macOS 26.6.2 / Apple arm64，Rust/Cargo 1.96.0、just 1.58.0、nextest 0.9.146。完整原 Cargo workspace、原 nextest 配置和 Cargo.lock 均保留，未造缩减 workspace。正常 Git cone sparse checkout 物化 codex-rs、脚本和编译所需 docs/modules/MODULES.json；无关 research 二进制未复制。SOURCE.json 记录具体路径和身份。Cargo.lock SHA256：`7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a`。

唯一 job `1a2c89ba2b7-49c7-27308`，UTC 2026-12-30 20:19:33—20:47:33，终态 exit 100。终态 stdout 351153 字节、stderr 0 字节，完整持久且无截断。各阶段原日志/JSON记录命令、源SHA、工具链、开始/结束、返回码、日志摘要及 tracked status；queue.py 为实际脚本，QUEUE_PLAN.json 为原运行计划。

## 实际结果

| 阶段 | 实际结果 | 退出码 |
| --- | --- | --- |
| registry 筛选 | 12执行/12通过，200 filtered；含2项 sensor_core_registry | 0 |
| learning-artifacts 全crate | 210执行/209通过/1超时，2既有跳过 | 100 |
| Agentd 完整lib | 321执行/319通过/2失败，没有过滤 | 100 |
| 六个 Agentd owner 集成target | 25执行/25通过，1既有跳过 | 0 |
| Neuron Q24 新反例筛选 | 编译失败，0测试执行 | 101 |
| Bellman 全crate | 123执行/123通过 | 0 |

阶段范围有重叠，不将通过数求和声称独立覆盖。失败后继续预先列出的独立阶段；未删除失败、提高60秒限制或终止Rust进程。未跑完整workspace/all-features，尚未最终 just fix/fmt。b05不含后继9个bootstrap测试，Neuron反例和polish均不能记通过。

## 未通过项的原始诊断

1. Owner测试 `owner_service::tests::dependency_view::real_owner_dag_enforces_node_bound_at_256_without_recursive_stack_growth` 两次约60.019/60.026秒超时，均未达到 `view_256_begin`。真实setup完成128次发布后仍在构建；累计publish为50.619/47.188秒，request prepare为0.319/0.351秒。详见02日志和PUBLISH_SETUP_DIAGNOSTIC_ZH.md。同次registry复用/Register索引未在此次闭合超时；后继exact signature memo仍待新固定源实测。
2. Agentd `objective_input_replay_keeps_real_provenance_and_current_explicit_permission` 的第二个clean TempDir未canonicalize，真实HeptaFleetRoot拒绝macOS symlink traversal。原共用socket短路径修复已经生效，本轮不是此前十项SUN_LEN失败。后继仅规范测试根路径，保留生产拒绝。
3. Agentd `revalidated_durable_run_start_uses_admitted_source_identity_and_exact_fence` 原预期把10,000,001微秒向上取整为10,001毫秒；当前不延长窗口的生产值为10,000。后继须绑定start+total微秒预算并验证真实到期行为，不能仅换预期数字。
4. Neuron `anchored_head_campaign_quantization_tests.rs` 的glob导入带来父pretty_assertions宏与标准prelude宏歧义，共12处E0659，测试二进制未编译。原反例本次没有数值运行结果，后继显式导入已有宏后仍须完整Neuron验证。

## 已通过内容的边界

完整Agentd lib中，canonical material、live Prompt registry、selected evaluation hooks、provider/factory超时、writer等待后admission截止检查和selected owner晚到交付拒绝真实通过。六owner target覆盖publication、有限update、trajectory、campaign、terminal owner和decision Replay绑定，共25项通过。Bellman123项为原主线整crate真实回归。

这些结果不证明普通请求已经安装完整七owner provider、自然任务质量提高、自动奖励、BP全面替代或全部研究blocker闭合。三fixture修复独立源 `e3dafde781729d69ec51bbd2d8bb35a10170a134`（parent `3d0dc6f4e36ac29b3f19bca5ebf9bd58af5a6709`）已Git回读但此报告封存时未运行。统一后继 `e468c34cfab97c3649c9cfb0082ae7f02823c311` 将另行生成Bazel锁、固定提交并验证；不得回填本次统计。
