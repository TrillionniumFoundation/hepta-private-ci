# 联合策略包 v1：冻结后执行前复核

日期：2026-12-25。本记录不包含新的原生执行结果。

复核对象：PROTOCOL.json 56,099 字节、SHA256 `345284cb4c662d735cd5618fea6ffd31975e77f4ea928db0b47b622da31b2fa2`；joint_bundle.py 58,832 字节、SHA256 `6ab9cd58320d0a581aaaf0fdf135c8d49ec09e91d3a328f883f0c064685e9296`；qualify.py 41,944 字节、SHA256 `f7d81a065347aefcdfb78e88371715bcd67e546772bdd41ffae4a2339ab6cfe4`。已逐字阅读完整 core、完整 qualifier、README 和协议，重新核对十二个本地文件 pin，并以 AST 核对七个公开 mutator 的装饰器。

## 本轮已解决的静态问题

此前版本只有进程内 RLock，不能阻止两个进程同时通过 admission；unstarted abort 末尾还复用了早期的 draw 表存在判断。当前七个公开 mutator 在任何 SQL 写入、owner 创建、抽样或 native 前取得同一 physical journal 的非阻塞 flock，直到整个操作返回或抛错才释放。新 lock 文件绑定权限、uid、单链接、零长度、descriptor/path 的 device 与 inode；只读恢复不创建丢失的锁。abort 末尾重新查询 draw 表，并复核零 owned 历史和同一 episode。当前源解决了所指出的合作式控制器竞争窗口。

该锁不等于管理员鉴权，也不覆盖绕过本组件直接调用底层服务。资格仅通过独立 exec 的父/子控制器验证争用，没有声明任意 fork 后复用同一继承对象或底层调用都是安全的。并发 BUSY 检查安排在既有真实 before_draw_commit 暂停点，不额外增加 native 科学调用。

## 身份和恢复

完整 body、质量记录、根 manifest 和 bundle 构成无循环的内容绑定。质量记录再次核对实际 owned journal 中八个 complete 返回及关闭 owner，而不是只接受自报的 checks 字段。head CAS 选择整个对象；episode 保留原 head，terminal receipt 尚未确认或 UNKNOWN 时不得发布新版本。rollback 先持久化 fence，再以新单调 generation 选择完整祖先；无法验证祖先时不解除 fence。

故意丢失 owned terminal 的资格将保留 pending root 和一个 lease。原 key 观察、拒绝重抽/重执行和仅关闭安全 affine 是预期行为；子进程外围日志观察到返回不能替代 owned terminal。此项不是“零遗留资源”通过，也不是外部动作恰好消费一次的证明。

## 科学范围

K0 明确选择 SUBMIT_0=4；STOP=0 属于另一动作。只核两个既有对象、八个已曝光状态的六路 Q192 分数及三条来源路径。实际完整 encoder、环境分支概率、LP/DP、模型 backward 均不调用。K32 在 secondary 上低于 K0 的结果保留，质量记录没有升级为两 law 非退化或生产授权。物理执行费用未加入旧 NDU。

## 执行决定

同意按当前冻结协议执行一次隔离资格：主 journal 预计 44 个 complete owned 调用、0 active lease；独立 UNKNOWN journal 预计 8 complete 加 1 pending，实际共 9 次用户内核调用并保留一个 root lease。编译/编码/evaluation 的 admission workload 另计。失败时保留源码、日志、SQLite 和终态，不改变断言自动重跑。实际计数、退出、时长和结果必须以后续执行回执为准。
