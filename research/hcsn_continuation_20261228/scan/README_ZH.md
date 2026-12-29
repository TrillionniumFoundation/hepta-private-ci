# 事件 HCSN 的线性工作量扫描：首轮实现

本阶段在 `a09f6a410113eea200c5d4651d1c61d8dc7e0fea` 的两状态事件骨干上，新增递归成对前缀计算及完整序列伴随。旧算法、旧模型和冻结回执保持各自身份。代码在 `tools/hcsn/linear_work_scan_20261228/`。

## 已完成

本地 Python 3.12 / Torch 2.16 CPU 首轮 **80 项检查通过**：两种精度、六种长度/形状、非连续输入布局、所有五个系数和两个初态的梯度、实际 Call/Put/Hit 系数链、独立方向有限差分、三层网络全部输入及参数梯度、分段续算，以及仅一个输出参与损失的情形。完整数组在 [outputs.npz](results/local_v1/outputs.npz)，检查和执行来源在 [QUALIFICATION.json](results/local_v1/QUALIFICATION.json)。这是一组有限数值资格。

算法按经典 work-efficient prefix 方式构造，单批次/坐标的组合数满足 `C(n)=n-1+C(floor(n/2))<2n`。完整证明、系数偏导和模型适用条件见 [THEORY.md](THEORY.md)。反向计算包含所有后续损失的影响，仍属于 BP/BPTT；不是局部一步梯度，也不是无梯度权重编辑。手写伴随只支持一阶导数。

独立静态审阅核对了伴随的移位、逆序及坐标互换、奇数尾部和 `T=1`；未发现阻断后续 GPU 资格的问题。实际 GPU 速度、内存及完整模型训练成本分别由后续执行判断。

## 费用和数值口径

[CPU 开发 smoke](results/cpu_development_smoke/BENCHMARK.json) 仅一组形状、一次正式样本，用来核验计时器和保留路径。它没有统计代表性，不作为 GPU 或一般训练速度结论。正式协议是 [PROTOCOL.json](PROTOCOL.json)，执行预算补充是 [BENCHMARK_LIMITS.json](BENCHMARK_LIMITS.json)。

计时分别保留前向、前向加反向、预热及全部样本；共同输入和共同参考在计时区间之外准备。字段 `cuda_peak_allocated_bytes_above_inputs` 的准确含义是**相对计时开始时所有常驻张量的新增分配峰值**，其中包括共同参考，而不只是输入。它不包含其他桌面应用显存，也不是全模型总峰值。

第一轮资格所用 protocol 原始字节保持不变。资源预算补充在正式 benchmark 开始前独立保存。后来新增的 benchmark 源文件不被追溯算入首轮资格的源集合；首轮明确列出的每个文件仍可按原摘要核对。

浮点重结合允许容差内差异，不能视为原 sequential profile 的逐位等价替代；checkpoint、会话状态、设备、精度和扫描身份必须共同绑定。这项实现限定于同层速率不依赖旧状态的 triangular renewal 子类，不覆盖 moving-implicit 三状态模型。

## 复现

在仓库根目录使用新的输出路径：

```bash
python -m tools.hcsn.linear_work_scan_20261228.qualify --output /absolute/new/qualification --device cpu
python -m tools.hcsn.linear_work_scan_20261228.qualify --output /absolute/new/gpu_qualification --device cuda
python -m tools.hcsn.linear_work_scan_20261228.benchmark --output /absolute/new/benchmark --device cuda
```

GPU 资格通过后才执行正式计时；失败和达到预算的比较臂全部保留。核心字段不改变金融论文的数学含义，也不会自动提供语义表示、全模态能力、全局 NDU 或完整 HIA 执行。
