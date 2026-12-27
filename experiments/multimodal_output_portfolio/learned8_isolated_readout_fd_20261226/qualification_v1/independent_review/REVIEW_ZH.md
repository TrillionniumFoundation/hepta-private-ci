# 两个 readout 块独立方向：源码交叉审查

## 结论与精确版本

本次审阅最终 source manifest `6262ff524b5c577965022d7f040ec6099f4015262bab3a17720dd4020da3a375`、executor manifest `b326346490a72cea572b1102f0b1e80d4015e5864d590bfd31f5f2da0821e3bd`。142 个非自清单 payload 逐字核验，其中 132 个与已实际通过的 learned22 闭包相同。当前所审数学、参数固定、记录计数及执行接线范围内，未发现未解决的确定阻断。此为源码审阅，不是数值通过或执行授权。

旧候选 source `cb966405…` 的确定封口问题已修复：最终 kernel 包含 ndarray direction，而原 `integration_io.plain` 不接受 ndarray。现在只有最终报告把 direction 明确 `.tolist()`；`isolated_readout_directions` 真实完整 typed 返回仍保存原数组，后续运算仍用该原数组。完整 kernel 保存与最终 typed→plain 比较因而进入相同 JSON 投影域。没有修改候选算术、门限或计数。

## 数学与身份链

1. `directions` 从本次 fresh base 完整 VJP 的两个块分别计算 L2 和方向；不是沿用旧 VJP handle，也不是按新目标选取训练提案。实际方向由 `g/norm` 的 F64 词决定，解析配对另以 `fsum(g*d)` 计算，未把近似 norm 当精确单位长度证明。固定范数下限和 signal 条件可以拒绝本次执行，不能预称其通过。
2. `shifted` 先从新 readout Owner 取完整 22 块，只更新指定一个块，执行原 box 准入；随后用 `fixture['walsh_owner']` 经原 `extend_owner` 构造合法 Owner。它复用原二十块及初态模式，避免以 17 块 original_owner 传错类型，也避免 generic `make_owner` 重写初态模式。
3. 每个 ±h、±h/2 均重新调用完整 `core.forward` 和独立 native objective。当前 worker 进程可以相同，但 180 个 LINEARIZE 是本次实际新请求；唯一 base reverse 使用同一 fresh base 的 live estimate，后续扰动没有沿用旧 VJP handle。
4. 同一个 base、同一 `make_extension` 系数只构造一次。base G 是保存的 fixture G；所有 trial G 使用 `G_base + sum(c*(head_trial-head_base))`。四模态每行的原系数 L1 为 STRENGTH/4，STRENGTH 仍 1/64。M、embedding、missing、kernel、费用向量均保持固定。`attach_leaf_bars` 只调用一次，之后只调用一次全树 adjoint。
5. 八个 `frozen_graph` 返回分别比较未选择的 21 块、embedding/missing/input5、全 21 节点的四 state、actor 特征/logits/策略/reach、两类创新 raw/probability。初态模式、input/head/initial 对象及 kernel 同一性也检查；输出 head 至少一个词必须改变。它验证本次实际固定物理图，不能泛化为所有 readout 或未来 actor 残差均不影响路由。
6. 四 FD 固定 h=1/16、1/32，ATOL=2e-13、RTOL=1e-4；解析值和 FD 值都要达到 100×各自同一 bound，且有限、误差不超界。此条件排除近零值仅靠绝对容差通过。它仍是两个预选方向，不是 3,144 坐标全基底，也不提供 Hessian 或泛化保证。大步长可能出现实际截断误差导致失败；不得据结果改标准。

## 独立计数

| 项 | 源码推导 | 固定数 |
|---|---|---:|
| 动态树 / 节点 | 1 base + 2块×2步长×2符号；每树21节点 | 9 / 189 |
| 边 / batched ticks | 9×20；每边16tick | 180 / 2880 |
| C0 forward / scalar LINEARIZE | 9×10 batches；N2 | 90 / 180 |
| C0 reverse / scalar VJP | 1×10 batches；N2 | 10 / 20 |
| 完整物理 reverse | 20边 + 唯一 initial + 唯一 input | 1 |
| native callbacks | 180×4 +20×4 +HELLO/QUIT与进程记录7 | 807 |
| C0 callbacks | 2×(90+10) | 200 |
| 检查 snapshots | 4 base +8 frozen graph +4 FD +1 counts | 17 |
| 全 study snapshots | 807+200+6输入+17检查+8标量+2 entry+1总结果 | 1041 |
| named calls | 全 COUNTS 字典独立求和 | 4403 |
| captures | 4403 returns +(4403−2880) non-tick requests +1041 | 6967 |
| events / frames | 2880 tick intents +2 finish；加全部 captures | 2882 / 9849 |

精确 source/protocol COUNTS 和 resources 已交叉核同。原始 native 参考只读本次 base 的 20 primal＋20 reverse 各七词，仍是 280 个参考比较；它没有为八棵 trial 重跑旧参考矩阵。`count_summary` 在宣称持久化前显式 flush，最终 child 还检查 requested/returned/recorded/durable、close、全部 typed 返回及源后验。

## 执行与保全边界

runner 的唯一数值矩阵差异之外，只改新 profile 的 schema；先前实际通过的 grouped writer/reader/环境/来源门保持原字。child 最终保存完整 kernel、finish、close、最终调用索引、全部 typed 读回后才成功。outer 使用自己的目录优先 import 新 `executor/learned_success.py`，独立重算四个保存 FD 标量与记录门，再要求 child exit0、完整 science ZIP、outer ZIP 及真实 normal 成功。

`source/research/learned_success.py` 仍是旧 profile 的未调用副本，与 executor 新文件不同；本次实际 import 路由已明确，child 未调用它，不构成本次阻断。未来若直接调用该旧副本，须另行选对 profile。

既定 600/780/900 秒、450 CPU 秒、3 GiB child AS、4 GiB normal、1.5 GiB raw cap 和全部归档/磁盘门保持。源码审阅不能证明墙钟或磁盘预算必定足够；预算失败必须原样保留。实际原请求和返回仍须先保存，运行及发布均由 root 单独负责。

## 未执行事项

本审阅没有 import 候选模块、没有模型/FD/VJP/native 调用、没有读取目标或新数据、没有修改候选、没有移动 Git ref。只读源码、manifest、旧已恢复 source，对常量和文件身份做静态检查。现有 learned22 联合 FD 成功仍保持原范围；新四 FD 结果尚不存在。
