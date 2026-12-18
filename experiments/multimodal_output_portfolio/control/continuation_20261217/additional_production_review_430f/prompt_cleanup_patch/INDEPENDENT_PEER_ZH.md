# Prompt clear_turn 生命周期拒绝分类：独立静态审阅

结论：PASS_STATIC_WITH_EXECUTION_PENDING。下列范围未发现阻断；没有编译或执行测试。

## 身份与阅读范围

研究基线 aeea160d0d9070dc733fea2496d15cb8d928bbb7；两个前像由该 ref 实取，分别逐字等于 c94b0503ffe74b12c832d635214bc3cc7cf88bb8、e47c02a692de23d56e4c60cf44190dc1d71a53d3。
最终 runtime 369042468d8c3dfb96b74e8376504775a7dd2f47，49,555 B，SHA256 fe469f7ed7903f80f3ac48911d187cc75b6b5c451ec3c1e97d7008a9b88f0c9d。
最终 tests 82611aacf804db6a82cb8cf215550054a75f689f，34,974 B，SHA256 fc8fc88da3a429d77d316e30269db74591803411d460a9ceb1160196d94341a0。
完整 patch c0ff2c708e79820bd0617b4e1fda0fefcdcac2a6、合同 97b36c13f20ecceb95ac152cddce647cebe87469 已全文读取。
本地四份源的标准 Git blob/SHA256/字节数独立重算相符，difflib 重建完整 patch 与原件逐字相同；+94/−2。此 reader 只读、散列和比较文本。

实际读 runtime 的 owner/open、stage、clear_turn、commit_state、prepare、record_dispatch、record、terminal_clears_stage、key/binding 与 validate_state 对应正文。
测试读既有 attachment/stage_raw/dispatch/delivered_terminal、NotDispatched/retry/final/reopen 对应案例与新增完整 80 行；不冒称本次全文重审旧 814 行测试。
相关 Cargo/re-export 链的实际针为 adapter lib 30c74cd64174248c651d6497126c5354bcfac201、adapter Cargo 94cf142d68e68e6535b4605421926ba41e12484b、workspace Cargo 7dce4790c11fdbfdf8ab858e47c93ab71f06c9f8。
由此定位并实读 ext/hepta-prompt 原 798fb1c705e20545b35e0276839483da2f857c05 的 Outcome/record/validate/observation binding。Outcome 是 Copy；两种新增 fixture 满足原字段合同。

## 原因与修复

原 validate_state 要求：同 turn 存在 dispatch 且无可清除 stage 的终态时，staged attachment 必须存在并与 dispatch 对应。
NotDispatched、Delivered/end_turn=false 均已解决但非最终；has_unresolved_dispatch=false，stage 不变量仍成立。
旧 clear_turn 在克隆 next 上移除 stage，随后 validate_state 返回 CorruptState；persist/current 替换均未发生。
因此原问题是正常拒绝被误分类为状态损坏，不是已落盘坏状态或历史丢失。

新 guard 正好检查上述同 turn 不变量并提前返回既有 StageConflict。
IndeterminatePending 优先级保留；无 dispatch 的 stage 仍可清理；Rejected 或 Delivered/end_turn=true 仍由原 record 释放 stage。
后续真实 final 存在时，旧非最终历史不阻止 clear 返回 false。
其他来源的真实 CorruptState 仍由原验证器处理；本修改不构成通用状态修复。
未改历史记录、权限、容量、序列化、provider 发送或自动重试，也未新增 public 类型或依赖。

## 回归范围

新增一条测试分别构造两种非最终 outcome，检查未 dispatch 可清、未解决拒绝、非最终拒绝及完整内存 state 不变。
随后 drop 实际私有 durable owner，open 同目录比较完整 state；prepare 仍得原 attachment，新的独立 attempt 最终 Delivered 后 clear=false。
这是原 owner 持久化与 terminal 验证的真实 fixture，不是外部 provider 实际发送。
旧测试正文逐字保留；新增测试仍须 ROOT 固定 source 后正常工程门。
0 AST/import/编译/formatter/测试/模型/H/ref；没有修改作者候选。aeea 工程门不包含此补丁，不能代作实际通过证据。
