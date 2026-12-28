# 同账户工作、存储与失败前缀合同

状态：冻结源稿，0编译/测试/H/数值入口。已有账户的 maximum、deadline、cancel、first failure、profile 和私有 counter 均不变。本合同是结构工作定价，不是机器指令、RAM 分配器实际占用、CPU或物理 service clock 的上界。

## 1. 形状

沿原源：N∈[1,16384]，G∈[1,1024]，等待 age 数 K∈[1,11]，原边总数 A≤G+K（实际完成链最多 K−1 条 StillPending）。各 Done 非空，所有原行恰一次进入最终组，原单位权重不变。所有形状先在同 owner 只读校验；全部索引前有原合法性或显式 get/checked guard。

新增保留槽的完整上界：

R_new = N + 2K + 4G + A + 1。

分解：binding1，age incoming K，done incoming G，post mean G，Done-fee accumulators G，local attempts K+G，edge attempts A，terminal attempts N。进入分配前一次核 original_retained+R_new≤262144；循环每次追加仍核。计数不重置、不扩帽。

## 2. 原收费位置与完整公式

冻结结构 rates：

| 调用位置 | 正增量 | 在什么动作前 |
|---|---:|---|
| solve entry | 1 | completed primal检查 |
| binding preflight | 1024 | 形状/身份固定检查与 binding copy |
| full validation | 4096(N+G+K+A) | 原行、成员、public边界与完整primal遍历 |
| allocation | 1024+B | 全部新数组容量申请/初始化 |
| each local | 2048 | arithmetic/incoming复制及A/B/两乘积 |
| each edge | 512 | 原边复制、exact count ratio、incoming加法 |
| each terminal | 512 | 原终值复制、1/n、负号、两共享费用和 |
| finish | 256+16(N+G+K+A) | 完整性遍历与成功receipt构造 |

B是源码通过checked usize算出的请求元素容量字节：

B=(K+G)size(Interval)+G size(Option<Interval>)+G size(DoneFee)
 +(K+G)size(LocalAttempt)+A size(EdgeAttempt)+N size(TerminalAttempt)。

所有 Vec::with_capacity 在allocation收费之后，后续固定数量push不主动扩大容量。系统分配器对齐/元数据不作为“精确物理RAM”宣称。固定State/Vec头/最终receipt的结构费包含在基础项。

成功路径新增总工作恰为：
W_new=2305+B+4624(N+A)+6160(K+G)。

数值逻辑次数为 K+G 个 derivatives、2(K+G)个 product、A+N个 count-ratio、A+2N个 add、N个成本negate；公开 logical_numeric_calls 的三项仅报告 derivatives/edge-ratio/terminal-ratio，不能把它冒充全部机器算术指令。production新增exp/flow/terminal-assessment/forward/model/native调用均0。

checkpoint 无新增正工作，但同原 WorkMeter 检查累计report/账户身份、deadline、cancel和first-error。即使shape合法，当前账户剩余额度不足仍必须失败；不承诺最大形状能在任何原额度内成功。

## 3. 首错与每阶段前缀

1. owner 没有 source：旧operation直接NotPrepared，credit未开始；账户拒绝。
2. credit entry/binding额度不足：保留started/首错/工作镜像，未进行未付费的数值或数组复制。
3. source存在但primal不完整：保留原source/valuation与失败credit，不伪造完整值。
4. 整体reference cap不足：binding和新数组尚未复制。
5. full validation/checkpoint拒绝：已付费binding保留，数组尚未分配。
6. allocation/checkpoint拒绝：已创建的有界数组保留；无数值成功receipt。
7. local/edge/terminal拒绝：输入先保留，已发生的每个返回随后立即写入progress，失败位置以complete=false表示。
8. final checkpoint拒绝：全部行可完整，但receipt仍None，不能由“行全”推完整接纳。
9. caught unwind：credit in_flight→Unwound；原owner OperationGuard拒绝同账户。后续调用不重新收费、不重启。
10. 原成功credit的再次调用：拒绝CoordinateCreditAlreadyStarted，旧receipt仅历史，不重做数值。

observed_work_range 是已更新的镜像；如果meter自身在提交正收费之后、镜像更新之前unwind，原private counter仍是权威。本次实现不提供外部meter callback，测试只在cfg(test)私有位置注入失败。

## 4. 不增加其他资源契约

无H请求，无socket/磁盘/网络，无外部模型或loader，无新共享mutable状态，无普通ref写。原 forbid(unsafe_code)、Cargo/BUILD依赖与旧V1/DENY_ALL门保持。后续正常gate须由Root完整合成源后冻结独立请求；本包没有可直接派发的exec请求。
