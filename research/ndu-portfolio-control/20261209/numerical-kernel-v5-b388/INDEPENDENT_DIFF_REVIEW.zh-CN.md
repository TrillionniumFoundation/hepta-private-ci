# numerical-v5 独立差异审阅

审阅范围为 `ORIGINAL_V4_TO_V5.diff` 和原 v5 的 `_terms`、`_survivor_transport`、`_BridgeImplicit.forward`、`sample_interval`。本记录位于执行 seal 之外；未修改或运行任何冻结神经源。

1. API 明确限制 CPU float64。二进制 64 位在 1 以下的相邻间距是 2^-53，正中点是 2^-54。对于已经计算出来的 `F` 满足 `2^-54 < F <= 2^-53`，`1-F` 舍入为 1 的前驱，严格小于 1。
2. 新分支还要求原先 `Sdirect == 1`，因此它属于 v4 的拒绝域。v4 已接受的输入不进入该分支；除返回一个布尔标记外，原路径的算术表达式保持不变。这个源码结论不替代端到端资格和媒体一致性检查。
3. 修复后的 survival 同时进入 survivor likelihood score 的分母以及直接条件传输的归一化。修复 survivor 的 log mass 使用 `log1p(-F)`，避免将前驱的对数冒充原微小 hit mass 的补数对数。hit 分支、近边界参考和其余拒绝守卫没有扩大。
4. `F` 本身仍是有限精度实现返回值；这不证明其与理想首次通过概率在整个新增域一致到某个统一误差。原 Gaussian/bridge 有限 PRNG 程序和理想解析 law 的导数也没有因这个分支而被证明完全一致。

结论：所审差异没有新增的公式或接口阻断。适当结论是修复一个已识别的 complement 双重舍入拒绝区间，另由明确资格及已有一点严格证书支持。不能表述为所有浮点输入的统一稳定性或无偏梯度证明。审阅本身计 0 神经路径、0 梯度向量、0 optimizer updates。
