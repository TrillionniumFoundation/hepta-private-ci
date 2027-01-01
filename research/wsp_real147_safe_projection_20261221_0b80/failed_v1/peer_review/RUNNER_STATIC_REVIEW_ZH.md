# 真实 147 参数投影：完整 runner 与协议静审

这是前一份核心静审的补充。完整读取 `run_synthetic_once.py`、`run_real_once.py`、`real_pipeline.py`、`prepare_protocols.py` 与两份 protocol draft，并逐字/逐 SHA 复核两协议引用的全部 19 个源，共 98,362 字节；两者的 source map 完全一致，之前审过的 12 个核心文件未变。未导入目标模块、运行任何资格、投影、head 或图算法。

本轮审阅的 synthetic draft SHA 为 `8c79ebc6cf228c6b81dc63fb8abe0e6569037d97a7654fdb33722f6e1fccf5eb`；real draft SHA 为 `3686045f800140002ace0d53f58c0c56ce9c96927e89a43bedb5cbb321233932`。完整源身份及只读复核记录见 `FINAL_SOURCE_AND_PROTOCOL_PINS.json`；六份 runner/协议原字保存在 `runner_snapshot/`。

## 结论

未发现新增的执行前阻断。核心数学结论保持。当前真实协议仍明确等待合成结果，因此不能把本静审写成合成已通过或真实实验已执行。完成协议冻结、原一次合成 durable 成功和结果 pin 后，可按父任务的授权准备真实唯一执行。

## 已核实的执行顺序

1. 六个数值线程环境变量在 NumPy 导入前必须全部为 1；两入口均设置 CPU、地址空间、文件尺寸/描述符、单 CPU affinity、alarm。真实入口另显式检查 nice≥15，并设置整数文本转换上限 20,000。
2. 合成入口仅读取固定源码与原 AST，固定后创建独占锁；没有打开真实 export。其小型 fixture 源码已由核心审阅覆盖，不能因为协议包含真实 runner 源的身份就称它读取了实际世界。
3. 真实入口先核全部源、固定合成结果及其源身份，再创建 once 锁。运行库字节、OpenBLAS 核/线程和原完整 numeric profile 必须相等；任何差异在投影之前停止。
4. 真实原 head 必须先覆盖所有 76,984 状态，并把每个 Q6 原字及 first-legal 动作与保存父基线对齐。基线失败时保存明确结果，退出码 2，`projection_started=False`；不会继续构造候选。
5. 仅一次冻结的 sparse active-set 提案。四个 alpha 轴先完成全部原行的 exact 检查、实际字范数、弱对偶 gap；完整 exact 结果和每个候选 body fsync 保存后，才按预定 exact-objective/轴索引次序运行实际 head。
6. 选择依据是首个通过所有状态真实动作安全门的预定候选，不读取根收益来改变方向或阈值。父候选复用已成功的完整基线。固定数据下的候选拒绝会保留，不隐去失败后续重拟合。
7. 当获选候选与父完整动作轴完全相同，复用保存 canonical 父值并报告所有 177 根 gain=0、零新增 occupancy 评估，数学上成立。动作轴变化时才做新的 177 次 exact own occupancy；该阶段不能叫零评估工作。

## 输入与资源边界

真实阶段白名单由冻结源码、两项协议/合成结果和已 pin export manifest 构成；不包含 independent、truth、R3 或两批64载荷。输入绑定前的 source/profile/library 读取另有记录，不能说它们在后装的 hook 内。NumPy 与 `numpy.linalg` 在封闭 hook 前加载；后续被 hook 拒绝的延迟加载必须作为原事件失败保留。

真实上限为 180/181 秒 CPU、768 MiB AS、220 秒 alarm；170 秒 CPU/205 秒 wall 的常规预算和 dyadic 的 160 秒 CPU/195 秒 wall 为终末留余量。整体输出通过 Writer 写前预留控制在 64 MiB，含 1 MiB terminal reserve；每文件 4 MiB。真实最多 307,936 个 cached-head 调用，即父基线加至多三个非父候选，不包含新的 W1/representation 或整 Actor。完整结果打印 flush 后再次检查事件 CPU/wall。

合成上限为 15/16 秒 CPU、512 MiB AS、20 秒 alarm、4 MiB 总输出及 64 KiB terminal reserve。真实与合成的最外层 GNU timeout KILL 分别仍须按协议使用 240 秒/25 秒；它们不由 Python 的 alarm 代替。H 的真实 270 秒 supervisor、1 GiB memory、单核 CPUQuota 是另一个外层，不应与进程 AS 帽或 Python 自计 CPU 混淆。

## 最后执行前的固定条件

- 冻结后的 protocol SHA、源 identity map、原一次合成结果及原退出/完整日志必须保存；真实 `synthetic_result` 不能保持 null。若只修改冻结状态与此结果 pin，应保留 draft→frozen 的元数据差异。
- 原样保存实际 `timeout --signal=KILL ... python -I -B ... <protocol SHA>` 请求以及六个线程环境值；本审阅核的是这些要求，尚未看到未来工具调用本身。
- Python 资源终末检查不等于 H 成功；必须等原 job durable terminal 与完整 stdout/stderr 后再宣称完成。
- 不把 `SAFE_RESEARCH_CANDIDATE` 这个标签理解为收益严格提高。程序另报 positive/zero world 数；非父参数也可能动作完全不变、收益全零。
- 即使精确 primal/dual gap 为零，所证明的最优性也仅针对到固定 direct_q147 参考方向的欧氏投影目标；它不等于期望任务收益最大化、全局 NDU 最优或优于同预算训练。

无新数学运行、合成运行或真实模型调用由本审阅发起；原文件保持不变。
