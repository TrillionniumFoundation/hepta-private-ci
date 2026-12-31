# v1.1 源码继任：真实尝试后工作量未知标记

旧 v1 完整冻结保持不动，Git 8a59bed80a0c4ec432aa9dd21c1abb0ae91bbed9，114379 B / 9d6674bd78a4171b9c9813d95d18f31fa477cd83dfe5daa7eb49adea7a952270。旧源没有执行。

唯一生产差异是 body_run.run 的 capture_native 调用外包一个 catch/re-raise：如果原构造尝试计数已增长而上行异常，显式把 failed_partial_native_work_unknown 设为 true。已返回 child 的 timeout、receipt/readback/cleanup 异常和 constructor 未返回 handle 均不得报告已知零 forward。尚未尝试 Popen 的流打开错误不因此伪造 native 工作。保留原异常对象/traceback、所有计数与原文件，没有新增 retry、native、NDU、候选或参数。

数学、八候选菜单、54 forward/3168 ticks 上界、输入与两复用 kernel 原字不变。源码阶段只 AST 和身份校核，全部科学仍 UNRUN。后续正常 owner 应绑定本 v1.1 SOURCE_FREEZE，不绑定旧 v1。实际故障注入和正常 provider 资格仍需 Root 决定；本修正没有预跑。
