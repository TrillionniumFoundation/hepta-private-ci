# 不依赖外部数据目录的三路数字专用模型

在仓库的本研究目录、Linux x86-64、Python 3.12、NumPy 2.3.5、SciPy 1.17.0、cc 环境下运行。保留仓库原有的 [HIA 组件位置](../hia_theta.py)。两次演示都不下载数据，不修改权重，不调用设备。

```sh
export OPENBLAS_NUM_THREADS=1
python -B run_stem.py --demo
python -B run_stem.py --demo --variant balanced
python -B run_stem.py --pen pen.json --optical image.json --voice voice.wav
```

自选一路或多路输入，文件格式同[三路接口](../digit_pipeline/README_ZH.md)。演示使用十个手写程序的首个轨迹、相应第二种宽度的特征栅格与[新编写的声学合成器](../voice_output/README_ZH.md)。十条都是作者已知的演示。均衡版本笔迹和图像均为十个首选正确，语音七个首选正确。输出末列 null 表示没有离线提议。HCU1 帧没有动作权限。

## 分离地址和读出

[压缩包](keys.i8.z)是对 E. Alpaydin 和 C. Kaynak 的 [Optical Recognition of Handwritten Digits](https://doi.org/10.24432/C50P49)（UCI，1998）的变换，原数据与这份衍生数据均按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。只取 optdigits.tra 的 3,823 行 64 个像素，每行减去首像素，然后舍去该零列。按行存成有符号单字节，以 zlib 压缩。无标签列或测试数据。该表示保留了图像形状，不能作为隐私措施。并未把记住的像素计算成手写的独立知识参数。

模型看到的像素先除以 16 再减去行图均值。对任意常数 a，中心化算子满足 C(x−a·1)=C(x)。这里的均值分母是 64，数值范围内二进制浮点可以精确表示这些运算。新的 92,566 字节地址包与旧版全部 3,823 个 384 维地址逐元素相同。原权重以父笔迹、寻址键和图场摘要标识。均衡版另将十个偏置的文件摘要与图场及键绑定。[运行入口](../run_stem.py)复核每个模型，再次从传感器输入复算结果。

## 固定面板的版本变化

[结果](RESULTS.json)在同一批已见的标签配对样本上生成。原版 500 份三路证据与未压缩入口完全一致。两套图像读出另在 1,797 张测试图上分五批复核全部预测摘要。下面每一行对应相同的 500 份输入排列。第一行计正确提议，其余计真值冲突却仍获提议的条数。交集是在同一记录上两版本都给出相同提议。

|条件|原版|均衡版|交集中的相应数量|
|---|---:|---:|---:|
|三路同值|315|354|305|
|错位笔迹|5|5|3|
|错位图像|30|10|7|
|错位语音|0|2|0|
|三路不同|0|0|0|
|单独洗牌图像和语音，498 条真值冲突|4|1|1|

同值时，图像单独答对从 390 到 459，三路秩和正确数从 489 到 488。严格一致新增 49 条正确提议，同时撤去 10 条。洗牌时两版本共同提议 3 条，其中 2 条同值。仅更新一个读出就能同时改善部分组合、引入此前未见的冲突错误，不能将单项改善直接晋级为系统改善。这里保留原版为默认，均衡版显式选择。两者都不具备执行授权。

## 额外复验

使用[配对实验](../digit_pipeline/README_ZH.md)的 DATA。创建压缩包时目标必须不存在。下列命令只为验证数据变换及历史结果，日常推理不需要。

```sh
set -eo pipefail
export OPENBLAS_NUM_THREADS=1
d=$(mktemp -d)
python -B standalone/pack.py "$DATA/optdigits.tra" "$d/derived.z"
cmp "$d/derived.z" standalone/keys.i8.z
python -B standalone/check.py "$DATA" | cmp - standalone/RESULTS.json
```
