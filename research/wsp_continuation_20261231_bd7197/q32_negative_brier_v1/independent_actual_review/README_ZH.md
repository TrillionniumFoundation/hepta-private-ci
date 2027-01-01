# negative-Brier Q32：一次 stdlib 组件实际结果与保存清单审查

Root 的唯一固定组件执行和外层进程均为 exit 0。512 个整数包络、512 个本机 binary64 最大 loss 端点、24 条固定折扣路径、6 个 signed tie 和 3 条目标区分路径全部完成。9 个完整 JSONL 文件共 3,444 条记录，本树保留完整原字。

## 有限执行范围

共有 2,359 个 Q32 步、2,365 次手写 signed RNE 与独立 round(Fraction(product,Q)) 对照、2,359 次精确线性参考步、2,332 次非末端加权误差界步、2,386 条完整状态记录和 27 条路径记录。projection_changes=0。所有 I/D/W、精确 Fraction 值及误差界均保留，长整数用十六进制。

量化域内的证明给出投影不触发和误差上界 511/8589934592。有限检查支持源码组件的实现；它没有执行原 Rust、HIA、SDK 或部署二进制。本机 JSON/binary64 端点也不能代替生产运行时资格。

N=1 的两个人工 law 使期望 Q32 utility 都为 −1，而完整分布的全局 Phi 分别为 −1 与 −sqrt(2)。平方根未数值求值；这只说明目标不同，不识别实际 checkpoint 的 law，也不否认另从完整分布计算 NDU。参考 proposal 只接收此前已形成候选的 receipt digest，不是动作优化器。

## 保存审计

saved-only 审计重新散列 15 个冻结文件、48 个所选 runtime key、全部 9 个 JSONL 和控制回执，逐条解析 3,444 个原记录的身份与结构。27 条 PATH 和 2,386 条 STATE 的 I/D/W、根 Fraction 字段一致；未重复 Fraction 递推、RNE、host float 或 checker suite。

原 artifact 清单列 INTENT、9 个 JSONL 和 RESULT，共 11 项；自身及 TERMINAL 在新完整归档清单中补充覆盖，原件不改。源与 runtime 的当前字节复核不重建历史文件系统时间线；原执行后的哈希通过来自已保存 runner 结果。

## 成本与局限

RESULT 的 CPU 1.212079 s 自进程起算，wall 1.0650205940037267 s 自首个 monotonic 采样起算，起点不同；不能相加或以两者差推导资源违规。TERMINAL 前缀 CPU 1.2128709999999998 s、wall 1.065813059998618 s 与 RESULT 重叠，均在最后 fsync/外部退出前。完整进程 wall 未独立测量；Root 的外层 KILL 10 s 限制与最终 exit 0 单独绑定。

全部原 Rust/HIA/SDK/model/gradient/RNG/network 计数为 0。没有新模型质量、全局 NDU 增益或部署资格主张。审查者是组件源码作者，Root 完成唯一执行，本审查只对保存产物再次核对。公开包只移除临时工具 session handle，原始工具 JSON 对象保留在另一个私有包；它们是工具返回对象的 JSON 保存，不是网络 wire 原始字节。
