# 三教师执行说明

在[开放权重环境](OPEN_RUN.md)运行。先保留原版 engine.so。将 [Qwen2.5-0.5B-Instruct 的固定版本](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/tree/7ae557604adf67be50417f59c2c2f167def9a775)的 [7 份文件](bias_weights.json)放在 MODELS 下的 m。三种模型逐个加载，所有权重只读，未运行模型仓库的程序。旧校准输入与正问规则来自 [BALLOT](BALLOT.md)。第三个模型和 Q 同属一个模型家族，不能据此假设独立来源。

## 参数与数值

第三个模型的 [290 个张量](bias_inventory.json)共有 494,032,768 个元素，其中 24 层各有 Q、K、V 三个偏置，共 27,648 个元素。投影后先加偏置再做旋转编码。没有 Q/K 归一化。用[专用 CUDA 入口](bias_engine.c)与[独立双精度实现](bias_device.py)核对。无偏置的极限要与原始引擎逐元素一致。[小型与实形测试](bias_probe.json)共 13 组输入长度，最大相对行误差低于 1.68×10⁻⁷。

每个模型按自己固定的聊天模板验证 2,816 个问题，包括 64 个旧校准请求、128 个新训练请求和 512 个新评测请求，每请求四次。对 S 与 Q 还逐项复现旧校准分数，M 只把旧请求用于计算均值。每个模型四处对比 CPU 全前向，最大相对行误差低于 1.04×10⁻⁵，Yes 与 No 的差值误差低于 1.86×10⁻⁵，符号不变。另有九个位置复算舍入整数。没有复算每个位置的完整 CPU 参考。

|模型|输入词元|校准秒|训练请求秒|新测请求秒|
|---|---:|---:|---:|---:|
|SmolLM2|273,980|4.27|9.13|38.95|
|Qwen3|257,512|5.56|11.27|47.48|
|Qwen2.5|246,248|4.80|9.76|37.73|

这里只计取输入向量、前向、末位置读出和量化。模板、分词、装载、复算、进程启动、SDK 与学习另计。一次执行估时，不能作为生产成本。

## 重放流程

在实验目录运行。run 必须是已有绝对路径，新输出目录此前不存在。所有模型文件先通过固定文件核对。先执行本地数值核验，再逐个运行模型。

~~~sh
set -eu
python3 -B three_panel.py | cmp - three_catalog.json
nvcc -ccbin g++-12 -std=c++17 -O2 -arch=sm_89 -shared -Xcompiler -fPIC -x cu bias_engine.c -lcublas -o "$run/biased.so"
python3 -B bias_device.py "$run/biased.so"
python3 -B bias_model.py "$MODELS/m" | cmp - bias_inventory.json
mkdir "$run/trio"
for k in s q m
do
  lib="$run/engine.so"
  if [ "$k" = m ]
  then
    lib="$run/biased.so"
  fi
  python3 -B three_capture.py "$k" "$MODELS/$k" "$lib" "$run/trio/three_$k.json"
done
python3 -B three_audit.py "$run/trio" "$run/trio/three_ledger.json"
python3 -B three_learn.py "$run/trio" "$run/study"
python3 -B three_execute.py "$run/trio" "$run/three_replay.json"
cmp "$run/study/outputs.json" three_outputs.json
~~~

上游登记字段包含实测时间，不以整个文件逐字节相同为跨机器标准。末尾以相同浮点环境的行动为核对项。以下只重放已发布的数值，使用 CPU、Python 与 NumPy，不需要模型或 SDK。

~~~sh
python3 -B -m unittest test_bias test_three_learn test_three_records
python3 -B three_coverage.py | cmp - three_coverage.json
~~~

编码从低位到高位分别为订单、商品、账户和计算器。来源掩码从低位到高位为 S、Q、M。单个十六进制字符表示一题的行动集合。统计向量依次为请求数、完整成功、调用数、空行动、加权成功、加权调用和总权重。配对向量依次为本方独对、对照独对、都对、都错和加权成功差。teacher 表中的 patterns 是精确通过来源掩码的出现频数，unions 是每个指定来源组合能覆盖的任务数。报告不包含任何真实用户轨迹。
