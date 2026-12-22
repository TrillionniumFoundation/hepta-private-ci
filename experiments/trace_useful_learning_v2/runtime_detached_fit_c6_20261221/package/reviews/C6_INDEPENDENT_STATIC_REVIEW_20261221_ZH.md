# C6 detached readout fit 独立静态审阅

固定候选：whole tree 622b542cf8230b4812d8dba130c79a813b8336ed，codex 7a7115e0b5a8091a06ba1b16655cc0dd8af3a85d。候选 patch SHA 8a591032d68d995704a86515ca9d4ad25a2847a32c5c607e4c3c3f3b24f70943，manifest SHA 7f760be4b0cbc9d2995bd5672c72f556b558f5721d2d1c0f748972e644b9574e。

完整读取 detached、fit、registered_training、publication 四个生产模块与 17,689 B 的六测试模块，读回 SHA 与候选 manifest 一致。本审阅不编译、不运行门槛、不更改候选；实际测试资格由执行者的正常 gate 给出。静态范围内没有发现确定的阻断性缺陷。

## 逐项结论

1. **实际 owner 捕获。** prepare 先通过 require_training_g2 对真实注册 model/epoch/native scope/noPending 检查，再按注册 identity.namespace_digest 获取计算 permit；namespace 参数只由该真实 owner 内部提供。require_input 还检查同一 Memory Arc、实际 parent digest/head/source frontier、descendant target、g1 anchor、snapshot contract 和实际 snapshot binding。capture 保存原注册身份、注册版本、完整 slot binding、原历史 prefix、完整 prepared 输入与两代实际 manifest；没有把 caller manifest/布尔值变成采用权限。

2. **CPU permit 生命周期。** OwnedSemaphorePermit 持有真正 Arc，进程内 Weak 表即使经历同一文件 owner 的 reopen，也不会因 worker 仍在运行而制造第二 semaphore。compute 把 permit 随实际 numerical closure 移入 spawn_blocking。取消已启动 Future 会丢弃接收端，但 closure 继续持 permit 直至退出；panic/错误同样经所有权析构释放。同步 registered legacy fit 也取同一 permit。已完成、未 complete 的 opaque result 不再占 CPU-job permit，代码与注释明确此点；它不是整个 prepare→publish 生命周期互斥，也不提供进程间 CPU 配额或总 RSS 上限。

3. **普通推理不会饿死 completion。** completion 按当前真实 model/epoch 检查，并通过 require_publication_capture 在真实 receipts 中查原 sequence/checkpoint_digest/epoch。capture 可以是当前 journal 的历史 prefix；当前 anchor 又必须是实际最新 anchor。正常 inference tail 增长被允许，epoch 或 G3 采用变更则拒绝原拟合对象。代码没有仅为避开冲突而重签/重写 capture。

4. **当前来源与数值身份。** completion 在 parent.take 之后分别做前后两次真实双 scope revalidation，核 retained profile、g1/g2 manifest、prepared summary、deployed/anchor head digest、原数值 snapshot digest 与 bytes、lambda，然后末次 native scope 和历史 prefix 检查。它只产生 fitted candidate；C4 publication 和 C5 AdoptG3 的独立约束继续存在。

5. **取消与错误。** prepare/complete 在 parent.take 后的 await 发生取消或错误时，实际消费者保持 closed；成功才归还 parent。早期 Busy、stale CAS、已退休 G2 或 deadline 不凭空写入历史。compute 取消不是停止 CPU 工作的证明，也不铸造 candidate。所审新代码未加入 re-fit、re-sign 或 artifact publish 的恢复捷径。

6. **计时与 NoActionChange。** private Instant 在 prepare 的 owner 检查前产生，跨 caller 持有、queue、真实数值与 complete 保留；caller now 不重置 elapsed。deadline 是前后拒绝机制，不是 CPU 抢占。原 fitted.prepared 仍完整保留，NoParameterChange 路径返回原对象，into_fixed_anchor_state 按值回收原成员和 moments。

## 六个测试的真实静态范围

测试源包含：真实 entered worker 时 execute 后 publish/adopt；已启动 compute Future 取消后 detached/legacy 均 Busy，worker 退出后恢复且 NoChange 保留 snapshot；旧/新源撤回、epoch、同文件 reopen、foreign owner/slot 的 completion 拒绝；worker 挂起时真实 G3 采用使旧 completion 拒绝；prepare/complete 在真实来源阶段取消后关闭且不写新 history；holding/worker/completion 期间原 elapsed budget 不重置。

ComputeObserver 在真正 closure 的 tracing 阶段暂停，故它证明 work 已进入真实 worker，而不仅是排队；这是生命周期与 owner 借用释放的资格场景，不是同步算术吞吐测量。on_exit 位于 permit 已释放之后，避免将尚持 permit 的阶段错当可接新 CPU job。

没有把以下场景说成已有实测：强制杀进程/掉电；进程间数值 job 配额；同时多个完成结果的全局内存上限；worker 正在做算术时的性能吞吐；G4 训练。

## 非阻断的后续覆盖建议

现有 stale-reopen 场景确实检查旧完成对象因 epoch 变化被拒绝；代码静态还保证仍在运行的旧 worker 在同一 namespace reopen 后占据 quota。目前未单独见“reopen 后再次 prepare 得 Busy”的实际断言。若未来修改 namespace 或 Weak 表实现，这是值得加的专门回归点；它不是本次确定生产缺陷，也不应在本轮未执行时写为 PASS。

当前门槛仍须由实际 normal just test/必要 scoped fix 和最终冻结源来完成。本报告不能替代运行资格，亦未改变候选源码。
