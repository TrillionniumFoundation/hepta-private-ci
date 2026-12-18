# 854 次真实 BP4 隐藏捕获：执行前方法与数值边界

本阶段尚未启动。范围由已经完成的 selector 固定：17 个 SQ 世界 136 行，其他 111 个 BP4 世界 718 行，共 854 次真实 BP4 `Actor.predict`。旧 design161 π* 的 1,387 行直接复用已合格 NPZ。不会重新运行 selector，不进行 Bellman/Boolean DP、优化、梯度、熵采样或新候选选择。

## 一次前向与原数值身份

原 fresh128 没有保存 H49。本阶段必须实际执行 trunk/head，不能将这种重建记作零 Actor。直接复用已合格的 `actor_capture.py` 2357 B：代理只保留原 `np.tanh` 返回对象的引用，并把同一个对象原样交回原 head matmul。保存 H 的复制发生在 `predict` 返回后。每个选中状态只有一次实际预测，没有第二次 represent、head 或隐藏计算。

模型完整 SHA 为 `1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134`，原模板 family 为 `renewal`、网格 31、输入 85、隐藏 48、输出 4。此 family 的 `represent` 不调用 tanh；每次预测必须恰好观察到一次原 head tanh。模型的四张量和物理模板运行前后保持原字节/身份。没有参数编辑。

沿用原 desktop venv、Python 3.12.3、NumPy 2.3.5、SciPy 1.17.0、原两个 OpenBLAS image、每库一个线程、FE_TONEAREST 及 affinity 0–47。完整 profile 与 original fresh128 `NUMERIC_PROFILE_FROZEN.json` 逐字段相等，并在结束时再次核对；每次预测前后检查舍入模式。这里不声称限定到一个物理 CPU。原 profile 不符时，在第一条 Actor 前拒绝，不迁移平台、不改变门。

`f32_codec.py` 复用原经过审阅的定义级 AST 提取器，仅从原 `tensor_io_source.py` 提取存储函数，不导入优化器模块。`original.py`、`common.py`、`limits.py` 保持原字节，以满足原 `definitions` helper 的导入闭包。其历史调度常量不被新 worker/launcher 调用；本阶段预算、alpha=0、Actor 上限仅来自新冻结协议。

## 逐字段证据

每个选中 world/state 重新核原 tar 与五个内容 SHA，再用原 JSON public/state 调用原 Actor。输出 q6、belief、logit、mass33、bank9 的全部 F64 words 必须逐位等于原 FULL_FORWARD；同时核保存 BP4 first-argmax。这里比较的是未修改 BP4 的原动作，SQ 所需动作只是未来约束标签，允许它与当前 BP4 不同。

H48 必须为有限 F64 且绝对值不超过 1，再追加精确 +1 bias。原 fresh128 没有旧 H49，因此不声称与不存在的旧 H 逐位对账；证据链是完整源码/输入/权重/profile 加被动捕获及所有既存输出逐位一致。任何差异保存原始 actual/saved hex words 并拒绝，不改为浮点容差。

每世界及时保存全部实际捕获字段与进度。全 854 行及 profile、输入最终一致性核验通过后，先冻结 `FRESH854_CAPTURE_INPUTS` 和 `H_CAPTURE_FROZEN`，再进行纯字节 alias 分组。这样后续诊断不能改变捕获队列。

## 合并与可行性边界

旧 NPZ 必须保持 SHA `e175023ff8c0e68077f7dc2409a9430cd4af0951c67bedaf09b516aeab7362c8`；其原 preflight 结果绑定同一 1,387 行、π* SHA 和 NPZ。旧 `reference_head` 与当前完整 BP4 的四行 F64 提升值逐位相等，旧 H 不重新前向。

将 854 新行与 1,387 旧行合并为 2,241 行，以 H49 原字节、legal mask 原字节、固定 q0/q4/q5 原字节分组。相同 key 要求不同动作是这套固定标签在共享输入/分数语义下的必要性冲突。没有冲突只排除这一种障碍，不证明共享 Q147 的线性、预算或 F32 受保护可行性，也不证明根目标全局不可修复。所有重复组、冲突成员与原域/state 身份完整保存。

同时报告 H 非零 F64 word 的最小原始二进制网格幂，用于以后判断 F32 系数与固定 H 的乘加是否需要下溢项；此处不把网格检查当作新候选的 native/BLAS 资格。

## 资源与失败规则

一项原 desktop 单进程工作，hard CPU 30 秒、wall 60 秒、AS 512 MiB，总输出上限 64 MiB；执行前至少 16 MiB 可用空间。数值库单线程，保留原 48 位 affinity 集合。成功时明确计费 854 次真实 Actor/body/head、854 次被动 H 捕获、4,270 个字段块 word 对账、854 个动作核对，以及 2,241 行只读别名分组。0 新价值递推、优化器、backward、HIA kernel、world/entropy、权重编辑。

原数值身份是选择 desktop 的直接原因；这是数秒级 CPU 证据捕获，不能用 Colab/Kaggle ready 状态代替原 Python/NumPy/BLAS image 的等价证明。不作新的云 readiness 断言。

单一 create-only 根和原 idempotency key。未知启动只能按原请求对账，失败不得自动重试、更换 selector、修改模型或放宽数值门。成功或失败均保留实际调用开始/完成数、逐世界部分产物和原异常。H 捕获完成不会自动触发任何 Q 求解或部署；后续共享 head 编译另行冻结。
