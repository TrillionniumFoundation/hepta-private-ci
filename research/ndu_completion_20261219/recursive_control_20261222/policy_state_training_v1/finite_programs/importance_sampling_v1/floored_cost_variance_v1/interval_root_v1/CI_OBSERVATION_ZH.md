# 两个原 PR 的限定 CI 观察

本轮只读观察对象为 C1 #8821 的 head 9080a4b31ec3562b7a9815f6cd9701e42b4cb178，以及 bridge #8822 当时的 head 5b454df88fe96c1f7d47d3f05983ee71260512dc。

C1 的原 run 52144489723 为 queued，52144489557 和 52144489563 为 pending，均没有 conclusion。

bridge 当时原 run 52144523656、52144523676、52144523607 均返回 completed/cancelled。architecture 的 jobs=[]；blocking 列出的 scope/native 等 job 为 cancelled，若干下游为 skipped；v8 的三个 job 为 cancelled。进一步只读取 blocking scope job 161240908285 与 native shard job 161264644545，steps 均为空。工具未返回这些 job 的运行日志；不由这些字段推断具体取消原因。

我没有触发 workflow、rerun、取消或 merge。Root 后续明确 bridge 已正常增加经过332/332测试的F32源码，当前 head 为4521eb5a534b5b944390c6f3637d484d5866d57e。该新head的正常CI需要按其真实新run继续低频观察；此处不把旧head的cancelled当新head失败，也不猜因果。

既有桌面 C1 13/13、bridge 326/326、随后fix→fmt六次H0与格式差分是另一个已完整保存的实际验收包，不把其冒作GitHub CI结果。当前区间求根器源码准备与这些CI身份相互独立。
