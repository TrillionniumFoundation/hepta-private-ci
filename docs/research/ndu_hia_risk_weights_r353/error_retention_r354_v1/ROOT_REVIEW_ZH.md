# R354 HIA 异常保留修复：Root 源码准入

Root 已读完整修补、23 项菜单/测试、两个候选的修改函数及父调用者接合，核对交付 30 项字节身份。父实际两个 before 文件保留原字；候选改动限于错误消息处理、首异常对象/traceback 保存及次错顺序，不改变数值 try-body、核 ABI 或浮点算法。

固定覆盖：3 helper、4 capture、3 reference context、4 fake call、7 stage、2 旧缺陷预期重现。所有数值入口及真实 CDLL/mmap/MXCSR 均替换为拒绝 stub 或 Python fake；测试不调用 NodeOwner.forward/backward，也不构造真实 NativeLeaves。原 u64 返回字先于后续失败记录、双 close 均尝试、错误 poison 禁止重入是本轮关键行为。

Root 选择 ROG 上已查实 /usr/bin/python3.14（7,477,160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41）执行有限异常工程测试；此任务不产生模型/数值科学工作，不占用未知的 Colab 科学任务。两个请求均从进程启动使用 -I -S -B。阶段一只在专属新目录创建六件文件并逐件回读，科学入口零；阶段二按原固定 23 项菜单单次执行，30 秒外层期限、100% CPU、256 MiB H MemoryMax 请求，菜单自身 15 秒合作期限。H 实际资源配置须从返回核对，不能把请求值直接当作生效。

前后两份 native.py 和 node.py、测试及 freeze 必须保持完整字节与九项 metadata；RESULT 写入、fsync、close 及外层退出/双流全部接合后才接受。失败按原例保留，不改变预期、不补跑原 65 native 菜单。不把这一异常资格称为新科学全域证明或生产采用；未来 registry 必须引用新的源身份。

本提交仅为 SOURCE_ONLY 准入，stage 和 run 尚未派发。
