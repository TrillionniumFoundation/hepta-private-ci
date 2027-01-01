# 原 Colab runtime 观察与历史结果保全

正常入口对原账号 qiqian、原 key 和 provider job 执行了一次 stage-inspect。
原 job 为 5028c63b-60b4-4906-9abf-728055da6c4a，原研究 request 为 ndu-owned-generation8-282018-colab-qiqian-v1。

新 H 作业 1a2d181d2f0-5600-dd4 已 exit0，stdout2177字节、stderr0字节，完整且持久化，双流 EOF 独立核对。
正常 provider 身份检查明确返回 fixed_cloud_runtime_no_longer_exists。
这说明原绑定 runtime 在本次检查时已不存在；原科学历史结果仍 UNKNOWN。
本次没有远端对象读、没有新科学派发、没有修改原作业终态或释放资源。

新观察与先前正式 stage-inspect 的完整 JSON 仅多出这一受限错误代码。
原 profile、runner、CPU600 协议、registry 和正常控制 closure 身份全部相同。
没有用缺失阶段日志推断历史从未执行，没有重放旧 execute，没有更换科学 request/key。
正常入口可能刷新认证缓存；不把整个进程称为零写。

完整归档包含45成员原恢复包、此次正常请求/派发/status/read、解码后的完整原双流、独立根核对及其源码。
原恢复包中的 inventory 超时、inspect status SSH255、首次封包 size 键错误均保持原样。
根核对脚本只核已保存字节、完整身份和差分；0模型、0H逆、0科学重跑。
后续需检查正常管理入口怎样保全历史 UNKNOWN 并处理已消失的绑定 runtime。
不能直接改 ledger、reservation 或 cache，也不能将此次观察改写为已恢复科学输出。
