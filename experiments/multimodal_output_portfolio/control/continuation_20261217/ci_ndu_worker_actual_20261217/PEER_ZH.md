# 实际 CI 后处理四文件独立窄审
结论：在下列实际差分及受影响代码范围内，未发现阻止应用的静态行为问题。后像尚未由本审阅编译或执行；本结论不把后处理前测试改写为后处理后已测。
## 固定原件与范围
- NDU run 50494218687：读取本地已接收 gate/stages/final/source.patch 全 5,483 B、两文件前后像全字；完整语义复读两个后像 235/243 行。
- Worker postprocess run 50491930517：读取同目录布局的完整 patch 13,769 B、两文件前后像全字；完整语义复读 observation 后像 93 行及 tests 后像 703–1054 行的 fixture、backend 和三条受影响测试。旧 tests 未改前段仅作完整原字/差分核，不冒称本轮再次语义全文审阅。
- 两个 patch 合计 4 文件、16 hunks；每块上下文/行数、四文件正向和反向原字重建、diff index 的八个 Git blob 身份全部相同。
- 本地根分别为 /tmp/hepta_ndu_20261217/ndu_conditional_graph_50494218687_originals/gate 与 /tmp/hepta_ndu_20261217/ndu_worker_postprocess_50491930517_originals/gate。沿用 ROOT 已完成的 ZIP/CRC/manifest 接收；本次未重下载或重做 ZIP 验收。
## 后像身份
| 文件 | 前像 Git | 后像 Git |
| --- | --- | --- |
| hepta-ndu/src/conditional_operator_shadow.rs | aeb063abbdab7e4bfeb51215eed30a59a0cf9ccd | e9d12973adcf901dbaec3a80eff5af63f1da6368 |
| hepta-ndu/src/conditional_operator_shadow_tests.rs | 56f25f3df67743b0baa1d5d2a7509da335a226d6 | ada573094b2977fd7fb220607b83b5b4ba7ff68a |
| hepta-infer-worker-host/src/neuron_microbatch_observation.rs | a029928cc1c50f86adbce6c5928bb2c0364a670b | 8da848d6cf583f26fca65f96924d1214b2b187be |
| hepta-infer-worker-host/src/neuron_microbatch_tests.rs | 11244345f3b9ecab592ec14d3283c3080a945e49 | cca1ead63a962c24725a0e63aca6f8e6f160767c |
路径均以 codex-rs/ 为前缀；身份来自完整实际文件字节计算，不把本轮未做的当前 ref 复取写作已完成。
## 唯一非排版变化
request_bytes_and_profile_are_bound_without_promoting_authority 中 let mut changed = input.clone() 改为 move input。
1. move 前两次求值只借用 input，函数返回的是自有 f64/Digest32/Option/authority receipt，不持有 input 引用。
2. move 后原标识 input 不再使用；后续都只改 changed 的 history/context/profile/fee digest 并比较原自有 receipt。
3. request/atom 使用派生 Clone，字段是普通数值、摘要及 Vec；另复读既有 information_action.rs 的 InformationContextV1 七个 Digest32 与派生 Clone。移除这一无后续用途的深复制不改变测试的初始字段、错误路径、数值断言或身份断言。
## 排版与行为边界
其余仅换行/缩进/空行及合法尾逗号。conditional 三 profile、费用右端结算、Unknown/Pending（含零概率）拒绝、数值域和 DENY_ALL 均不变。
Worker Arc::new 的尾逗号和布局调整仍把原 returned Vec/Err 移入同一观察对象，保留 exact-plan 查询、Option 缺测、未确认 metric 与原错误；没有新增后端调用、复制成功 Vec、恢复授权或持久写。
三条真实 signed/WAL/reopen 测试的调用次序、故障注入、计数、Arc 共享、原错误与拒绝重派断言逐字等价；cfg(unix) 条件也未改变。
## 证据口径
ROOT 已报告本次 NDU 后处理前 165 测试通过；worker 这一 run 只有 lint/fmt。两份 postprocessed_content_tested 仍为 false；本窄审未另读取完整 JUnit 或把旧 worker 150 叶复用为新执行。
ROOT 提供的当前 Git 前像相同属于其 fresh 核验；应用时仍须按表中前像绑定。无 H、Rust/AST、候选执行、编译、测试或 ref 写入。
