# 随机 STOP 与正 RR 的新纯理论 profile：独立审查

审查对象为 `ndu-positive-rr-stopped-b388`，最终 manifest `b1cad5317db6765151c44e4c0632009fb8ae67a5046ec4158a473f45b2653c30`。已完整阅读核心、有限世界枚举、组件与证明；没有执行新的神经模型、求导或随机样本。作者的 5,418 个有理有限世界组件结果与源码 hash 相符，审查未将它们冒充真实 Hepta 训练。

## 核心公式与接线结论

每个活动节点在动作揭示前采用 c=1/16、beta=1；每个 RR child 单独执行原 actor 和完整转移，随机 STOP 是 child kernel 的一种结果。STOP 后偏好 identity，不添加后续收入。child 包络统一以 1 为上界，活动根 A=16/17、延续概率 r=1/17；不能搬用固定三次 shared 的旧根上界 16/19。

有限 cap 的恒等式 E[T_L]=f(z)[1−{r(1−z)}^(L+1)] 与递归单侧偏差方向正确。独立 Fraction 重算 H=3、L=4 得 root sample 下界 2048/4913、上界 16/17，配对差宽 2576/4913；人口 W−E[T_L] 上界为 421595730384080672162/5258134965846856032254648025，约 8.018e−8。该小值偏差不能直接变成梯度偏差界。

完整实际 actor factor 包括随机 STOP，按唯一实际节点计一次；强制 STOP、未访问潜在节点和辅助计数无 actor score。whole-child baseline 在检查该 child 的 status、偏好与内部拓扑前就替换整块，因此没有保留依赖本次 actor 的随机拓扑。原固定生成器的首阶 likelihood identity 与有限枚举的精确概率导数一致。

原输出 law 可由每根固定 child0-until-STOP 的单路径恢复，也可由递归 1/N 权重的归一化测度恢复。四个独立根的跨根 PP、PQ 和完整 QQ 给出无偏 proper-risk U4；STOP 使实际拓扑内生，平铺所有 leaf 会产生 length bias。组件保持同一个外部 Q=(3/5,2/5) 同时定义 harmonic terminal g=(7/10,4/5) 和 proper risk，没有用两个不同目标偷换结论。

## 审查发现并已在封版前闭合的接口点

1. clone 不仅要保持 parent 未变，还要在 transition 前核 child 初态逐值等于 parent；坏 clone 的控制现在在 policy callback 之前拒绝。
2. Edge 类型与 STOP 语义在 delivery 前核对。真实 STOP 必须已交付、无 core、无第二 forced STOP；非 STOP 在 horizon 交付必须明确真实 forced STOP。坏 STOP 控制零 delivery callback。
3. policy 不能读取辅助 N、潜在 shape、child index 或整树研究预算；地址仅用于 RNG 和证据名。仅称 N 外生不足以允许 policy 随 N 改变。新增精确反例的真实均值 268/289 与误用 IID 公式的 76428/83521 不相等。作者已将该约束写入源、证明、README 与协议。

## 工作量与尚未闭合的边界

完整潜在 cap 最多 124 次 auxiliary coin、155 次实际 action/core 和 125 个输出；真正随机 STOP 可提前剪枝。立即 STOP 的最大五 child 控制只有 5 个输出、5 个 actor、0 core。原费用表不另收 actor 费，单根含 encoder 的保守服务上界 13,085 credits；四根共享一次确定 encoder 为 52,310。CPU、文件写入、整树研究资源与每条原服务路径预算需分别记录。

本包是 pure profile 和精确组件，实际七动作神经 adapter、完整 core / emission 接线和真实资格尚未因此闭合。totality、有限 PRNG、数值拒绝边界、完整生成器路径导数及 Gaussian proxy 修正仍需其各自合同。STOP 后 identity 与另一个固定剩余时钟的数值失败吸收 profile 不同，不能静默拼合；旧 a733 joint gate 的 bound/profile 也不能直接复用。

完整源码身份与独立有理数复算在同名 JSON；审查没有修改任何已封源。
