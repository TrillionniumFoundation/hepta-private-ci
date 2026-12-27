# 本地开放权重实验的重放入口

[模型与文件版本](open_weights.json)分别固定模型摘要、分词文件和配置。[版本说明](OPEN_TEACHER_PLAN.md)提供下载入口。只把列明的公开文件放入两个独立目录，命令中的 MODELS 下分别为 s 和 q。运行前对完整 safetensors 文件逐字节校验。示例从不执行模型仓库里的程序。此处使用单台具备 NVIDIA CUDA 的设备，原始权重以 BF16 存放，前向算术为 float32，数值参考和多数拟合为 float64。模型与激活不随报告发布。

## 环境

固定的 Python 3.12.3、NumPy 2.3.5、tokenizers 0.22.2、Jinja2 3.1.6、openai-agents 0.30.0、openai 3.76.1。NEIGHBOR 是 [SDK 接口](SDK_STUDENT.md)列出的固定 15 个外部文件组成的本地目录。使用隔离依赖目录或环境，不配置云端模型、API 密钥或导出器。整个推理过程仅访问本地模拟工具。权重验证、CPU 参考、CUDA 引擎与 SDK 均须能正常工作才评估。

~~~sh
set -eu
umask 077
export OPENAI_AGENTS_DISABLE_TRACING=1
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
mkdir "$run"
lib="$run/engine.so"
nvcc -ccbin g++-12 -std=c++17 -O2 -arch=sm_89 -shared -Xcompiler -fPIC -x cu open_engine.c -lcublas -o "$lib"
python3 -B open_probe.py "$lib"
python3 -B open_smoke.py | cmp - open_smoke.json
for k in s q
do
  python3 -B open_source.py templates "$MODELS/$k" "$k"
  python3 -B open_teacher.py "$MODELS/$k" "$k" "$lib" "$run/out_$k"
  python3 -B open_position_check.py "$k" "$MODELS/$k" "$run/out_$k" "$lib"
done
python3 -B open_school.py "$run/out_s" "$run/out_q" "$run/students"
python3 -B -m unittest test_open test_open_rotate test_open_school test_open_sparse
~~~

run 为此前未创建的绝对路径。上例在含固定依赖的环境执行。原实验用系统 Python 加 -S 和隔离的 PYTHONPATH。首次运行输出包含本地动作序列与首次决策前的隐藏行，不将它们提交。计时字段无法逐字节比较。不同 GPU 或数学库可能引起小的数值差异，应重新核对动作与验收，不能沿用原运行的摘要。

可在保留原始输出的情况下执行 [映射诊断](OPEN_POSITION_PLAN.md)。该实验保存方法特定的 SDK 统计，不改原始接收表。四机执行时可由下列步骤导出两种条件各 64 对的验收掩码。只有合格示范才写入工具位。未包括教师整段分数、隐藏向量和原始日志。

~~~sh
for k in s q
do
  python3 -B open_rotate.py "$k" "$MODELS/$k" "$run/out_$k" "$lib"
done
python3 -B four_input.py "$run/openframes" "$run/out_s" "$run/out_q"
~~~

这里只对可交换的独立工具集合计分。普通助手轨迹可能有顺序依赖、并发回调、参数来源和权限边界。不能把该执行器的成功判定直接用作这类请求的验收。
