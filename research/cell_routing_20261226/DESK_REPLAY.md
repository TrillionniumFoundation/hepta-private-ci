# 复算分支工具实验

[任务与结果](DESK.md) · [模型环境](THREE_REPLAY.md) · [接入及隔离](OPEN_RUN.md)

## 只使用已保存的记录

在这个目录运行。需要 Python 和 NumPy 2.3.5，全部模型读出只在本机计算。目标所在目录必须新建。测试与重建不需下载模型或运行外部服务。GPU 时间、模型执行与 SDK 回调仅在下一节发生。

~~~sh
set -eu
umask 077
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B desk_panel.py | cmp - desk_catalog.json
python3 -B -m unittest test_desk test_desk_cell test_desk_evidence
python3 -B desk_evidence.py . | cmp - desk_verified.json
for mode in raw center rank
do
  python3 -B desk_trial.py . "$mode" "$work/$mode"
  for name in policies counts
  do
    cmp "$work/$mode/desk_${mode}_${name}.json" "desk_${mode}_${name}.json"
  done
done
~~~

[拟合程序](desk_trial.py)按模型集合与规则分别生成输出。目录中 raw、center、rank 分别表示教师未校准、按类去平均值和按训练卡的中秩变换。表中的编号 1、2、4 分别是 SmolLM2、Qwen3、Qwen2.5，其他数字为按位并，oracle 为完整脚本。学习器从通过的所有行动学习，含停止，脚本全监督仅为对照。表内的 0 至 4 表示 A 到 E。一次性拟合记录含耗时，不逐字节比较。

[独立复核](desk_evidence.py)重新生成每条合格及失败轨迹，重组全部 168 张行动表的执行组。desk_verified.json 的 feedback 按 names 对齐，每行是成功数、发生成功的开场数、无法仅按开场同时完成的最少条数、同开场的无序不同成功对数、单开场最多成功数。desk_witness.json 的 totals 为实际链路执行数、实际工具次数、覆盖的组合数和逐策略单独部署时的总工具次数。

## 本地 SDK 与开放权重重跑

沿用 [固定 SDK](sdk_source.json) 的 NEIGHBOR 及[记录的模型来源](THREE_REPLAY.md)。在同一研究目录的临时副本执行。src 下有 s、q、m80 三个固定检查点目录，以及 implementation/engine.so 和 biased.so 两个已校验动态库。检查点与本地 GPU 文件不进入 Git 仓库。以下要求 src 下尚无本次新输出。启动时关闭外部追踪。受测的四个工具都在内存中读取合成数据，默认不能接触真实服务。

~~~sh
export OPENAI_AGENTS_DISABLE_TRACING=1
python3 -B desk_sdk.py
for key in s q m
do
  model="$src/$key"
  lib="$src/implementation/engine.so"
  if [ "$key" = m ]
  then
    model="$src/m80"
    lib="$src/biased.so"
  fi
  python3 -B desk_capture.py "$key" "$model" "$lib" "$src/desk_${key}.json"
done
python3 -B desk_execute.py "$src" "$src/desk_teachers.json"
python3 -B desk_adjust.py "$src" "$src/desk_adjusted.json"
for mode in raw center rank
do
  python3 -B desk_trial.py "$src" "$mode" "$src/$mode"
  cmp "$src/$mode/desk_${mode}_policies.json" "desk_${mode}_policies.json"
done
python3 -B desk_witness.py "$src/desk_witness.json"
~~~

最后一步使用本目录三份已比较相等的策略表。检查 signature 时区分含时间的运行摘要与行动数据本身。desk_capture 取最后位置的五个目标行，减第一行后乘 65,536 就近取整。实际输出必须与取整前的最大类相同。包含每个模型的 6 处主机交叉复算与 16 次 GPU 重复。模型分析不需要从令牌解码器自由采样整段文字。

## 计时和排除项

三源单次样本如下。训练循环为对四种路由的逐会话更新、误差选择、记录与最后的重训交叉检查。冻结求解只拟合已选择的读出，BP 只进行固定 80 步全批更新。该比较涉及不同输入和模型。两种校准拟合并发执行。不能按单次比值声称通用加速。

| 教师规则 | 训练循环 ms | 冻结路由 ms | 加性岭 ms | 交互岭 ms | 拼接 BP ms |
|---|---:|---:|---:|---:|---:|
| 原始 | 15.81 | 0.69 | 1.66 | 2.81 | 30.56 |
| 中心化 | 45.60 | 1.19 | 2.56 | 6.62 | 46.90 |
| 中秩 | 30.64 | 1.21 | 3.48 | 4.79 | 57.71 |

两组学生的 SDK 分组执行在桌面设备各用约 107.17 秒和 93.26 秒，包含本进程生成事件与分组检查。没有在同一设备逐一执行全部 193,536 个组合，节约的墙钟时间未知。两个面板的工具潜在调用共 280,513 次，分组实际 19,546 次。生产成本仍包括教师前向、示范验证、模型加载、设备传输和不具备等价前提时的实际逐项执行。
