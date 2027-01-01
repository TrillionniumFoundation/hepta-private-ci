# HIA Q24 原生插值算子与真实 HCSN 场的连接

本次已经编写 HIA、通过实际工具编译并执行原生代码。交付范围是 **归一化 Q24 插值子算子**，并提供显式选择的 HCSN Call/Risk 查表接口。HCSN 的超越函数计算、表格初始化、隐式根求解、完整模型调度仍由 Python/NumPy/SciPy 执行。

## 1. 直接编写的 HIA 算子

令 `Q = 2**24`，输入 `a,b,t` 都是 `[0,Q]` 范围内的 `u64` 整数：

```text
y = floor((a * (Q - t) + b * t) / Q)
```

三个 checked subtraction 检查归一化输入上界，随后使用 checked multiplication、addition 和右移得到 Q24 结果。任何超界输入在原生层触发 abort；Python 接口在进入原生代码前拒绝非法输入。对有效输入，分子最大为 `Q**2 = 2**48`，因此无需依靠整数回绕。输出仍在 `[0,Q]` 内，单次结果相对于给定整数输入的精确线性插值向下舍入不足一个 Q24 单位。

HIA 文本与 Core JSON 均通过工具导入，产生同一份 canonical Core：

| 交付物 | SHA-256 |
| --- | --- |
| 原始 Core JSON | `5320c8d41fc9213dd3c26d53f050e09944931425044ec07af6cd3dae7e2a7b04` |
| HIA assembly | `4e3740e8a9a6267c7ba2619bbef57ebaff4b7f31d6c6f58a806626b842d96931` |
| canonical Core | `2036c328ea120f23fdea7e86b47893b45a9aa0728fd176adf11890bcde7cfc6d` |
| emitted object | `2828af2986bb356994fc0787abb764e4cf780371428794e44a698ee4a7aa84d4` |
| linked shared ELF | `1e2641a032a2dab4b0ddd262bcbce80ff1c9c512a15b4213c423792538a12536` |

实际生成的共享库为 13,712 字节、机器代码 `.text` 为 443 字节，导出 `q24_lerp`，唯一未解析导入为 `abort`。HIA direct backend 直接产生 object，GNU ld 仅承担链接；没有使用 LLVM、C codegen 或外部汇编器。完整构建记录见 `BUILD_EVIDENCE.json` 和 `NATIVE_BUILD.json`。可恢复的确切 ELF 字节保存在 `q24_lerp.so.base64`，加载器验证身份后加载到私有临时目录。

## 2. 实际执行的验证范围

`workload.json` 包含 125 个边界组合、64 个固定种子整数样本，以及 7 个超界输入。经 HIA 服务执行同一冻结 workload，正常结果和预期 trap 均被观察；`NATIVE_MEASUREMENTS.json` 原样保留完整的 `native_runs` 和 196 项逐输入 `observations` 字段及测量头信息，摘要见 `NATIVE_SUMMARY.json`。该文件是明确标注的字段投影；服务端完整测量对象的不可变引用也被保留，重复的 `reference_runs` 部分未另复制。原生比较刻意使用相同 baseline/candidate，得到 `unchanged`；这仅用于功能验证，不声称优化收益。

本地环境再次加载完全相同的共享库：189 个有效输入逐项等于独立 Python 整数公式，0 个不匹配。Python wrapper 的 9 个非法输入在进入 native 前被拒绝；篡改 ELF 身份也会拒绝加载。服务端的 7 个原生 trap 测试与 wrapper 拒绝测试是两项不同证据。

本次 `core_admission` 和 `encoding_check` 均通过。`encoding_check` 是对相同实现的完整重新发射、链接和身份检查，不能替代独立语义证明。部署中的独立 Safe Core native refinement profile 不接受本算子所用 checked multiplication/right shift，因此这里没有独立全输入机器语义证明。该限制保留为明确的能力边界。

## 3. 连接真实 Call / reset-corrected Risk

`HIAFieldTable` 从已有 `AnalyticHCSNBank` 采样真实物理场，使用 `257 × 65 × 2` 的 `uint32` 表格，共 133,640 字节。两个坐标为物理边界 `b` 与归一化距离 `(x-b)/(H-b)`。超出 contact/upper 区域采用原始场的坐标截断延拓。这里的 Risk 保留原模型中 reset/refractory 修正后的场，不添加 phase hard reset。

表格节点按最近 Q24 数值量化；字段若超出 `[0,1]` 超过 4 个 float64 epsilon 会拒绝初始化。实测源节点最大上界浮点超出量为 `4.44e-16`，该数值被显式记录。每次查询做 6 次真实 HIA-native 插值，得到两个场的双线性近似。查询时不会悄悄改用解析场。

最终独立种子 `20261228` 的 1,000 个坐标样本包含外部截断区间；原生查表相对解析场：

| 指标 | Call | Risk |
| --- | --- | --- |
| 最大绝对误差 | `1.1145600915041243e-4` | `2.45515775828542e-5` |
| 平均绝对误差 | `3.206837694321198e-6` | `4.625911101039128e-6` |

这是固定表格和有限坐标样本的经验误差，不是整个连续域的误差上界。测试共 4 项、全部通过，见 `LOCAL_QUALIFICATION.json`。它没有更改原有 `HCSNCell`/`AnalyticHCSNBank.step_many` 的动态求解路径，也没有给 0.1B/0.5B/1B 模型附加未经验证的原生性能声明。

## 4. 使用与重跑

在仓库根目录执行：

```sh
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 \
  tools/hcsn/foundation_20261227/test_hia_field_operator.py \
  --output /tmp/hcsn-hia-requalification.json
```

```python
from tools.hcsn.foundation_20261227.hia_field_operator import HIAFieldTable

fields = HIAFieldTable()
call, risk = fields.channels(x=0.1, boundary=-0.5)
print(fields.describe())
```

需要 Linux x86-64、兼容的 libc、NumPy 和原有 HCSN Python 依赖。运行代码从保留的 Base64 字节加载独立局部共享库；不会调用 HIA adopt/rollback，不会更改全局 runtime slot。

## 5. 仍未闭合的完整 HIA 基座任务

完整 HCSN phase 的 HIA 表达和循环、查表误差对隐式根与长时动力学的传播界、批量 field kernel、动态资源上限、GPU/其他 ISA 的独立实现和跨架构一致性，以及真实 Hepta Neuron/Cell 消费端集成，都仍需各自实现与实测。当前子算子为其中一个可复用构件；参数规模、语言能力、foundation 能力与 GPU 性能均不能由这份插值验证推出。
