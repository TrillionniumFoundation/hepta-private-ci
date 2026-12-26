# ae3eabde：八项新 Linux V8 CI 失败原件

本次只读收集 run 51470288196 的八份完整解码 UTF-8 job 日志，全部来自本次 job API，没有用 d4 日志代替。8/8 的实际失败均在 Build Bazel V8 release pair：fetch v8+ / main repository mapping 请求远程能力时出现 RemoteExecutionCapabilitiesException、gRPC UNAVAILABLE，原退出码均为37。各条完整原错误、Invocation ID 与独立文件SHA在 SIGNATURE_COMPARISON_V1.json。

## 精确身份

事件head：ae3eabdeea4cd5cb2df8d5667d0cbff3ff7c4862。
各job实际checkout：2c859b801c7dd70e68b675c2a9ed811db267c2bd。
merge父：8ff72549f6972c29fa4466e1b77be918ad353b83、ae3eabdeea4cd5cb2df8d5667d0cbff3ff7c4862。
head与merge tree均为14e6cd2552920118cd1033df291c09dcd2c53cf9。
上述由当前8个完整log的checkout行与GitHub精确git/commits对象共同绑定，未采用漂移PR ref。

| Job | 原任务 | 失败阶段 | Cargo smoke |
|---:|---|---|---|
| 159061315552 | Build ptrcomp-sandbox aarch64-unknown-linux-gnu | repo mapping / exit37 | skipped |
| 159061315614 | Build release x86_64-unknown-linux-musl | repo mapping / exit37 | skipped |
| 159061315627 | Build ptrcomp-sandbox x86_64-unknown-linux-gnu | repo mapping / exit37 | skipped |
| 159061315646 | Build release aarch64-unknown-linux-gnu | repo mapping / exit37 | skipped |
| 159061315647 | Build release aarch64-unknown-linux-musl | repo mapping / exit37 | skipped |
| 159061315704 | Build release x86_64-unknown-linux-gnu | repo mapping / exit37 | skipped |
| 159061315731 | Build ptrcomp-sandbox aarch64-unknown-linux-musl | repo mapping / exit37 | skipped |
| 159061315758 | Build ptrcomp-sandbox x86_64-unknown-linux-musl | repo mapping / exit37 | skipped |

原日志长度以 bytes计量；GitHub返回的JS字符数另列，不把103910字符当成103910字节（该log实际103912 UTF-8字节）。

## 本次结论边界

当前实际源码 .github/workflows/v8-canary.yml 的Git blob为6c260df159fb11a077bb4e8f7b6f7d24d03e4624，head/merge字节相同，确实包含 cargo_args=(test -p codex-v8-poc --no-default-features)。可是本次八个job的Stage release pair、Smoke test staged artifact with Cargo、Upload staged artifacts都由实际API记录为skipped；不能称新smoke已在这些CI job通过。root先前独立本地两variant的6/6记录是另一个执行来源。

当前精确ref的BuildBuddy helper、.bazelrc和Cargo.toml也完整保留。helper选择generic RBE，配置明确指向remote.buildbuddy.io；本次在能力握手/依赖取回即失败，尚未进入V8源编译或Cargo smoke。现有日志不能区分服务状态、endpoint能力、凭据/租户等具体原因，也没有支持一个确定仓内配置错误的原证据。不能仅凭UNAVAILABLE就换凭据、启用绕过远程策略的fallback或削弱检查。本轮未做这些动作，也未rerun。

这是八项Linux失败的观测快照，不给同run的Windows/Mac未完成任务补结论。工作流整体状态与job列表是两个独立API读，不声称原子快照。

## 交付

本目录与d4的hepta-cell-fcf2-v8-ci-d4-review-20261223-v1完全分开。八个JOB_*.FULL.log、OBSERVATION_V1.json、SOURCE_IDENTITY_V1.json、SIGNATURE_COMPARISON_V1.json、本文及打包源码一并保留。后续归档仅标准库逐字节读写核对；0新Cargo/V8/native/CI执行。
