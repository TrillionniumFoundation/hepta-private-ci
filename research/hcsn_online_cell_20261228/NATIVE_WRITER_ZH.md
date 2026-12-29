# HIA 在线后验与动态权重生成

在[逐行复核](NATIVE_READOUT_ZH.md)基础上，新增[八专家后验核](../../tools/hcsn/online_cell_20261228/q30_switch.hepta)，把后验更新、动态系数及偏置生成、最终读出接入同一条 HIA 路径。六个传统专家、时序调度和参考计算仍由主机负责。保留[预注册](FREEZE.md)规定的观测、顺序、权重和判据，没有调整超参数。

## 全量已存 F32 隐藏态

[三档面板回执](native_writer_panel.jsonl)使用已有 F32 主干的隐藏态。每档 17 个流程各从均匀八专家先验开始，经 1,907 次后验更新共写入 1,924 条预测行。每行权重或偏置的位型都与 F32 面板行有差异。每档 1,805 个计分事件的阈值分类均未改变。

| 规格 | 单个后验概率的最大绝对误差 | 预测相对原始面板的最大绝对误差 | HIA 等仓 Brier | 过门 |
|---|---:|---:|---:|---|
| 0.1B | 2.03e−8 | 2.27e−6 | 0.052430716 | 否 |
| 0.5B | 1.60e−8 | 2.33e−6 | 0.052430882 | 否 |
| 1B | 1.31e−8 | 1.61e−6 | 0.052431283 | 否 |

后验误差按同一组原生专家读出，与独立 F64 后验比较。相对已有面板的快慢两项后验还包含专家读出本身的改变，最大偏差为 1.33e−5。最终预测相对同一专家轨迹上的外部混合，最大绝对差小于 1.56e−6。按原五组对照，三档均未通过[门槛](gate.json)。此处只对已存 F32 隐藏态做读出与权重生成，没有重跑三个主干。

## 单条完整 HIA 隐藏态

[0.1B 单流回执](native_writer_0p1B.jsonl)使用 python/cpython 工作流 53618720 的实测 HIA 隐藏态。验证身份、输入、七头和原动作后，以相同的原生写入路径执行 126 次后验更新及 127 次预测行生成。120 个计分事件的 Brier 为 0.146301628，全部被判为成功，20 个失败未被识别。完整 HIA 隐藏态仍来自已有序列文件。该单流试验不能代替全量面板测量。

## 数值与时序边界

1. 第一笔预测使用八个 $1/8$。第 $t$ 次反馈（$1\le t\le126$）调用原生核时只传上一次后验、上一次预测、当前反馈和步号。似然用 $[0.001,0.999]$ 裁剪。二元反馈为零时使用补概率。
2. 令 $U=2^{30}$，以前一后验质量乘对应似然得到八个 Q60 整数 $v_i$。核通过 30 次余数倍增、条件减法和一次最近舍入计算 $r_i=\operatorname{round}(Uv_i/\sum_j v_j)$。无需直接存储 90 位乘积。每项增加统一切换先验后，输出 $\operatorname{round}(((t+7)r_i+U/8)/(t+8))$，中点向上。每次调用均核对八个正值之和距离 $U$ 不超过 8，故 Q60 和及其两倍均在 64 位内。独立 Python 大整数公式逐项复核每次除法与舍入。
3. Q24 仿射核用两条 HCSN 原生专家方向和两项后验质量写入 $d$ 个行系数。偏置由后验与八维向量点积生成，前六项为六个主机专家预测，末两项固定为 0.5。最后用新行读出同一隐藏态。本次写入只服务下一次预测。权重不会反馈给主干和动作头。
4. [主机接口](../../tools/hcsn/online_cell_20261228/native_switch.py)限制输入为 8 个专家、二值反馈、限定步号及有限分数。[组装程序](../../tools/hcsn/online_cell_20261228/native_writer.py)逐项核验专家读出、动态系数、偏置和最终输出。[测试](../../tools/hcsn/online_cell_20261228/test_native_writer.py)检查裁剪对称、异常输入、随机后验及未来扰动。另用 [hepta-runtime 同源前端](https://github.com/TrillionniumFoundation/hepta-runtime/tree/28bcc3cf2a51cd0614c21a414a2e81b784299f82)复核 Q30 程序，Core 摘要与原生编译前端一致。

## 重跑

在[同一 Linux x86-64 环境](HIA_ONLINE_ZH.md)和相同输入目录下运行。全量面板命令只需已存 F32 数据。末条命令再使用上游完整 HIA 序列及对应回执。

~~~bash
export PYTHONPATH="$PWD/../Hepta" OPENBLAS_NUM_THREADS=1
J=tools.hcsn.online_cell_20261228
R=research/hcsn_online_cell_20261228
P=research/hcsn_internal_edit_20261228/build.jsonl
python3 -B -m unittest "$J.test_native_writer"
python3 -B -m "$J.native_writer" "$R/panel.json" "$P" online_replay 0.1B 0.5B 1B
python3 -B -m "$J.native_writer" "$R/panel.json" "$P" online_replay 0.1B \
  --one-native online_native native_stream.jsonl
~~~
