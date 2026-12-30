# 阶段 B 执行前根审与唯一执行范围

已完整阅读六个数学模块、完整 ODE/量化/导数误差推导、两份数学独审，以及新增 I/O、阶段 A 接线和主执行器；已读独立 runner 审查 f0ae1dde6029ec76531bceaa21c2af0fa4d378d5c78da89df31fb13efd0d873a。原阶段 A 结果 a495b127486447294b396d9652980a505ec16accf114ad92c727a58a9cd69eeb 和实际结果独审支持四臂输入资格。

批准按协议 fd61d6ed9462fde3ee845d58055e0d7bddb272dfcb8bd7a3d4846b3239343a16、请求 e9af6538af54e0c84a331ad407d338ab69c6a248fba9ec16496d826b827f3460 执行唯一 Stage B。请求中的 12 件源码/声明仅 create-only 暂存到指定新目录，原 66 个输入仍位于原 ROG 路径；完整 78 项前后绑定。configured host、idempotency key、argv、1 GiB、单 CPU、nice15、300/360 秒均保持声明。

公开控制通过后才解析实际捕获并计算整数矩；此前 inventory 会为字节身份读取缓存和原权重文件，不把它描述成从未读入数据。四个独立的一维捕获值实函数最多各 50 点，固定 degree25/Q48/Q128/48 次二分和 1e-12 差距门；没有神经网络反向传播、隐式根调用、真实参数编辑或 VAL/TEST 选择。

结果消费者必须同时核真实终态 exit0、最终 status、all_four_resolved 和全部后置身份，不能只用 execution_completed。全局最优差距与相对原始点的不退化下界分开报告。实际 round(kW)、round(kb) 的网络前向及恢复由后续阶段单独执行。

此次批准基于用户已授权的真实检查点研究和实验，不请求额外用户确认。任何失败或不确定均保留原件，不更改精度、阈值、参数族、资源或另发科学请求；只有相同键的传输对账允许恢复原 job 观察。当前根审文档本身未执行 controls 或 TRAIN 求解。
