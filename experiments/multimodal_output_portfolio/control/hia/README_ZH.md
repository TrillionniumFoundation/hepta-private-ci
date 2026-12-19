# HIA 整数输出动作选择核

本页记录原 11 参数 `select_action`。新增四参数查询前预算核的独立全输入模型证明、512 个样例和 3,191 次神经轨迹原生调用，见 [QUERY_GUARD_ZH.md](QUERY_GUARD_ZH.md)；两个入口的证明域与证据分开保留。

这是 Linux x86_64 / SysV ABI 的研究 fixture。HIA 源码已经通过当前已部署工具链的 Core admission、直接机器码生成和 encoding check，并在真实 native evaluation 中完成冻结的 512 个输入。这里保留源程序、独立 Python 数学参考、精确原始 shared image 和不含账户或运行端点的技术回执。

本核只执行预算可行性过滤和整数 Q 值选择。Q 值的研究定义、Bellman 递归、神经 critic 以及生成器训练均在核之外；不能把这个成功结果解释为 HIA 已完成全模态训练或整个 NDU 求解器。

## 输入与输出

函数为 `select_action`，前六个参数是 `u64`，后五个参数是 `i64`：

```text
budget, reserved_emit, cost0, cost1, cost2, cost3,
qstop, q0, q1, q2, q3
```

返回 `i64`：`0..3` 表示对应 refine 动作，`-1` 表示 STOP。每个 refine 动作必须满足数学整数条件：

```text
cost[i] + reserved_emit <= budget
```

在 STOP 与可行 refine 动作中最大化 Q。相同分数时，STOP 先于所有 refine 动作；其后按动作索引从小到大选取。所有 Q 值采用同一固定点比例即可，本核不执行浮点运算或分数估计。

当 `budget < reserved_emit`，返回 `-1` 只表示没有可行 refine 动作。调用方仍要独立满足最终交付契约，不能把这个返回值理解为已经具备交付所需资源。

## 预算与选择不变量

程序首先计算 `budget_valid = budget >= reserved_emit`，再计算无符号 wrapping 差值。只有 `budget_valid` 为真且 `cost[i] <= remainder` 时才允许动作进入比较。因此，reserve 大于 budget 时的 wrapping 值不会使任何动作可行，也不需要计算可能溢出的 `cost + reserve`。

开始时最优候选是 STOP。每处理一个动作，仅在其可行且分数严格大于当前最优值时更新。由此逐步保持两个不变量：当前分数是 STOP 与已处理可行动作的最大分数；当前索引是其中按 STOP、0、1、2、3 排序的第一个。处理四个动作后即得到所需结果。这里给出的是源级算法论证，实际机器字节的全域语义精化未获独立证明。

## 已完成验证

冻结工作负载包含 15 个非空可行性掩码，每个掩码穷举五个 Q 分数的全部 32 种二值组合，共 480 例；另有 32 个边界和固定种子输入，包括无可行动作、零成本、reserve 边界、u64 最大值、加法可能溢出情形、i64 最小/最大分数与平分情形。独立 Python oracle 使用任意精度加法与候选排序，不复用 HIA 的顺序更新实现。

真实工具链完成：

1. Core admission。
2. canonical `hia-direct` shared emission；未使用 LLVM codegen 或外部 assembler，使用了 linker。
3. 对原始 native artifact 的 encoding check。
4. 512 个冻结输入的 native evaluation；工作负载完整、执行终止已确认。
5. 在另一 Linux x86_64 Python 进程中加载相同哈希的原始 shared image，512 例复验零差异。

evaluation 将同一个 image 同时作为 baseline 和 candidate，故预期结果是 `unchanged`。这是行为核验，不提供加速收益或优于其他实现的证据。Core admission 与 encoding check 的 `proved` 仅限各自安装检查器的规定域；它们不是全语言可靠性证明。该 11 参数、含 signed i64 比较的核不在部署版“至多六参数 unsigned acyclic scalar”独立 native refinement 域内。

部署版 profile 为 `direct-linux-x86_64.v1`，`self_hosted=false`。本次验证没有使用浮点、tensor 或 GPU 算子，也没有执行任何 native adoption。

## 复验

在此目录运行：

```bash
python -B -m unittest -v test_reference.py
python -B check_native.py
```

`check_native.py` 在加载前校验 shared image 的 SHA-256，然后对照冻结的预期输出。它只打印结果，不覆盖原始回执。`reference.py` 可重新生成同一工作负载、objective 与 cost policy。

`../validate_hia_bridge.py` 提供“完整 continuation value → Q32 → 此 native 核”的有限模型桥接验证；它的统计结果由上层控制实验报告保存，不能与这里独立的 512 输入计数相加来宣称随机样本量。

重新通过 live HIA 构建时，先使用部署环境的 manifest 发现并锁定 profiles；依次 retain 四项输入、冻结 context、import source、verify Core、emit shared、verify encoding、evaluate。不要把历史 profile 哈希或历史回执当作另一个部署环境的执行授权。

## 固定字节标识

- HIA 源码 SHA-256：`28f7a4ae24b881bd796589f1450a72bbb851aa21ff1bab96f1d5c44b3db6cae8`
- canonical Core SHA-256：`3cffcc659fd7b133dc1458292c7b811ba5302be94c7a70bb25bea8d76979c8e0`
- 工作负载 SHA-256：`8e69f0acc9fdb859cab833f422b29c9558e7192d4e6d827d8b30c60ce4d0e417`
- native image SHA-256：`da0d699f7f4bd631939c30377a4fcdcdda09a09d9d6b7aaa594d618e5feb771a`，13,720 字节
- 原始 evaluation receipt SHA-256：`264f05cd4b5f22ee9c5bcc6b590e67ba4c6b3f18953282f82cf0c6f3c7111648`

其余安装、build、verification 和 measurements 标识见 `native_receipt.json`。完整运行观测保留在原始执行存档；此目录刻意只保留复验所需代码、数值与精简技术证据。

