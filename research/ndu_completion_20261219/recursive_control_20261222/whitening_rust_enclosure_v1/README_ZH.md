# Whitening 整体误差：严格 Rust 接口候选

日期：2026-12-22（America/New_York）。

## 本轮完成

基于 main a09f6a410113eea200c5d4651d1c61d8dc7e0fea，新增独立 enclose_z_to_original_q24。
它保存完整或部分坐标区间，区分唯一Q24、舍入未决、域未决、确定越域与算术未决。
旧转换函数、旧量化器及其 quantization-only 字段的原含义保持原字节。

新实现419行，七个固定回归所在文件253行。实际编译、测试和格式化尚未执行。
Root 已全文审实现、回归、证明与原量化器，并完成31项静态身份和接线检查。
本候选排入继任隔离 main-a09 的正常构建、测试、fix、fmt 流程；当前 Riccati 工作目录不变。

## 接受条件

完整闭区间处于原域内，且每个坐标的两个端点具有相同 ties-even Q24结果时，才返回完整 raw 矩阵。
此时整体坐标误差的最大绝对值至多半个Q24 tick，包含 whitening 变换误差。

原 cancellation 反例在这个保守 binary64 接口中返回 UnresolvedRounding。
独立有理参考的 -341 结果保存在 whitening_enclosure_v1；本接口未声称自身给出该精确结果。

| 状态 | 含义 |
| --- | --- |
| UniqueQ24 | 所有完整区间均在域内，且各自属于一个闭 ties-even cell |
| UnresolvedRounding | 完整域内包围跨过至少一个量化边界 |
| UnresolvedDomain | 某区间部分越域，真解是否在域内仍未知 |
| ProvenOutOfDomain | 至少一个完整区间严格位于原域外 |
| UnresolvedArithmetic | 保守算术拒绝，已完成坐标仍保存 |

## 算术及工作边界

证明绑定正常标量 IEEE binary64 运算与现有编译约束。
whitening 算术拒绝 subnormal 操作数/结果/邻居、非有限结果及未经精确恒等式解释的零。
OriginalIncrement 直接保存原字 singleton，包含有符号零与最小 subnormal。

向外包围可能比真解宽很多。独立同伴给出符号例：
a=MIN_POSITIVE，L=[[a,0,0],[1,a,0],[1,1,3]]，s=[1,1,3]，真解[0,0,1]在max100域内。
递推区间可先放大到约2^971再发生除法溢出；应返回算术未决，不能据此断言真解越域。
此例仅作静态推导说明，没有新增或替换冻结的七个运行回归。

维数帽保持driver<=32、utility<=8；端点请求结构上最多2*8*32*33=16896。
请求计数包括拒绝和精确恒等式，浮点操作计数只含实际端点四则运算；两者均不是总CPU成本。

## 原件与验证状态

- source bundle：02db87e1e8337327df917f9751806ab593779de5。
- 157,486 B；SHA256 c96685fca3e9f30f1eb538356fb0cac39f3cf3b4c788eba5794af6f2484ca915。
- 17个成员均已全文回读核同，包含原main文件、四文件补丁、证明、固定回归和静态检查。
- 本目录 candidate 文件是未注册审阅副本；库接线的完整差异在原bundle内。
- 后续实际门的首次失败、完整日志与格式化差异另行保留。

对象提供数值证据；实际来源绑定、调用侧处理、运行环境和owner采用继续分别验证。
