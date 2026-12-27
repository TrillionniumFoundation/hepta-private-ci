# Laya 历史离线激活捕获 v2

本目录是经 root 独立源码审查的实际可执行版本的公共投影。完整 request 及机器路径保留在私有包；REQUEST_SUMMARY 绑定其准确字节身份。原 legacy v1 和 offline v1 均保留，未覆盖。

此快照尚未开始 GPU。最新真实 CPU 预检因 MemAvailable=7,479,713,792B 小于 8GiB，且 full PSI avg60=0.48 大于 0.1，拒绝执行。其余前两次拒绝也原样保留，不将旧资源状态视为当前准入。

原 calendar 约束新 candidate 到未来注册的调度；独立 OFFLINE_HISTORICAL_REPLAY 不申请这类事务。范围修正不修改任何原服务、配置、门槛或既有证据。资源、manual hold、Value priority、共享 lease、sandbox/cgroup 仍全部保留。

v2 关闭两项执行前边界：直接从已哈希的小 safetensors bytes 反序列化，避免重新开路径的 ABA；内部 worker 自己重新检查当前政策和 cgroup，不能只信 controller 的旧 receipt。manifest adapter SHA 与 requested candidate ID 也显式绑定。ROOT_SOURCE_REVIEW 是源码审查记录，不是 GPU 执行证明或部署许可。

固定捕获为父/子各32 PRICE单行和20 ACT原配对，共104完整前向、312实际层输入hook。PRICE共64向量的448个数值词必须逐词相同；差异或失败保留，无隐式重试、容差修改或隐藏输入伪造。ACT为原配对 frozen no_grad，不声称历史梯度模式 dispatch 逐字再现。后续实际捕获若发生，将作为独立新批证据，不回写此准备快照。
