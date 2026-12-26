# MSP 官方 protected_ridge 原语的有限复现

## 已完成的结果

本目录复现了 Model-Space Programming 官方 `protected_ridge.py` 的原始 812 字节实现。源固定到 `dengzhe-hou/Model-Space-Programming@9ed2aebf8a03c66efb418c1c19b5c4c096947ce6`；没有修改其 SVD、岭参数或求解步骤。实验先冻结 6 类、8 次函数调用和数值容差，再在 pocket4 的现有 Torch CPU 环境执行一次。8 次调用全部完成，89 条执行条件通过，进程退出码为 0。

这是局部线性原语和边界条件的复现。没有运行 MSP-Bench 的 23 个任务，没有使用 Hepta checkpoint、交易数据或任何 holdout，也没有调用 GPT 生成编辑程序。论文整套 Agent 的成功率不能据此视为独立复现。

| 固定合成情形 | 保留的数值 rank | 编辑前残差 MSE | 编辑后残差 MSE | 独立 Fraction 解最大绝对差 |
|---|---:|---:|---:|---:|
| 两个受保护方向 | 2 | 3.1666666667 | 1.9301192495 | 5.7675e-14 |
| 同一问题、无保护 | 0 | 3.1666666667 | 0.7081999161 | 6.5536e-15 |
| 同一问题、全保护 | 4 | 3.1666666667 | 3.1666666667 | 0 |
| 零特征、非零残差 | 0 | 4.6666666667 | 4.6666666667 | 0 |
| `diag(1, 2^-56)` 的保护矩阵 | 1 | 0.5 | 4.9014802470e-5 | 8.5898e-18 |
| 将同一精确实数行空间重标度为 `I2` | 2 | 0.5 | 0.5 | 0 |
| 相同特征、相反目标 | 1 | 1 | 1 | 0 |
| 增加显式可区分的特征通道 | 1 | 1 | 9.8029604941e-5 | 8.5898e-18 |

上述 MSE 是预先公开的微型矩阵残差，不是新测试集上的模型质量。第一行的原始保护点最大绝对漂移为 `1.9924339955679216e-13`，小于预定 `1e-11` 容差；它不是逐位零漂移。最大受约束驻点残差为 `8.43769498715119e-15`。

## 原算法与独立对照

官方函数将目标特征 `X` 投影到受保护特征矩阵 `P` 的**数值**零空间，再解带岭项的线性残差回归。它使用 CPU float64，SVD 截断阈值为 `eps64 * max(P.shape) * max(singular)`。岭系数来自**投影前**特征的均方：`max(.01 * mean(X**2), eps64)`。

我们另用预先给定的有理数基 `U` 表示允许更新 `Delta = U B`，以 Python `Fraction` 高斯消元独立求解：

\[
\left((XU)^T(XU)/n + \lambda U^TU\right)B=(XU)^TR/n.
\]

这个 oracle 不使用 Torch 的线性求解器。`lambda` 采用官方计算得到的同一个 binary64 数值的精确有理数表示，因此不会把理想的 `1/100` 与实现里的浮点系数混为一谈。比较仍有明确数值容差；这不是向外舍入的端到端浮点证书。

源函数主动 detach 三个输入；实验在启用 autograd、输入需要梯度的条件下调用它，验证返回值没有梯度图、输入没有被修改、梯度槽保持空。无 backward、optimizer step、模型 forward 或生成 API 调用。

## 保护合同的边界

精确实数命题要求更新正交于完整的受保护行空间。实现则按相对 SVD 阈值保留方向。两者必须区分。

预注册的例子令 `P = diag(1, 2^-56)`。它在精确实数中满秩，行空间是整个二维空间；实现舍弃第二个小奇异方向，允许第二坐标更新 `0.9900990099009901`。**给定原始保护矩阵上的漂移仍然很小**：`max(abs(P @ Delta)) = 1.3740383968133125e-17`。但行空间中的单位向量 `e2` 的漂移为 `0.9900990099009901`。把保护矩阵重标度成 `I2` 后，它表示同一精确实数行空间，函数保留两个方向并返回零更新。

因此本例显示的是“完整 exact-span 合同”和“相对 SVD 截断后的数值子空间合同”的差别，不能描述成原始保护样本的平均误差很大。也没有证明真实模型必然出现同样的条件数。部署保护门必须明确尺度、数值秩、允许误差和所保护的输入集合，另行检验新状态上的保持性。

## 架构可表示性边界

当两个状态都被表示为同一个特征 `phi(x) = [1]`，而目标是 `-1` 与 `+1`，任何仅依赖该固定表示的确定性输出都只能给出同一个数 `c`。两点均方误差为 `c^2 + 1 >= 1`。这是固定表示下的实数可表示性障碍，既不能靠本原语，也不能靠对该固定表示后的任意权重训练消除。

预注册的扩展使用 `psi(x) = [1, x]`，并保护 `x=0` 的普通状态。原函数解得第二通道系数 `0.9900990099009901`，两个预定点的符号均正确。这里显式增加了观测信息；不能把它称作原架构中的纯权重修复，也不能把两点结果外推成模型能力提升。

对 Hepta 的意义是条件性的：若错误来自已有可观测特征上的读出映射，受保护闭式解值得与现有训练基线对比；若状态编码已经合并了必须区别的 First-Passage/Reset、Call/Put 或 Belief 情形，则需先恢复可区分信息。本实验没有定位这些真实缺陷，也没有验证 Continuation Q 或 NDU 全局收益。

## 执行身份与成本

| 项目 | 实际记录 |
|---|---|
| H 主机 / job | `pocket4` / `1a282baf7f1-774e-aa8` |
| 固定 key | `wsp-r22-msp-protected-ridge-9ed2aebf-ef7f2d66edc9-v1` |
| H request digest | `a42361f65e5fe0e6a8d77ee17013d39f909a62286b110c5d0c485215abe1ae7b` |
| RESULT | 24,400 B；`ca1dbdd64c8f8e2e3099486f3fbb85f4e74879eb073e53b22c0ce31eb13908b3` |
| CONTRACT | `dffccded2a8a9cfbaf57ffda2dfe27aacd9736b6c7820a3e99243a28abfffcc4` |
| LOCK | `26bd2ad0e813efa92f55f780c99bc4d999bfcd6c856415adc84fadad7c3cae11` |
| 官方模块 SHA256 | `05343fe260aee58a6ae7211c8f2b7f9fc741d64cb849e88fca1006f450764cc0` |
| Python / Torch | 3.14.4 / 2.13.0+rocm7.14.0 |
| CPU | AMD Ryzen AI 9 HX 370；Torch intra-op 与 inter-op 均为 1 |
| 请求资源限制 | CPUQuota 50%；MemoryMax 2 GiB；nice 19；H 超时 120 秒 |
| 运行器内部耗时 | wall `2.607691280776635` s；process CPU `1.244332267` s |
| 进程 max RSS | `648740` KiB（包含 Torch 导入） |
| 模型生成 API / 训练 | 实验内均为 0；研究编排成本未计量 |

最初一次 hardware 只读请求出现 SSH connection closed；随后只读重试成功。正式实验只启动一次，状态为 `succeeded`、`output_complete=true`、`output_durable=true`，没有自动重跑或超时。资源值按请求记录，未额外查询 systemd 实际 cgroup 属性。运行器导入前实测可用内存 `7442198528` B。

原始 stderr 是 110 字节的 rocSHMEM `Could not open libnuma` 提示，完整 ANSI 字节保留在 [recovered/process.stderr](recovered/process.stderr)。该提示没有被隐藏或通过修改共享环境消除；所有张量和结果均显式在 CPU，实验仍成功退出。它不是 GPU 训练的证据。

## 文件与验证

- [CONTRACT.json](CONTRACT.json)、[LOCK.json](LOCK.json)：先于执行冻结的有限实验和文件身份。
- [INPUT_MANIFEST.json](INPUT_MANIFEST.json)、[evaluation_request.json](evaluation_request.json)、[bootstrap.py](bootstrap.py)、[stdin_payload.json](stdin_payload.json)：完整唯一请求。任务目录 create-exclusive；原身份未知时只允许调和，禁止清目录或换 key 重做。
- [recovered/RESULT.json](recovered/RESULT.json)：实际逐例输出、oracle、误差、89 条检查、成本和边界。
- [evidence/process_start_1.json](evidence/process_start_1.json)、[evidence/process_status_1.json](evidence/process_status_1.json)、[evidence/process_read_1.json](evidence/process_read_1.json)：原始 H 回执。
- [verify_retained_result.py](verify_retained_result.py)：仅验证已保留的哈希、日志、调用预算和源身份，不导入 Torch，不重跑原语。
- [DATA_REPRODUCIBILITY.md](DATA_REPRODUCIBILITY.md)：官方原任务的重建入口与当前具体缺口。
- [MANIFEST.json](MANIFEST.json)：父代理应按此清单发布；未列出的硬件完整快照仅保留在本地证据与 store，避免发布无关设备标识。

## 一手来源

1. [Model-Space Programming 论文](https://arxiv.org/abs/2612.20369)。论文的整套结果是作者报告，本目录没有复现其 23-task benchmark。
2. [固定提交的官方原语](https://github.com/dengzhe-hou/Model-Space-Programming/blob/9ed2aebf8a03c66efb418c1c19b5c4c096947ce6/baselines/fwsp/native/protected_ridge.py)。本地保留其 MIT 许可和未改源。
3. [固定提交的 README](https://github.com/dengzhe-hou/Model-Space-Programming/blob/9ed2aebf8a03c66efb418c1c19b5c4c096947ce6/README.md) 与 [STATUS](https://github.com/dengzhe-hou/Model-Space-Programming/blob/9ed2aebf8a03c66efb418c1c19b5c4c096947ce6/STATUS.md)。它们明确列出数据暴露、可移植性和未发布组件。
