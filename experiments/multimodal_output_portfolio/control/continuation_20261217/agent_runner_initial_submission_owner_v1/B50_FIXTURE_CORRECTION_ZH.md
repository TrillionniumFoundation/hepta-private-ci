# B50 F49 fixture 窄勘误

原文 Git27414e4ff717b66f9c6f2469a0cf5eb8f76a0951，4774B，SHA256 fff9644c41d9574e1a363aa26023c146a480b58f3e1105cbfed1fa253cde8ed6；B50 DELIVERY2a9669e40cb3eb26e146542ce903f3ef81b180d8 均不改。

原建议用 list_agent_subtree_thread_ids 查 child，不能作为当前 AgentRunner 路线已证前提。ThreadManager（4991575aa14fce78eebb5eb5623e555ceac994da）1228–1260 的 spawn_subagent 是历史 fork；1203–1223 继承 manager session source、设置 forked_from_thread_id，并不因此建立 agent-subtree 图边。TestCodexBuilder（3b5bc28daafb58cfd3dbc16953babecec01d97c7）733–748 的 manager source 为 Exec。

新测试使用原 public list_thread_ids/get_thread（ThreadManager1041–1051）：隔离 fixture 先核只有 parent，on_turn_start 进入后取 parent 差集必须恰一项，随后 get_thread 并核 forked_from_thread_id 和精确 Arc。此定位依赖受控隔离 fixture，不能泛化到产品任意并发状态。

交付后窗口仍成立：ThreadManager2385–2428 先做 receiver acknowledgement，AgentRunner 才提交首轮；turn_input.rs（215af4dd2a36cf07915e2451040c19527bac3c9a）702–732 等待 start_task，tasks/lifecycle.rs（a98b89b7e2160a3c8d12447f8372b91e143219db）11–30 await on_turn_start。暂停该 callback 是 NewThread 交付后的明确等待，不是 fork 前取消。

on_turn_start 返回 ()，不能用阻止模型运行的后置 gate 假称 public start 初次提交 Err。新 Err 用例正常关闭真实 child 后调用同一私有生产阶段；public 取消/成功由另两集成覆盖。有限窗口不扩成所有生命周期退出的证明。
