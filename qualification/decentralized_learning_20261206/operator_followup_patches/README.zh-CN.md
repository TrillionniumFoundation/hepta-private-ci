# 后续限定修复与源码组合

本提交以 common780 原生证据提交 bcb80a3011e1fcdb3de3053d4d217505d5bcb391 为父提交，合并三项已独立限定验证的修复。Common780 的旧测试身份不会被倒算为本组合再次执行过。

1. Formatter 按 13 个精确历史 Rust snapshot 的 SHA256 与 Git blob 保护原字节，missing/changed/link/invalid policy 在任何 formatter 前拒绝。活跃 Cargo 源和其它 qualification Rust 仍进入正常格式流程。Mac 48 项实际资格通过（含旧代码 red 与真实 rustfmt），最终 Ruff format/check 通过；按仓库要求未在 fix/fmt 后重复测试。此检查要求可信静止 checkout，不是敌对文件系统的事务保证。
2. 显式 `--predict-candidate` 严格绑定原 config/profile/ordered actions/parent/generation，使用真实 FrozenCellActionHead 数值接口。唯一新 CLI integration 1/1，通过六条历史合成向量的独立整数 oracle 与拒绝边界；新增 provider/fit/effect=0，authority=DENY_ALL，adopt=false。原 fix101 与 scope guard1 均在完整归档内；必要跨目标 reexport 的局部 lint 说明保留。
3. Provider 失败诊断先持久化实际 output，再判断 terminal 是否成功，之后才要求成功 capture。因此服务 quota/model 错误不再被“capture missing”遮盖。唯一新 integration 使用一次 mock insufficient_quota SSE，验证零 pair/fit、原输出持久化、再次同配置不重发。真实 provider=0。

共享文件 `operator_action_sample.rs` 在 predictor 和 diagnostic 的最终 blob 均为 d491972e852b0943eca1ab052c99f8d9db170375，显式去重，无覆盖新逻辑。Predictor 的旧 runtime 保持原字节；诊断只移动失败判断并带入已记录的等价格式变化。各新增源、fixture、原执行/后格式身份、输出和失败都由独立 manifests 与 archive 完整保留。

新增接口未改变默认运行时采用的权重。真实首次运行仍是 2 training/0 retention/0 fit；原 JSON 无法恢复 current source authority。Dense CellHead 的正式 Artifact publication、每次 CURRENT/source 复验、shadow consumer 和宿主参数切换仍按独立边界继续实现，详见 `CANDIDATE_RUNTIME_AUTHORITY_CHECKLIST.zh-CN.md`。

本组合没有新增依赖或修改 Cargo/Bazel manifests；现有 Bazel lock gate 仅对应 common780。不同原生测试各自的真实 binary/source 身份与格式后未重测限制保持不变，不能宣称本组合已跑完整 CI 或已部署。
