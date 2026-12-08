# 真实 live entry → 完整固定请求：PRETEST

PolicyToolStateIdentityV1::from_process(config, value) 将完整十文件身份绑定原进程 source/runtime/Python 三项 pins；value()/parameter_scope() 只读，scope 在唯一实现中计算。身份不是权限、Dataset 或可执行模块选择。

PolicyToolStateDatasetEntryV1::request 只从该真实 entry 的当前 Artifact payload 与完整 public_inputs 构造八字段 canonical 请求。前后均核 current，Replay 参数必须精确匹配身份；caller 不提供替代 prior。旧 prior 所有来源和窗口必须仍在当前许可集合中，restore 必须保留完整原集合；同 source ID 不同字节完整保留供原 child 隔离。

请求只保存 unsigned proposal digest，不把它重命名为已冻结 Dataset。Observer/Evaluator 的正常窄 adapter 由根线程并行接入；ModelUpdate/Artifact 权限仍需真实原生 owner。

四项 Rust 测试是三份已完成冷进程请求原字节的静态复核和显式 authored 边界变体，无新 child/tool/科学样本。测试尚待根端 just test 与其后 just fmt，当前 PRETEST。旧三次执行原件来自已封存 archive d589c50c5f464fb38701d6262c4f10f95af72db466dc29c55c0666c953dcbb03；没有复跑。
