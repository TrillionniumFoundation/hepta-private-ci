# 复核 TR04-GRAFT-001

## 依赖与身份

使用 [WeightBench 提交 8b6c7179](https://github.com/Aayush-Marasini/WeightBench/tree/8b6c71790a189a5f3482e10f3c270d0d74dd2723/weightbench/tracks/tr04_graft_lib) 的 model.py、graft.py、jobs.py。三个文件按原字节放在同一目录，不要更改行尾。在本目录之外保留原仓与模型。generate.py 对这三个文件逐一校验 SHA-256。种子规则按该提交 [tr04_graft.py](https://github.com/Aayush-Marasini/WeightBench/blob/8b6c71790a189a5f3482e10f3c270d0d74dd2723/weightbench/tracks/tr04_graft.py) 和 [spec.py](https://github.com/Aayush-Marasini/WeightBench/blob/8b6c71790a189a5f3482e10f3c270d0d74dd2723/weightbench/tracks/tr04_go_lib/spec.py) 独立实现。论文、模型文件、测试题和第三方源文件均未在这里再分发。

在当前目录可先跑以下公开回归，仅需 Python 和 NumPy。测试的合成模型独立生成，真实结果一致性检查读取聚合，无法凭聚合还原模型前向。公开 SHA 文件用于身份复核，没有第三方时间戳或预注册服务。

~~~bash
sha256sum --check FREEZE.sha256
OPENBLAS_NUM_THREADS=1 python3 -B -m unittest test_graft
~~~

## 重生成与测量

以下命令在 wb_graft 目录运行。先把环境变量 WB_LIB 指向上述三个上游文件所在目录，WB_MODELS 指向全新目录。生成器独占创建 NPZ，不覆盖已有文件。上游 CPU 训练函数强制单线程，按原版 4,000 步和 3,000 步训练宿主和供体。只有该步需要 PyTorch。实验使用上游原函数、CPU、PyTorch 2.13.0 和 NumPy 2.4.1。不同版本、BLAS 或 CPU 指令集可能使训练轨迹及下游哈希改变。环境原版本见 evidence 里的 generator 聚合。哈希按参数名排序，依次拼接名称和形状的紧凑 JSON 与小端连续 FP32 数组字节。哈希标识张量，不受 ZIP 头时间字段影响。

~~~bash
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -B generate.py "$WB_LIB" "$WB_MODELS" --seeds 0
python3 -B generate.py "$WB_LIB" "$WB_MODELS" --seeds 1 --levels 2
~~~

完整评估使用 Python 3.12.16 和 NumPy 2.3.5。上游的模型和参考代码只在评估端加载。每条命令输出单行 JSON，不落盘原始模型、增量和查询序列。CPU 用时和 NumPy 版本会随机器改变。各个阶段均需核实文件摘要、相同宿主和供体，不可把不同设备生成的模型算作相同权重。主流程和抵消法可独立重放。

~~~bash
for l in 0 1 2
do
  python3 -B run.py "$WB_LIB" "$WB_MODELS" 0 "$l"
  python3 -B run_cancel.py "$WB_LIB" "$WB_MODELS" 0 "$l"
done
python3 -B run.py "$WB_LIB" "$WB_MODELS" 1 2
python3 -B run_cancel.py "$WB_LIB" "$WB_MODELS" 1 2
python3 -B transport.py "$WB_LIB" "$WB_MODELS"
~~~

下面的压力重放读取 evidence 目录中相应的主流程与抵消法记录，核实原增量哈希。若重生成的训练器或 BLAS 导致哈希不一致，原证据上的压力重放会拒绝。若需另做一组重复实验，在单独工作副本将前面两条实验程序的输出分别保存为新 evidence 目录的 seed{种子}_L{级别}.json 和 cancel{种子}_L{级别}.json，保留原件并明确记录新环境。

~~~bash
for program in storage.py recenter.py
do
  for l in 0 1 2
  do
    python3 -B "$program" "$WB_LIB" "$WB_MODELS" 0 "$l"
  done
  python3 -B "$program" "$WB_LIB" "$WB_MODELS" 1 2
done
~~~

## 证据字段

| 文件前缀 | 内容 |
|---|---|
| generator | 原训练日志中的公开种子、框架版本、耗时和张量哈希 |
| seed | 跨模型静态移植、上游参考、强 BP 与消融。每格准确数分母为 10,000 |
| cancel | 在静态接口上消掉旧答案。max_error 衡量相对第十类的九个输出差与供体之间的最大绝对误差 |
| storage | 对整份原始增量进行低精度存储，提升到 FP32 后重放 |
| center | 对照和补偿使用完全相同的矩阵。value_bytes 只统计非零值和两个指数的逻辑字节，不含坐标、压缩头和重建后的 FP32 缓冲 |
| transport | 两宿主、两供体配对。h 为增量来源宿主，d 为供体，外层 results 的位置为接收宿主 |

nonzero 是提交形状上增量的非零数，changed 是按原评估器在 FP32 相加后数值实际发生变化的位置数。norm 和 maximum 分别度量提交增量的 Frobenius 范数和最大绝对值。每次在内存中以 FP32 NPZ 序列化并重读，重建后用父张量恢复全部涉及的块，重算摘要。这里的 rollback 指内存副本恢复，没有部署事务。QA 的 changed 计数相对原宿主预测。fp32 表示额外的全 FP32 NumPy 算术，官方 NumPy 实现本身会升精度。高增益版本的 max_donor_logit_difference_error 是先减去同路由旧分支再除以增益后的误差，不能与 cancel 的总输出误差混为一谈。
