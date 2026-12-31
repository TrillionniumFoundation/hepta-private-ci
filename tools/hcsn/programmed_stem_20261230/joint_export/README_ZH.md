# 六路 1B 直接权重与时序编辑版本

这两份模型可离线重建。parent 为[六段父版](../joint_patch/SIX_ZH.md)，linked 为[合成反馈编辑后的子版](../joint_clock_write/README_ZH.md)。第七段另见后续实验。默认权限为 DENY_ALL。这里的前向把两拍 32 维输入还原为 28 个符号分数。具体问答、时序、媒体和设备依赖各自的读出与宿主，不能用符号读取成功替代开放任务得分。

## 独立重建

仅需本目录 model.py、arithmetic.py、MODEL.json、parent.b64、next.b64 和相邻 joint_portable 下的 kernels.py、restore.py、10.b64、SEEDS.json。已在空白目录只放这九件文件进行两版复算。用 Python 3.12、NumPy 2.3.5 和标准库。各版探针、纸面清单和先前实际落盘清单的身份完全相同。model.py 不需要题库、作者程序、合成反馈、图像样本、GPU 或网络。arithmetic.py 提取自 [run.py](../joint_distribution/run.py) 的同一计算。旧目录中的可选构造端程序 build.py 由六段作者和反馈物件重新生成版本表与两个小文件，不是执行依赖。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -IB model.py parent probe
python3 -IB model.py linked probe
mkdir -p "$W/export31/parent" "$W/export31/linked"
python3 -IB model.py parent export --output "$W/export31/parent"
python3 -IB model.py linked export --output "$W/export31/linked"
python3 -IB disk.py "$W/export31"
```

两个输出目录须各自为空并支持硬链接。读回确认后才写入 manifest.json。仅在受信单写环境使用，不能就地改动被共享的文件。如果原始目录已按[基础版说明](../joint_portable/README_ZH.md)还原，export 可加 `--original "$W/joint/10"` 逐项对比清单。省略 --output 只重算全套权重和清单，不保存。probe 可用 --output 指定新文件取得第 34 层 71,680 个逐字节符号。dense 模式用全部 38 层依序重算同一页和其他地址，耗时更长。

## 数据与独立执行

- 在原始 1B 种子之上，parent.b64 替换第 29、33、34、35、36、37 层的读出目标。文件长 38,221 字节。next.b64 的 293 字节替换第 34 层完整 6,000 位时序字段，导致 116 个判定位改变。二者均含 Base64 和结尾换行。缺少原始种子或合成算子无法据此恢复模型。
- 两版各含 996,692,508 个 F32 参数、320 个张量、3,208 个 NPY 分片。单版分片文件长度合计 3,987,180,656 字节，850 个相异分片共 1,099,137,296 字节，未计文件系统开销。大量重复参数与固定基底降低了独立自由度。每版相对种子只有上述六张矩阵改变，其余 314 份记录与基础版逐项一致。实际读取每个导出的分片并重组校验每个张量。
- [disk.py](disk.py) 只读已导出的 NPY 与两个固定清单。不加载种子或目标位流。对前缀相同的层共用计算，发现分叉后分别前向，两版均读全 320 个张量。64 个类别各取 4 个点，另覆盖整个 768 位编辑区重叠的 28 个字，合计 180 个有效地址与 104 个无效地址。有效绝对分数最低 0.9442749，无效峰值 0.001953125。两版仅一张矩阵不同，540 列中的 1,382,360 个 F32 值变化。得到的 116 个翻转位置按小端 i64 排列，摘要与另从种子计算的预期差异完全相同。其他有效位的最大分数漂移 0.0471344。
- [结果](RESULTS.json)包含各版 2,560 个地址的整层投影、导出、隔离目录和磁盘前向。抽样差异相同不保证未测地址不变。没有通过磁盘读取器重跑每一地址。分数摘要受浮点实现和点积顺序影响，跨机应分别检查权重身份与判定，不用哈希一致代替精度评价。
