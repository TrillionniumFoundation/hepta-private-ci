# Prompt clear_turn 正常生命周期拒绝分类修复（未执行候选）

固定审计 main：`430f7da79585611adc14e192c1c349aa822f37ee`。
本次又从已发布研究 source `aeea160d0d9070dc733fea2496d15cb8d928bbb7` 读取两前像，均与 main 原字相同。
原 runtime `c94b0503ffe74b12c832d635214bc3cc7cf88bb8`；原 tests `e47c02a692de23d56e4c60cf44190dc1d71a53d3`。

## 实际问题与限定

正常 NotDispatched 或 Delivered/end_turn=false 会保留 stage 以供重试；原 has_unresolved_dispatch 对这两类返回 false。
原 clear_turn 因而尝试删除 stage，随后 validate_state 的 stage_required 拒绝，返回 CorruptState。
commit_state 在克隆上验证后才持久化/替换，因此原行为没有将坏状态写入磁盘，也没有丢失原 stage；本修复针对正常拒绝被误分类为状态损坏。
原附加的 clear_turn 注释不足以解释这一保留条件；不是漏洞利用、权限绕过或模型执行问题。
源码正文、现有814行测试和真实 terminal 验证器相应范围均已静读；本轮没有运行此路径。

## 最小改动

clear_turn 保留先处理 unresolved 的 IndeterminatePending。
已有 dispatch、尚无同 turn 的 terminal_clears_stage 终态时，提前返回现有 StageConflict，不删除记录。
未发出 dispatch 的 stage 仍可清除；已 final 的 stage 已由原 record 路径清除，clear 返回 false。
不改 terminal_clears_stage、状态验证、状态序列化、故障注入、权限、容量、恢复或 provider 回调。
没有新增 public enum/字段/方法或依赖；两个原文件合计 +94/−2。
runtime 已超过800行；这里只在原 clear_turn 内补10行同一已有不变量拒绝，抽取新通用模块会扩大无关接口，故保留局部修复。

## 必要验证候选

新一条测试使用既有 private owner 持久化与 attachment/dispatch/terminal fixture，分别覆盖 NotDispatched 和 Delivered/end_turn=false。
同一用例检查未dispatch可清、unknown不清、non-final返回StageConflict且完整state相等、drop/reopen完整state相等、正常retry仍可prepare、后续真实final释放stage。
旧814行测试逐字保留；fixture不是新的真实provider调用，不能据此称外部provider已测试。
Agentd既有Cargo没有pretty_assertions依赖；本候选沿该测试文件现有assert_eq，不为此新增依赖或改锁文件。
实际 just test -p codex-hepta-agentd、required just fix、just fmt 均待ROOT固定新source后决定；未执行AST、编译、测试或formatter。
已提交的 aeea 工程候选不包含本修复，不能引用其未来结果作为本候选覆盖。

## 后续范围

这是可独立评审的 API 正常拒绝分类修复，不关闭 raw media→encoder→Neuron 特征桥、多模态 decoder 或全局NDU最优性。
若未来要在 non-final 后真正“中止并清理”，必须另设计保留 dispatch/terminal 证据的显式终态；本候选不伪造 Rejected 或删除历史。
