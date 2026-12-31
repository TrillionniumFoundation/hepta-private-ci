# 六槽声学器官的无命令触发测试

## 结论

冻结 hdiff4 的有序路径天然倾向强答。首批 336 个合成信号中 16 个过短，后续 320 个全生成了合法六词，包括数字静音、常量偏置与不可闻量级的噪声。四字动作要求两种不同架构同时同意，确实比同一特征家族的两个模型相互核对更有选择性。在另一批合成乐器音里，两个模型竟会六词全同并通过原始波形检查。**声学与解码一致只能作候选门，不能用作授权或自动执行的充分证据。** 实验没有执行动作。

| 测试或读出 | 初批，有效 320 / 全部 336 | 追加，有效 512 / 全部 512 |
|---|---:|---:|
| hdiff4 生成六个有效词 |320|512|
| duration 生成六个有效词 |320|512|
| Q9 形状门及 hdiff4 |66|357|
| 波形加强门及 hdiff4 |50|357|
| hdiff4 与 duration 动作四项一致 |11|15|
| hdiff4 与 duration 六项一致 |2|3|
| Q9 加动作四项一致 |0|4|
| 波形加强加动作四项一致 |0|4|
| Q9 加六项一致 |0|1|
| 波形加强加六项一致 |0|1|

初批直接按全部信号算 320/336，按可分析信号算 320/320。初批 hdiff4 与 ediff4 同意四项 232、同意六项 224，静音有 16/16 六项相同。与祖先 hdiff0 四项同意 29、六项同意 15。与时长模型相比，EWMA 对照共享大部分特征和解码方式，不宜当作独立证据。初批的按帧最佳路径分数大于 0、1、3、5 的数量分别为 317、302、296、276。静音该分数中位约 7.90，扫频最大约 67.40。路径得分是特定发射与转移模型的数值，不具备自然语言存在概率的含义。

第二批在初批计数已知后追加，专检查初批零误放能否延续。事前保存 six_noncommand_shift.py，SHA256 0a4a976f7387deb6d86ec252a581ed0352e961c1e3e267bae77530466b7c345b。仅改变合成挑战内容，门阈值、解码器、读出保持冻结。四组各 128，新铃声及铃声与打击混合均未通过双门，簧片音与旋律叠加打击各有两条通过四项双门，后一组还出现一条六项相同。两组测试的构造分布和依赖性不同，不合并为现实世界误触发率。首组静态信号有重复，簧片正反序成对；第二批信号类型是有目的的压力测试。没有测合法命令覆盖率、真实背景声音、真人语音、独立用户或任何权限链。禁止将零例误放解读为风险为零。

## 可调用入口

部署门只用 six_front.py 与 NumPy。先用归一化范围内的浮点单声道信号或有符号 16 位 PCM，采样率 16000。accept_wave(x,hz=16000) 失败时留空，返回真才可继续尝试识别。若无原始波形可用，accept_frames(f) 只接受原前端 L×31 的 little-endian int16 Q9 帧，无法复原绝对幅度。frame_report(f) 及 wave_report(x) 给每个子门检查项。后者可另给缓存 f，仅在本地调用方已核对同一信号对应关系时可用，公共 allow_wave 不接受该旁路。

```python
import six_front as gate
admissible = gate.accept_frames(frames)
proposal_only = gate.allow_frames(frames, hdiff4, duration)
all_words_match = gate.allow_frames(frames, hdiff4, duration, full=True)
```

四个动作按列 0、1、3、4。两列命令序列都必须是六个范围合法的整数，两个拒答不能相互证明。allow_wave(x,hdiff4,duration,full=True) 可叠加物理量检查，内部重新取特征。若调用方只持有原帧矩阵和多个候选，可以使用 six_front_count.count(frames,offset,primary,second,truth=None) 做独立汇总。帧为扁平 Q9 矩阵，offset 长度 N+1，预测及可选答案为 N×6 整数矩阵，整行 −1 表示缺失。汇总保留总分母和通过分母、错放、丢弃原正确与答案缺失。计分器中使用的小型构造测试没有真实答案。

## 规则与复核

前端为原 six_wave.analysis 的单文件重写。每条成功分析的信号都与冻结源逐点核验。Q9 规则要求 121 至 501 帧、显著能量变化、足够的非平稳活跃跨度、较低质心和适度谱峰的有声近似、高频段占比、谱运动与多段纹理变化，同时排除极端单频。原始波形门另核对去均值 RMS、直流与满量程比例，在 40 ms 自相关窗和 20 ms 步进下检测约 70 至 400 Hz 的重复结构及周期变化。Q9 归一化会抹除绝对级别，同一正弦 0.3 与 0.003 两种增益在本实现中 Q9 完全相同。RMS 为数字满幅单位，没有声压校准。长度与音色规则可能误拒快语速、弱音、低音、不同话者和低采样质量，需另验。

锁定文件见 NO_COMMAND_PLAN_ZH.md，记录了第一次独立特征前端漏掉滤波器带内总和归一化后触发逐点失败的修正。修复未调阈值，初批从头重算。程序从冻结 grid_stem 数值权重和 six_child.write 重建实际子体，字节身份与源码中预定摘要核对。hdiff 路径调用原 six_field.expand、six_curve.decode、six_viterbi.search，温度 .35、曲率 1。主臂额外用 8 条一批重建发射并核对原解码输出。duration 读取同版已编译数值头。加载前校验 six_sources.json 所列文件，NumPy 禁用 pickle。两个实验只使用程序合成波形，内存中处理，不写任一波形或逐条输出。

SRC 指含 six32judge1、six32heads1、six32duration1 以及冻结 hepta_hcsn_leased_stem_v1.npz 的参数根目录。按原文件名解开包，复核可用

```sh
sha256sum -c SHA256SUMS
export OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
/usr/bin/python3 -I -B six_front_count.py
/usr/bin/python3 -I -B six_noncommand_run.py "$SRC" --check
/usr/bin/python3 -I -B six_noncommand_shift.py "$SRC" --check
```

测试环境为小端 Python 3.14.4、NumPy 2.3.5，所有核心统计在独立进程逐字节复查。数学库的舍入差异可能改变分数末位。noncommand_replay.json 记录本次重放耗时，仅供量级参考。
