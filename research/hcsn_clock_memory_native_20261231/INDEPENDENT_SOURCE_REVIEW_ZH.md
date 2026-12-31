# Clock memory HIA lowering：独立源码审阅

## 结论和范围

对冻结的 build.py、raw.py、prepare.py、ABI.md、CPU Gene/Memory 定义及两个生成辅助文件进行完整只读核对，未发现阻断这个有限 ABI 的源码缺陷。本结论为静态审阅，新增 HIA 数值调用、CPU Memory.ingest 和自然任务样本均为 0。编译、镜像及实际 153 次返回尚须独立资格，不继承旧 integer526 或 episode96 的结果。

已读源码身份：

- build.py：9c5c0d5f89feaff5840223f33d83aab7ecb4641457fb81daa649072c14bf2bff
- raw.py：e80750a525275fb049860d91fbdc2fbbb2eb16ca7dae309f3d9c635e9bc9d50e
- prepare.py：15344f010c5ea8f82d2ac75a5480aca69937bd8147b730c53e4ac3d729af5153
- ABI.md：f46e109358d0254e386d9e3c5b5e07919e162a6ca6922526d1b28b5de561b3e8
- clock_memory/model.py：1554d2fa4a1e46f7ab0d35b7ec7a83f0cd62e6883cb4d4f20ec50014633117f4
- Function 生成辅助：23f3103ba7809ee7e8ae2ab0b1d1cb453a37653fd90316ba9498e52e4212e4bf
- word_load/store 辅助：6f30af1e157ad8005b0c9dfe4b7cfaea89cd1e49592592aa1696699da18b09b4
- 冻结生成 HIA：c23d938dd58d0a33615dd317c2042b2ed72d772a96d92dcec83016ede300172f
- 冻结 153 输入 manifest：60a0f135de5ad109f8b58f4c6c3d01fc63a7f696d1daf4d41efb0d131314baee

## 检查结果

1. 所有显式 error10/error13 分支均在 values 块的首个 store32 前。头部先检查最小长度，再解码范围受限的 S/C，随后验证精确 extent；所有保留字节、三者标签、时钟、未用槽和完整 N 项 F/G 参数均验证完成才写入。
2. S≤33、C≤8 给 N≤264、R≤64。config≤4352、input≤192、state≤2208 字节。record_value 对合法索引产生的四字节值区间位于对应记录内；事件最大下标为 state_length−1。checked usize/u64 运算在这些界内不会溢出。
3. 对目标 j≥C，源为 j−C<j；按 j 从 N−1 到 0 写入，读取时旧源尚未覆盖。j<C 直接从独立 input 取值。实际读取 selector/source/weight；weight 已严格等于 1，u64 乘积后转回 u32 保持任意 i32 的位表示。值与事件区域不相交。
4. 事件按 row 从 S−1 到 1 移动，每次读取 row−1，最后写入新的 32 字节引用。事件与值具有相同的 newest-first 排列，不会出现事件跟随错误记录。
5. 旧 count=k<S 时，所有 i≥k 记录已经过全字节零检查。更新后 i≥k+1 的来源仍为零，新 count=k+1；因此这些槽不会变成值为零的虚构观察。满容量时只舍弃最旧记录。
6. 空状态要求旧 cursor=0，允许首个 tick 为任意 u63。非空状态要求 old≥count−1、old<2^63−1，且 tick=old+1；先验证再加一。新记录最老派生 tick 不会为负，最大 tick 不会溢出。
7. raw codec 的 Gene 是不可变且完整规范化的 F/G 文档；decode_state 构造 Sample/Memory 后重新编码并逐字节比较。准备器以显式列表移动构造 91 个正例，全 buffer 比较；62 个拒例保留整个原 state。没有调用 CPU ingest 或另造自然样本。

## 不应外推的性质

该 ABI 明确要求三块不重叠 owned buffers。内核仅比较 opaque Gene/clock 标签；标签不是授权。expected count/cursor 不能证明整段历史身份，调用方仍须保存可信的最新完整 state 前沿和完整 Gene/config 身份。事件字节只是引用，不证明外部事件真实发生。

正常返回拒绝的整 buffer 不变，不意味着崩溃或外部动作具有事务原子性。这里没有原生 interpolation、resize、持久 owner、连续 theta 过程的有限充分性或任务质量改进证明。五组有限正例不构成整个 S×C 域的穷举；域外范围与 CPU 大容量模型不继承资格。

## 后续固定资格

独立新 adapter/协议预定使用原 153 个 prepared calls。构建准入另取固定首个正例、最大域最后正例和 entry-weight-two 拒例，每个 baseline/candidate 各一次，共 6 次。总预算 159 次；0 warmup、1 repetition、每个唯一 key 最多一次，失败或未知立即停止，完整 intent/receipt/三个返回 buffer 持久保存。编译预检不调用 evaluate/adopt/owned invocation。
