# 原显示 1059 的只读 WM getter

本目录保留完整源与纯 HOST 合同测试。它只读取原硬件、boot、三显示身份、框架常量及 IWindowManager.getRemoveContentMode(1059)，不设置 mode、不创建显示／Activity、不读取 retained nonce、不向其他进程发信号。

DisplayInfo.removeMode 与 WindowManager REMOVE_CONTENT_MODE 是不同枚举；源分别核对原 DisplayInfo=1、实际框架 DESTROY=2 / MOVE_TO_PRIMARY=1。前后显示身份一致且实际有效 WM mode=DESTROY 才产生正结果。结果只是一项新鲜观察，不是资源已释放的证明。

Java 合同实际本地运行：15 checks / 14 expected refusals。生产 serializer 原方法和 stat split 字面量的独立实际 Java 检查也通过。完整 Android 编译、DEX 与手机执行尚未确认；原 HOST 构建 job `1a2d49f97be-5600-4059` 为 UNKNOWN，不能重派。

[hepta-vd1059-getter-source-host-contracts-r1.tar.xz](https://chatgpt.com/library?file_id=libfile_fde3_f-48ca642482088191b820549467db2806_8da960a3c0b48191a74898256d846263&account_id=personal) 已保存：10936 B，SHA256 `b22bd09ab123bd87f44ce88084ca9675346843496464960ef2048d89f783e7df`，21 个成员。根执行者已完整审阅本目录四份源；完整本地结果在该归档。原 HOST job 状态读取仍报 direct SSH owner stopped; no automatic replacement。

手机暂存及调用仍由 root 在原任务锁和新鲜身份／资源检查下安排。本目录不提供绕过原管理流程的手机执行入口。
