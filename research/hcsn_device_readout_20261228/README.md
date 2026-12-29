# 三档物理权重的桌面机 CUDA 前向核验

[约定](FREEZE.md)和[CPU 构造程序](../../tools/hcsn/device_readout_20261228/emit.py)在 [ab63d716](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ab63d7162ac0b2266279e1aa7bd1e3a7f36ccd1a) 固定。**三档全部通过该数值核验。** 设备为一台 NVIDIA GeForce RTX 4060，CUDA 编译器 12.0，cuBLAS 返回 120002。未用 GPU 训练、拟合、搜索权重或决定写入值。

## 测试的版本

1. 在原本机 CPU 上，从交付权重的 manifest 取全部 F32 张量摘要，按完整张量名和摘要排序后聚合。每层已编辑 drive 单独计算聚合摘要，并额外保留首层的数值摘要。每档都检查原始阵列和全部 drive，实际推理使用首层编辑、其余 drive 保持原始的版本。
2. [目标机程序](../../tools/hcsn/device_readout_20261228/device.py)先用 NumPy 1.26.4 重建本档，核对完整基座和所有 drive 的摘要、参数数目、张量和层数。全部匹配后才建立 CUDA 上下文。另一台 CPU 用 NumPy 2.3.5 从物理分片经[交付读取器](../../tools/hcsn/standalone_20261228/hcsn.py)独立前向，和同机重建版本[所有比较值差异为零](cpu.jsonl)。
3. [原生实现](../../tools/hcsn/device_readout_20261228/forward.cu)使用 FP32 严格 cuBLAS 矩阵乘法和单独的偏置、RMS 归一化、双状态更新、门控、残差核。编译参数禁用乘加融合的自主优化，cuBLAS 为 PEDANTIC_MATH，并关闭 TF32。输入准备、DCT 地址合成、选取最大项、最近级译码和误差统计在 CPU。标签与测试集成绩没有进入赋权。
4. 每档取[第三批面板](../hcsn_brier_guard_20261228/reserve/panel.json)前八条流各 16 个历史事件作为第一个通道。其他三个通道、许可、费用是按下标生成的控制条件。另有 733 个单地址第一层读出。这里测试硬件一致性，未把八条流作为新留出实验。

## 最大绝对误差

| 规格与记录 | 基座 F32 张量 | 七头中最大 | 隐藏值 | 末步各层状态 | 词组响应 | 动作变化 | 译码变化 |
|---|---:|---:|---:|---:|---:|---:|---:|
| [0.1B](0.1B.json) | 208 | 6.199e−6 | 9.537e−7 | 5.961e−7 | 2.087e−7 | 0/128 | 0/2,932 |
| [0.5B](0.5B.json) | 256 | 1.073e−5 | 9.537e−7 | 6.557e−7 | 3.726e−7 | 0/128 | 0/2,932 |
| [1B](1B.json) | 320 | 1.193e−5 | 1.193e−6 | 7.153e−7 | 3.279e−7 | 0/128 | 0/2,932 |

三档最大读出差都来自 ACT。[额外一次 0.1B](repeat_0.1B.json)的误差和决定相同。GPU 路径含传输和分配，三档分别约 2.25、3.31、2.69 秒。0.5B 和 1B 存在并发负载，时间未含 CPU 重建与 CUDA 编译。每个矩阵都单独传输，测试仅一次完整批次，不据此排名吞吐量。首层 733 个地址的数值一致性不等于自然语言理解率。

## 复核

从仓库根目录运行。models 指恢复的基座，edits/drive 为补充包原有因子目录。独立生成的单档 Python 文件包含 CPU 公式、原始因子、公开事件位、CUDA 源码和固定摘要。执行前可直接阅读。运行需要 NumPy、nvcc、适用的 NVIDIA GPU 和 cuBLAS 开发文件。每档 CPU 常驻完整权重，GPU 逐矩阵读取。

~~~sh
P=tools.hcsn.device_readout_20261228
S=research/hcsn_brier_guard_20261228/reserve/panel.json
python -B -m "$P.verify_cpu" models edits "$S" 0.1B 0.5B 1B
python -B -m "$P.package" models edits/drive "$S" jobs 0.1B 0.5B 1B
OPENBLAS_NUM_THREADS=2 NVIDIA_TF32_OVERRIDE=0 python -B jobs/0.1B.py
~~~

## 额外 Rust 回归

桌面机另在隔离 Cargo 目录直接编译 [Native24 的三个原文件](../hcsn_native24_mapping_20261228/PROTOCOL.md)中的 Neuron 模块和测试模块，配以同仓 hepta-types 的 digest.rs。首次把模块当作库根时 pub(super) 无法编译，修正外层库的模块声明后，未改三个源文件。[三项原测试全部通过](native24_rust.txt)。[构建脚本](../../tools/hcsn/device_readout_20261228/rust_check.py)以 SHA-256 逐文件核验，使用离线依赖。此项仅测原固定小模型，未给三档连续模型签发 Native24 资格。
