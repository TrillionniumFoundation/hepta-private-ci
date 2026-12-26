# 复现与使用

从本研究目录运行。保留归档版，用干净副本重训。部分程序把结果写回同名 JSON。CPU 测量在 Linux、CPython 3.12.16 上使用 [requirements.txt](requirements.txt) 内的版本，默认 FP64。数值和计时随底层数学库、调度、硬件和编译器而变。固定 BLAS 线程数，避免把多线程开销计入模型差异。检查代码使用断言，运行时保留 Python 断言。

## 离线核对及推理

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -r requirements.txt
python3 check_delivery.py
python3 -c 'from sklearn.datasets import load_digits; import numpy as np; np.save("../examples.npy", load_digits().images[-4:])'
python3 inference.py digits ../examples.npy --method bp
python3 inference.py digits ../examples.npy --method direct
```

[检查程序](check_delivery.py)由清单重建 Git 树，匹配流式扫描摘要，从 100 份记录重新计算主表及配对区间，复算 HIA 标量输出、GPU 源码与回收文件散列、测试指标及单元测试。无需 CUDA 即可检查归档结果。指定音频路径后还会复核两个语音模型。模型用的数据结构由[加载入口](inference.py)定义。每例 Digits 为原始 $8\times8$ 灰度数组，AudioMNIST 为原方案的 $6\times16$ 帧特征，允许在首轴添加批量。调用前保留原始特征尺度。内部用训练统计量标准化。音频输入不接受原始波形。默认使用种子 13 的 BP 权重。直接权重来自 [active_edit.json](active_edit.json) 的固定数字数组。命令行返回类别、softmax 值及消息维度，Python 函数 classify 返回 logits 和逐帧连续边界坐标。

## 取回固定输入

```sh
python3 prepare_inputs.py --prior ../prior_tmp
python3 prepare_inputs.py --prior ../prior_tmp --local
python3 check_delivery.py --audio ../audio
```

[输入准备](prepare_inputs.py)默认优先读取 Git 对象。若基线研究分支的对象不在本地，会按固定提交从 GitHub 取相应文件。也可指定本地克隆路径 --repo。程序逐项核对 SHA-256，遇到已有不匹配输入立刻停止。--local 只检查已存在的文件。原始音频不随研究分支分发。验证和推理无需重新执行云任务。

## 推导、区间证明与历史模型

```sh
python3 hx_reference.py
python3 hx_dynamics.py
python3 hx_crossing.py
python3 hx_sampled.py --compare
python3 cascade.py
python3 moving.py
python3 feedback.py
python3 wedge.py
python3 indexed.py
python3 contact_check.py
python3 contact_reach.py
python3 long_dynamics.py --audio ../audio
python3 retention.py --audio ../audio
python3 metric_gate.py --audio ../audio
python3 qvi_replay.py --fixtures ../prior_tmp --out ../replay.json
python3 old_flow_bounds.py --upstream ../prior_tmp --out ../bounds.json
python3 old_flow.py --upstream ../prior_tmp --audio ../audio --out ../old.json
```

[清单程序](manifest.py)重建树对象使用已存的模式、名称和对象 ID。若本地克隆包含基线提交，可在本目录执行 `python3 audit_tree.py ../.. > ../rescan.json` 重新读取文件内容和检索主题。完整输出比归档摘要多逐主题路径。分支名和 HEAD 记录描述采集时的远端状态。

## 重训与补充对照

```sh
python3 experiment.py audio --checkpoints ../ckpts
python3 experiment.py digits --checkpoints ../ckpts
python3 summarize.py
python3 stack.py
python3 wedge_train.py
python3 contact_train.py
python3 contact_train.py --strong
python3 trajectory_edit.py
python3 crossing_edit.py
python3 paired.py
python3 active_edit.py
python3 active_time.py
python3 direct_readout.py
python3 lossless.py
python3 address.py
```

前两条共生成 100 组记录。聚合程序在存在 results 子目录时要求全部记录齐备。主实验的模型种子和选模规则见[对照方案](PROTOCOL.md)。独立训练的直接解、长期分析、核读出及多层实验均为补充探索。若不同线性代数库导致极小舍入差，重训后可单独比较 logits、类别及下穿轨迹。归档散列用于核对原始工件。不会要求新机器的运行时间或重新打包的 NPZ 文件逐字节相同。

- 运行 [CPU 缓存实现和梯度检查](native_cpu/README.md)需要支持 C++17 的编译器。直接计时也调用该实现。
- [Rust 2021 推理](rust_inference/README.md)只用标准库，导出用 NumPy 和 SciPy。[两类权重复核](rust_inference/DIRECT_ZH.md)包含量化复算和直接导出。
- [HIA 定点门及误差分析](HIA_RUNTIME.md)包含原生记录的离线验证和 20 个检查点的量化对照。后者读取前面的 ../ckpts。
- [Colab 实测](GPU_ZH.md)给出打包器和返回散列。每次用独立工作目录运行打包脚本。[传感器实验](HAR_ZH.md)另需 UCI HAR 官方压缩包。CUDA 训练另需带 CUDA 的 PyTorch 和兼容的 NVIDIA 驱动，[融合实现](CUDA.md)还使用 NVRTC。打包器只读当前目录的源代码，将自包含脚本写到标准输出。例如在本目录执行以下命令。

```sh
mkdir -p ../t4_replay
python3 pack_cuda.py > ../t4_replay/run.py
(cd ../t4_replay && python3 run.py)
```

论文方程的直接求值与插值表分开核对。所有 GPU 训练和推理时间均以各文件注明的起止点为准。下载、环境准备、编译、占用等待、实验开发和事后分析属于不同成本。比较时应为实际使用场景选择对应窗口。

## 第二轮的离线核对

在当前目录运行下列命令。基础检查只使用已保存的数值、源文件和哈希。第二个命令另做三个区间证明、三类动态定价复算。确定性 JSON 的逐项比较要求上列锁定版本及一致的浮点环境。云端计时、Rust 构建及模型训练在此只核对归档，独立重训见各实验目录。

~~~bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B check_round2.py
python3 -B check_round2.py --proofs
~~~

- [GPU 记录](cloud_runs.json)列出脚本打包指令、提交前和取回后的 SHA-256。请在各个结果所在目录运行打包器并重定向至单独的脚本。每份脚本需要独立的 CUDA 进程和输出路径。脚本在工作目录生成 result.json。不要将复跑的计时直接覆盖已存记录。
- [Rust 对照](rust_debt/README.md)在修正精确参考的静息常数以前运行。当时的 [arc.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f6fa489f5bdd598b6d3932bd41a358a8aac544f/research/hcsn_hx_wire_20261214/debt_put/arc.py)可按固定提交提取。离线检查在内存中还原其字节核对哈希。两端训练均使用插值，改动只涉及测试时的直接解析参考。[静息点校准](debt_put/README.md)记录了重新训练后的比较。
- 全量输入重跑见各目录。涉及网络下载的真实文本、图像、视频和电流不纳入本包。图文和音视频的使用范围受上游条款限制。固定的 55,680 个测试字符、音频说话人和手写序列已在多轮探索中重复评估。追加配置需要在独立材料上确认。
