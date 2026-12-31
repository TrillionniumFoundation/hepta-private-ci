# 原生 HIA Q24 moving-implicit HCSN phase

本次进一步实现并实际运行了完整的、**有明确数值域的单个 HCSN phase step**。边界松弛、真实 Call/Risk 表格查询、32 次隐式二分、recovery 更新，以及 x/v/b/margin/Call/Risk 输出，全部位于 HIA Core v9 生成的原生机器代码内。Python 负责输入量化、域检查、缓冲区和 FFI；数值路径不调用 Python 场 oracle，也不在失败时回退。

这是新的可选定点 profile。原有浮点 `MovingImplicit`、默认 foundation model、之前的 Q24 插值算子及其证据均未修改。没有执行 HIA adopt/rollback 或改变 runtime slot。

## 1. 实现范围与接口

HIA 函数签名为：

```text
phase_step(table: readbuf, state: mutbuf, drive: i64, target: i64) -> u32
```

所有 state/control 字段采用 Q24。`target` 是已经预处理的**物理边界**，不是 logit。调用端可显式调用 `target_from_logit()`；sigmoid 不在原生 phase 内。

`state` 是 64 字节、8 个 little-endian 64-bit words：

| 顺序 | 字段 | 单位 |
| --- | --- | --- |
| 0–2 | x、v、b | signed Q24 |
| 3 | x-b margin | signed Q24 |
| 4–5 | Call、Risk | 非负 Q24 |
| 6 | 定点 table 方程残差 | signed Q24 |
| 7 | 实际迭代次数 | 整数 32 |

函数只把前 3 个 words 作为进入状态，完成全部数值检查后才写入输出。原生返回值为 0；借用缓冲区 ABI 的非零 packed status 会被 Python wrapper 拒绝。

源码生成器与显式 HIA Core 位于 `tools/hcsn/foundation_20261227/hia_phase/`；运行入口为 `hia_phase_operator.py`。运行入口只依赖 Python 标准库，没有导入原始场或求解器。真实场采样发生在生成阶段，执行阶段读取身份固定的表格。

## 2. 物理方程与定点 profile

保留原始 moving-implicit 结构，使用 `risk_weight=1`、`restoring=1`、`h=0.1`：

\[
b^+=b+\alpha(t-b),\quad
r=x+h u-\frac{h v}{1+h\epsilon\gamma},
\]

\[
d x^++h\{C(x^+,b^+)+P(x^+,b^+)\}=r,\quad
v^+=\frac{v+h\epsilon x^+}{1+h\epsilon\gamma}.
\]

其中 `d=1+h*kappa+h*h*epsilon/(1+h*epsilon*gamma)`、`alpha=1-exp(-2*h)`。系数按最近 Q24 值固定，signed integer division 向 0 截断。完整整数系数和物理源配置在 `profile.json` 中。

Call/Risk 表格来自实际 `AnalyticHCSNBank` 的解析场，包含 reset/refractory 修正；没有添加 hard-reset phase 事件。两个表格坐标为物理边界 b 和归一化位置 `(x-b)/(H-b)`；位置按原模型在 contact/upper 外部的规则截断。每次二分的双线性插值都使用原生整数运算和实际 table loads。

### 数值域

- `Q=2**24`；输入 x/v 的原生检查范围为 `[-32,32]`，drive 为 `[-8,8]`。
- b 与物理 target 的整数范围为 `[-14163040,-4687381]`，严格位于原浮点边界 box 内。
- Python wrapper 另检查保守的下一步空间条件：整数 words 满足 `abs(x)+ceil(abs(v)/8)+ceil(abs(drive)/8)+Q <= 32*Q`。这是一项域检查，不计算场或隐式解；用于避免明知可能越出状态 box 的输入进入原生 abort 路径。
- 表格为 `129 × 15 × 2` 个 u64 Q24 entries，共 **30,960 字节**。
- 求根固定执行 **32 次**，保留定点方程残差；内核对超过 32 个 Q24 单位的残差触发 checked trap。

该 profile 不接受所有可能的参数、状态或控制。原生 checked trap 的语义是 abort；非法输入在服务测试中通过独立受控进程观察，正常 Python 接口在 FFI 前进行域与身份检查。它不能作为通用非致命异常接口使用。

### 表格分辨率的来由

部署中的 artifact profile 允许 65,536 个字符的 inline UTF-8 输入；更大的 path capture 需要管理员配置根目录。首次更大 workload 的两次拒绝被保留在 `AUTHORING_ATTEMPTS.json`，未解释为执行成功。这个独立 profile 选用 129×15 表格，使完整真实 table 的 hex snapshot 和 empty-table trap 能放入 62,592 字符的冻结 workload。之前的 257×65 插值 profile 保持原样。分辨率造成的误差通过后面的完整轨迹比较单独度量。

## 3. 真实编译与原生执行

| 对象 | SHA-256 |
| --- | --- |
| 输入 HIA Core JSON | `4133b2238ed45caff76675be05219a91d28b67ff1b7a076e7c3ac42bc2f8bde7` |
| canonical Core | `676c0d18b7c0cbf9daa421f8ce049dba207e230730277e85d09463eb4c063905` |
| 原生共享 ELF | `1218de9c90d6e77f49bb8271bd7d6b370ef2e3038f46e2d748a73dbaacc4d3fa` |
| 数值 profile 文件 | `d1809a451326276bef1f91b75a134ed26a7a860e934543219a9e098a8b358855` |
| u64 little-endian table | `ef4f7e4a9d3cd05b1b54a055e498e2afecfbb50ee337133f9a81098e8f3a9541` |

实际 HIA Core 有 3 个 blocks、313 个 operations，包含真实循环。HIA direct backend 输出 **21,912 字节** shared ELF。没有 LLVM、C codegen 或外部汇编器；GNU ld 只用于链接。接口为显式 borrowed-byte pointer/length ABI，唯一导入为 `abort`。

冻结 workload 使用一份完整真实物理表格进行 phase step，并使用 empty-table 输入测试原生 trap。原生与 VM 比较包括**所有输入、输出缓冲区的完整 byte hashes**。服务返回 `planned_workload_complete=true`、`report_complete=true`、`termination_confirmed=true`。baseline 与 candidate 为同一 immutable ELF，结果 `unchanged`；没有计算或声称速度改进。

`core_admission` 与 `encoding_check` 已通过。独立 Safe Core native refinement 不覆盖此处的 borrowed-buffer exports、signed arithmetic、word loads/stores 与一般循环，因此没有全输入机器语义证明。实际执行记录和独立数值比较分别保留；编码身份检查没有被当作数值正确性证明。

## 4. 完整轨迹与独立物理参考

测试连续运行 7 条轨迹，每条 256 步，共 **1,792 次原生 phase 调用**。覆盖零控制、振荡、contact 外部、upper 外部、boundary sweep、离散切换，以及固定种子的独立随机控制。每条轨迹中的浮点 `MovingImplicit` 参考状态独立演化，**不会每步重置为原生状态**。所有控制量首先固定为相同 Q24 值，然后分别进入两个实现。

| 1,792 步中的最大值 | 观察结果 |
| --- | --- |
| x 轨迹偏差 | `8.98232947795119e-4` |
| v 轨迹偏差 | `2.9001421591468013e-4` |
| b 轨迹偏差 | `2.32736541372347e-7` |
| Call 场近似误差 | `4.121952473608026e-4` |
| Risk 场近似误差 | `4.955135043276937e-4` |
| 真实物理隐式方程残差 | `4.9658851245748536e-5` |
| 定点 table 方程残差 | 3 个 Q24 单位，即 `1.7881393432617188e-7` |

物理残差通过独立原始解析场计算，区别于内核对近似表格方程的 residual。完整每步控制、原生 words、独立参考状态及物理残差保存在 `TRAJECTORIES.json`；文件 SHA 为 `2dcd0b55fa8e3f1c6ee1d7616a4b2615bc8391aff4cf3e14d29c3b5663a07753`。

4 项测试全部通过：完整物理轨迹、禁用 Python oracle 时仍然执行原生 step、7 个非法输入在 FFI 前拒绝，以及修改 profile/table 身份时拒绝初始化。测试结束后原始 read-only table 的 SHA 保持不变。详细记录见 `LOCAL_TRAJECTORY_QUALIFICATION.json`。

这些数值属于指定 profile 与有限轨迹，不能代替连续域的统一误差上界或无限时稳定性证明。

## 5. 使用与复验

```python
from tools.hcsn.foundation_20261227.hia_phase_operator import HIAQ24Phase

phase = HIAQ24Phase()
state = phase.initial_state()
target = phase.target_from_logit(0.2)  # 显式调用端预处理
result = phase.step(state, drive=0.5, target_boundary=target)
state = result.state
print(result.to_dict())
```

```sh
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 \
  tools/hcsn/foundation_20261227/test_hia_phase_operator.py \
  --output /tmp/hcsn-phase-requalification.json \
  --trace-output /tmp/hcsn-phase-trajectories.json
```

wrapper 验证固定的 profile/table/ELF 身份，将确切 ELF bytes 复制到私有临时目录并局部加载。原生数值执行本身只需 Linux x86-64 兼容 libc；Python 参考资格测试额外需要原有 NumPy/SciPy 依赖。

## 6. 尚未由本结果关闭的工作

这个结果关闭了一个**有界、近似、单 cell 的 HIA-native moving-implicit phase 路径**。仍需独立处理：更高精度或自适应 table 的统一误差预算、误差对更长轨迹和完整 RSI 决策的影响、批量 state/weight ABI、完整角色 head 与参数存储的 HIA 执行、跨 ISA/GPU 实现，以及真实 Hepta Neuron/Cell 消费链验证。没有声明 0.1B/0.5B/1B 整个模型已变成原生 HIA，也没有 GPU 性能或通用语言能力声明。
