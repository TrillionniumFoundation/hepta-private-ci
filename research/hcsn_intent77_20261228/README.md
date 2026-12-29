# 77 类英语意图的直接写入与误差修复

**在官方 3,080 条请求上，预先指定的 0.1B 首选准确率 62.18%。** 0.5B 和 1B 分别为 62.63% 和 62.40%。三档相对紧凑程序的每一次分歧都发生在最高两分之差不超过 0.0001 的位置。[离散修复](grid.json)后三档与直接紧凑实现同为 1,928 条正确，62.60%。保留这套语义分解与稳定读出。拒绝其规模增益主张。没有获得通用语言理解或多模态资格。

[事前输入、判据和类别映射](FREEZE.md)及[写后实物摘要](installed.json)在读取测试文件前[固定](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0f95550c47bc080f897592851274abf8629a8a35)。从类别名和手写概念、否定与搭配分数出发，没有读取训练集或优化标签损失。实际调用第一层中 77 对神经元的 drive 和 time 行。后面的层未参与意图选择。三档新增替换的 F32 标量分别为 315,392、630,784、788,480。其余行沿用原模型。这是定向知识写入，无法据此量化主干所有参数的训练程度。

## 实际比较

[主结果](scored.json)的 77 类各有 40 条请求，宏召回与首选准确率一致。下表的临界数按最高两类分差至多 0.0001 计。遇到最高分非正或极小也另行暂缓。

| 方法 | 首选正确 | 前三命中率 | 临界数 |
|---|---:|---:|---:|
| 类别名称词集余弦 | 1,129 | 52.50% | 1,027 |
| 相同位置未改权的 0.1B | 40 | 3.90% | 3,080 |
| 手写线性驱动 | 1,919 | 77.47% | 460 |
| 统一时钟 | 1,919 | 77.47% | 460 |
| 线性驱动乘 sigmoid 时钟 | 1,928 | 77.60% | 440 |
| 同规则紧凑双状态 | 1,928 | 77.56% | 440 |
| 0.1B 物理写入 | 1,915 | 77.82% | 440 |
| 0.5B 物理写入 | 1,929 | 77.92% | 440 |
| 1B 物理写入 | 1,922 | 77.40% | 440 |

未改权基线只用于检查干预位置。它本来没有 77 类语义映射，不能代替能力相同的对照。三档都在有分差且为正的 2,590 个请求中答对 1,809 个，仍有 781 个错误。4 条没有任何概念命中。3,080 条请求只有 1,740 种不同的输入表示，任何只读取该表示的确定性规则至少错 256 条。该下限使用已知标签，不能作为新分类器性能。

## 直接赋权后的旧行为

[三档整网](retention.jsonl)从同一父版本分别做编辑前和编辑后前向。8,796 个旧的离散系数和 384 个旧动作保持，所有测量项最大绝对差不超过 9.54×10⁻⁷。恢复原始行后再核对父张量摘要。这里没有并入可写三来源记忆，它与本版占用部分相同的 DCT 模式，需要另验共存。

## HIA 与真实设备

[HIA 原生](native.json)在仿射后读取两份数组，用 Q29 实现初始双状态和成对排名。每档 720,720 个整数输出与独立整数计算一致。未经修正的三档首选各答对 1,921、1,923、1,906 个。HIA 相对 F32 或 F64 的差异落在临界集合中，依据当次实际误差回顾识别。

[桌面 RTX 4060 读数](cuda.json)来自三次独立试验。仅发送已固定的数值输入编码、物理赋值规则和摘要，不发送任务文本或正确类别。CPU 核对输入与两份 154 行补丁的字节。CUDA 完成 RMS、两次仿射和首步递推，TF32 关闭。原始 GPU 决策与 CPU 原始决策分别有 278、277、312 次不同。直接将浮点最大项当作类别导致设备敏感性，分差超过阈值时三档都没有翻转。

### 在看到测试结果后的数值修复

[修正程序](../../tools/hcsn/intent77_20261228/grid.py)恢复驱动的 1/40 刻度和时钟的三个值 −2.5、−0.5、1.5。只在离刻度不超过 0.0001、成对驱动反号且时钟一致时执行。越界直接拒绝。初次用浮点紧凑矩阵逐值比较，22 个理论零坐标存在不超过 4.17×10⁻¹⁷ 的残余。改用整数点积独立核验有理目标，保留原始浮点试验。GPU 端将读取的激活值在 CPU 恢复刻度，再用 GPU 计算递推，未改变任何参数。三档各 3,080 项的修复后类别在 HIA、CPU、CUDA 相同。该实验内另对近似平局用类别名余弦打破平局，答对 1,962 个，属于看过数据后的探索，不能按事前结果晋级。

## 可复现性

语料为 Casanueva 等人的 BANKING77，来自 [PolyAI 固定版本](https://github.com/PolyAI-LDN/task-specific-datasets/tree/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data)，许可为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。仅分类，无金融操作。下列命令从仓库根运行，SRC 为该目录，必须含 categories.json、test.csv，输入校验两个 Git 对象号。HIA 复算需编译器 Python 包。保留私有的临时输入与数值文件。

~~~sh
M=tools.hcsn.intent77_20261228
R=research/hcsn_intent77_20261228
D=$(mktemp -d)
python -B -m "$M.write" edits/drive "$D/patch" > "$D/installed.json"
python -B -m "$M.retain" models edits/drive research/hcsn_brier_guard_20261228/reserve/panel.json "$D/patch" "$R/installed.json"
python -B -m "$M.evaluate" "$SRC" edits/drive "$D/patch" "$R/installed.json" "$D/runtime" > "$D/scored.json"
python -B -m "$M.native" "$SRC" "$D/runtime" "$D/scored.json"
python -B -m "$M.grid" "$SRC" "$D/runtime" "$D/scored.json"
python -B -m "$M.cuda" "$SRC" edits/drive "$R/installed.json" "$D/jobs"
for s in 0.1B 0.5B 1B; do
  OPENBLAS_NUM_THREADS=2 NVIDIA_TF32_OVERRIDE=0 python -B "$D/jobs/intent_$s.py" > "$D/gpu_$s.json"
done
python -B -m "$M.gpu_report" "$SRC" "$R" "$D"
~~~
