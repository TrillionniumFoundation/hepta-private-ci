# B55：MEM1 普通资源归属修复方向

固定原件为 `9b849ab60cb26677831b3fcac409317093e9585e`。以下是完整静态源码结论，没有运行模型、worker、fixture 或项目测试，没有构造攻击流程。两项位于研究脚本，不声称已有正在运行的孤儿进程，也不外推到云生产服务。

## F55-01：未交付新 worker 的 cleanup owner

`scripts/memory_cell_mem1/native.py` Git `fe58e9d8ffb27ead999e2555ed2e684ef19acf27` 的96–102行，clone 构造新 NativeMemory 后调用 restore，最后才 return；restore 异常时，没有局部 finally 负责新对象。104–126行 restart 先写原 checkpoint、关闭原 worker，再创建 restored；读取持久字节、restore 或原 PID/digest 校验失败，都可能在新对象返回前离开。

真实调用方 `scripts/memory_cell_mem1/run.py` Git `5496ac8c66cf75673417e0c32d4db1e60262856a` 的300/354行 anchor 赋值、322行 memory 赋值都只在成功返回时发生。457–461行最终清理只看已公布字段，无法补上未返回新对象的责任。原 worker 已关闭不代表新 worker 已关闭。

最小方向：新对象构造成功后即由局部 cleanup owner 持有，restore 与原校验全部完成才转移给调用方；异常路径只清理本地创建对象，保留原失败和清理失败的可观察信息。不得放宽 checkpoint、generation/scope、命令10秒或原 close 的 quit/wait2→terminate/wait2→kill/wait2、reader join1步骤。有限清理请求不等于已观察终态。

候选实现还须检查 NativeMemory17–28行的 partial initialization：TemporaryFile、Popen、reader.start 位于30行命令try之前。应只清理实际已取得资源，不能调用要求全部字段已存在的 close。这是候选实现范围，未计额外运行。

## F55-02：Trial 构造与独立资源清理

run.py67–96行先在72行打开events.jsonl，再于75行构造NativeMemory；构造异常发生在run的try/finally之外。545–560行外层写failure.json，没有拿到失败构造对象的资源句柄。457–461行按memory、anchor、raw顺序close，前项抛错使后项不被尝试，且可能掩盖原正文失败。

最小方向：构造向调用方公布对象前分阶段持有资源，初始化失败释放已取得项；最终清理独立尝试全部已拥有项，保留正文失败与每项清理观察。只能有一个最终owner，避免局部和Trial重复接管同一新worker。保持七臂、种子、restore次数、支持域、Replay资格、HOLD/NoUpdate、科学与资源上限全部不变。

## 正常回归设计，未实现或执行

使用受控局部client替身和临时目录，验证普通生命周期：

1. clone成功只交付一次，局部不提前close；调用方正常关闭一次。
2. clone.restore返回普通异常，新对象清理，原对象保留，主因不丢。
3. restart成功保留原checkpoint/PID/digest判据及所有权转移；真实二进制恢复另走原门。
4. restart的读取/原校验正常报错时处理新对象，不能把旧对象终态当其证据。
5. Trial初始化普通失败时关闭已打开raw；未取得native不能伪造终态。
6. memory.close报错时anchor/raw仍被尝试；正文原错误、cleanup错误均可观察。
7. 成功交付与重复清理的边界有显式owner状态，不通过吞掉所有错误“通过”。
8. partial initialization只释放已取得句柄，未创建reader/process时不访问不存在的字段。

本批没有postimage或测试通过结论；ROOT审定实际候选、适用AGENTS及原正常入口后统一运行。与F54研究driver、F44/F46/F49产品线程的责任原则类似，但目标路径和对象不同，旧修复不能自动覆盖本次。修复MEM1生命周期也不会自动接通多模态encoder、递归NDU或产品θ加载。
