# HIA 在免反传写入中的实际角色

[十类增量实验](MOMENTS.md) · [HIA 源码](moment_pair.hepta) · [内存访问](moment_bridge.c) · [桥和独立核对](hia_moments.py) · [类增量实验](quantized_write.py)

**HIA 已经能参与直接写隐藏层之前的数据处理。** 两套 55,000 张训练图分别拆成六块，利用原生 HIA 乘加计算各自的 Gram 上三角与标签交叉项。按类别先合并与按反序合并，结果逐字节相同。全部整数再用独立的 FP64 矩阵乘法复核。特征提取、参数求解、模型构造与推理由 PyTorch 和融合样条核完成。未把完整训练或推理交给 HIA。

## 容量和合并顺序

将固定局部描述符中每个 $v\in[0,1]$ 编码为最接近的整数 $q=\operatorname{round}(255v)$，截距和标签取 255 表示一。每个标量积是非负整数，至多 65,025。每份记录最多 65,535 个样本，单个累积量最多为 $65{,}535\times65{,}025=4{,}261{,}413{,}375<2^{32}-1$。用 32 位无符号整数保存。除以 65,025 即为量化输入的精确矩再按浮点舍入。输入有 513 个增广列，记录含 136,971 个数，共 547,884 字节。

指令 `moment_pair(a,b,m)` 将 $a,b$ 各自拆成两个无符号 32 位数。对每个位置独立计算 $a_i+mb_i$。令 $m$ 为某一输入字节可更新该行的两项，令 $m=1$ 可合并两份记录。实际乘法前先将 $m$ 与 255 按位与，故即使输入不合法，检查前的每项仍小于 $2^{40}$。超出范围时返回低位全一、高位零的错误值。仅当两项均通过上界检查时才合并为一个 64 位返回字。C 桥负责遍历和打包，跳过乘数零的行。Python 层检查截距、类别总量和样本总数，拒绝超过容量的合并。

在相同编码、互不重复的批次、总样本不超过上限时，任何局部和都不大于最终和，全程均无跨位进位。结合律与交换律遂由非负整数加法给出。它只解决加总次序，不识别重复样本，也不保护输入隐私。独立矩阵乘法的实数结果在该范围内由 FP64 精确表示，所有部分和也是如此。

## 实测

[宿主检查](hia_moments.json)包含 30,420 个双位置输入，覆盖乘数越界和输出上限。另以 83、531、65,535 行分别核对全部矩，最后一份使用全 255 输入，再合并一个非空块被拒绝。固定版本的 [Hepta](https://github.com/TrillionniumFoundation/Hepta/tree/62649f3b05e84ef1309837de52958ca6df8fb923) 生成 1,808 字节的 Linux x86-64 对象，SHA-256 为 `405f54e027cf0b9a261899453ffd7caba05f16807399fc3aea996ba6cc31fb4a`。另一台 HeptaRuntime 主机独立检查对象摘要，链接并复测后在真实数据上运行。仓内保留源码和必要的摘要。

| 测试正确率 | 未量化 | 训练描述符量化 | 训练和查询描述符量化 |
|---|---:|---:|---:|
| [MNIST](quantized_digits.json) | 96.460% | 96.460% | 96.470% |
| [Fashion-MNIST](quantized_fashion.json) | 86.290% | 86.260% | 86.256% |

仅量化训练输入时，数字的五个种子逐条预测指纹均不变，服饰的五个种子均改变。量化训练和查询输入时，两组的预测指纹均改变。对未量化的原始矩，量化后的 Gram 与交叉矩相对误差在数字为 .0000959 和 .0000836，在服饰为 .000439 和 .000341。它们不是整数运算误差。

单线程进程 CPU 秒，数字与服饰分别如下。两组生成六个分块记录共用 16.018 和 26.420 秒，相同分块按旧类三块、新类三块、最后再合并的五次加总共用 .00382 和 .00470 秒。已量化数值的独立 FP64 矩阵乘法和数组构造用 1.051 和 1.259 秒。计时没有包含描述符准备和写入网络的后续分解。标量原生调用和桥接成本较高，当前适合做可复算的低容量加总。

## 如何调用

按[复算页](REPRODUCE.md)设置包含完整 Hepta 工作树的 `PYTHONPATH`。`encode` 接受 CPU 上字节张量，形状为样本数 × 8 × 输入维数，输入维数至多 64。标签为长整型 0 至 9。`restore` 和 `merge` 的参数 `d` 等于 8 倍输入维数加一，默认 513。对两块输入的最小例子如下。

```python
import torch
from hia_moments import build, encode, merge, restore
from incremental import IncrementalBoundary

torch.set_num_threads(1)
torch.manual_seed(514)
lib = build()
x = torch.randint(256, (160, 8, 12), dtype=torch.uint8)
y = torch.arange(160) % 10
a, b = [encode(lib, x[t], y[t]) for t in (y < 5, y >= 5)]
record = restore(merge(lib, a, b, d=97), d=97)
model = IncrementalBoundary.from_moments(record)
query = torch.randint(256, (2, 8, 12), dtype=torch.uint8)
print(model(query.float() / 255).shape)
```

仅核对存档使用第一行。其他命令需要固定 HIA 汇编器、C 和 C++17 工具链。外部实验默认按原摘要加载公开图像。

```bash
python check_quantized.py
python hia_moments.py
python check_incremental.py --hia
for name in digits fashion
do
    python moment_package.py "$name" "$out/moment_$name.py"
    python quantized_write.py "$out/moment_$name.py" > "$out/quantized_$name.json"
done
```
