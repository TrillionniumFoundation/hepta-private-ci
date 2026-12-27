# 长间隔实验的独立 CPU 路径

[已登记的 T4 实验](TRACE_GAP_PLAN.md)在 Colab 资源已分配后绑定未确认。原请求保留，尚无 GPU 计算或输出证据。这里另做一次 NumPy 数值验证。沿用同一输入、权重清单、三种判断标准和全部对照，分别报告读出、误差与 HIA 一致性。CPU 无权代替 T4 回执。

[运行器](trace_cpu.py)从保留的检查点核对每个张量，仅保留投影和首层 drive 与 time。相同背景共享干扰投影，每次只处理四个背景。用[独立积分公式](scope_cpu.py)的双精度稳态、双曲正弦与指数形成五个系数，转为 F32 后在全部臂上共享。早期准备与矩阵乘法的舍入可能和原 PyTorch 路径不同，独立路径只验证本身的结果。

按[完整模型协议](SCOPE_PROTOCOL.md)准备 SRC、MODELS。第三个路径需尚不存在。输出 scores.bin、steps.bin 的布局与原实验相同，device.json 记录宿主摘要、版本与每档误差。原判据不动。先发布本补充和程序，后运行。

~~~bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B trace_cpu.py "$SRC" "$MODELS" trace-cpu
python3 -B trace_gap_panel.py trace-cpu/scores.bin
~~~
