# 完整理想 κ 族的区间 point-oracle：唯一实际结果

本轮唯一 actual 已完成，终态确认、exit 0、无自动重试。新 solver 1/1，22 次查询、21 个中点轮、88 个逻辑 worker 回复。目标为精确 1/1000000，实际 gap 的外包络为 [0.000000335278845802854810014764, 0.000000335278845802854810014765]。

全域理想族能量最小值被包围在 [2218.148931940898678029209302590516, 2218.148932276177523832064112605282]。这是已绑定同 parent、完整 ledger h、原 Gram/c 和四份互斥完整列 ownership 的理想 κ 族结论；不是所有 F32 参数的全局最优性，也不是完整 LLM 持出性能结论。binary64/nextafter 的执行模型与正确节点计算仍是条件，节点诚实性未被证明。

## 成本与通信边界

整棵实际 child 的 wall 为 3.6995711709996613 秒，CPU user 3.24581 秒、system 0.348996 秒，RSS 42556 KiB。核心准备阶段 wall 0.8286376729993208 秒、CPU 0.8041623700000002 秒已包含在上述总成本中，不能重复相加。实际使用 7767 次 exact operations、1527196 次 float endpoint operations、3054392 次 outward nextafter。

初始逻辑输入序列化为 373232 B；查询广播 14832 B，实际回复序列化 31584 B，查询加回复 46416 B，包含初始输入共 419648 B。四个 worker 在一个进程中运行。物理网络、完整 checkpoint/encoder 初始分发及真实节点并发没有在本轮测量，不能把这些逻辑字节直接当成真实去中心化端到端通信。

旧 exact point 的整棵 child wall 约 8.02 秒，目标是 2^-100；本轮约 3.70 秒，目标是 10^-6。两者不是等精度基准。只读检查旧 witness 的全部 62 条 query 与 248 条 response，确认两个 trace 字典相同，只有查询 u/bytes/SHA、回复 bytes/SHA 和最终累计 work/最终能量界。没有逐轮 LB/UB、累计工作或时间，因此不能从已有材料识别首次达到 10^-6 的前缀，也没有重跑旧 solver 或补造时间/计数。

## 资格、来源与读取

新增 adapter 资格仅执行一次：8/8 组、19 次预期拒绝、3 次确认终态的 operator CLI。之前 interval core 的 27 次尝试保留，其中 6 次独立参考失败原件完整保留；旧 31 core 与 26 parent binding 资格没有重跑。I/O 失败后的 stdout 回执保留已由合成 CLI 覆盖；该轮未强制触发 timeout。

实际 94 次源码/输入 pre/post 读取共 7097606 B，全部身份一致。原 NPZ 归档字节读取两次用于 pre/post 身份核对，只打开一次 NPZ 并解码 w 一次（764 个 exact promotions）；模型 forward、候选构造、Gram/basis/hull 重算、旧 solver 和 exact fallback 均为零。已有 exact 结果只检查 enclosure overlap，没有收紧本次新界。公开答案与私有原 solver 返回逐字段相同。

POSTRUN_AUDIT.public.json 记录独立只读的 26 项核对和实际成本。EXACT_PREFIX_AVAILABILITY.public.json 记录缺失的历史前缀证据。INTERVAL_RESULTS.public.json 与 OPERATOR_COST.public.json 是原公开文件的逐字节副本；协议、请求和根审阅文件是明确移除路径/请求 id 的公开投影，附原始字节 SHA。

完整私有包在 Library，保留冻结准备、唯一 actual、8/8 adapter 全部原件、原数学资格包及失败历史。公开白名单不包含 raw NPZ、私有 witness、原请求绝对路径、账号或认证材料。另行提出的联合单侧支撑改进没有用于本轮，也没有修改本轮冻结源码。
