# HCSN 三档干细胞离线实验包

使用 Python 3.12、NumPy 2.3.5。在解压后的目录执行以下命令。脚本从包内逐张量还原完整 F32 权重，并验证各张量的原始摘要。不需要另外下载基座，不用 GPU，没有梯度步骤，不访问网络，不执行外部动作。**先用 0.1B 看四次事件的七个读出。** 示例的四个选择应为 1、3、4、0，0 是暂缓。

~~~sh
python -B stem.py
python -B stem.py 0.5B --events events.json --signals
python -B stem.py 1B --successes 4
python -B stem.py 0.1B --mode all --domain "Where is my new card?"
python -B stem.py 0.1B --intent "My contactless card stopped working."
python -B stem.py 0.1B --motion motion.json
~~~

计算机可用内存较少时使用单线程 BLAS。在 Linux 或 macOS 先运行 `export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`。SHA256SUMS 可用 `sha256sum -c SHA256SUMS` 核验。校验只确认与本地清单一致。第一个示例使用内置事件，其余两个 JSON 文件都是构造输入，不含真实用户请求或传感记录。

## 输入与恢复

- events.json 是一个列表，每步必须包含 outcome、fee 和 legal，各有四个标量。outcome 为上一次可见的成功 1、失败 −1 或未见 0。费用要在 0 至 1 之间，legal 为外部给定的 0 或 1。输出 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN 是七个各四维的数值读出。它们的原始得分没有经过上线校准。proposal 只是离线候选。
- 默认只显示末步读出。加 `--signals` 可保留完整序列。一次最多输入 4,096 步，长序列的内存会增加。
- 相同的版本和流可以接续。以下两行分别推进到第 4 和第 8 步。文件名需要尚未存在。不同规模、模式、预测行或流标识之间的恢复会被拒绝。

~~~sh
python -B stem.py 0.1B --stream demo1 --events events.json --save state4.npz
python -B stem.py 0.1B --stream demo1 --events events.json --resume state4.npz --save state8.npz
~~~

## 权重与路由

|配置|实际参与计算的权重|能检验的能力|
|---|---|---|
|默认 first|完整主干，第一层载入词组编辑|每次事件全宽逐层计算，七头一同读出|
|--mode base|未叠加词组编辑的原始主干|同输入对照|
|--mode all|所有层载入各自的物理 drive 改权|三档合计改动 400,031,744 个 F32 位置。重复结构不能折算成同等数量的知识|
|--successes 0 到 4|默认 first 加一份真实 HIA 预测行补丁|以首四个已知结果中的成功数选择一次 PRED 第一行替换。示例用于手工验证版本，实际准入由独立实验裁决|
|--domain|词组寻址与完整主干|只处理已定义的四个英文领域和暂缓，未提供自由文本生成|
|--intent|独立的 77 类手填行块|使用 73 个手写英文概念，输出前三项和分差。提前读出跳过后续层|
|--motion|独立的第二版运动行块|按 50 Hz 输入腰部加速度 XYZ（g）和角速度 XYZ（rad/s），128 帧一窗，64 帧一次输出。提前读出跳过后续层|

`--intent` 和 `--motion` 需要显式选路。不能用数值检查通过来断言输入属于支持的领域。特别是运动示例仅检验计算过程，不能用作人身、健康或设备控制决策。

## 可核查的结果

[verified.jsonl](verified.jsonl)记录相同输入、相同 NumPy 的独立文件读取对照。下列耗时对应单线程、四个示例事件、首层编辑版的完整载入解码和前向，包含逐张量校验，未计构造器。峰值是同一 Python 进程到此为止的最高驻留量，涉及先前验证步骤。计时不代表常驻服务的单次延迟。

|模型|F32 标量|宽度×层数|耗时|进程峰值|
|---|---:|---:|---:|---:|
|0.1B|100,824,092|1,024 × 24|2.85 秒|66 MiB|
|0.5B|503,687,196|2,048 × 30|14.51 秒|190 MiB|
|1B|996,692,508|2,560 × 38|28.36 秒|289 MiB|

三档各三种主干模式的七头、选择和终态均与逐文件读取完全一致。另验全部 15 份 HIA 候选，逐档执行成功数 4 的真实整模前向。默认和换行版在运行时对照已绑定整模摘要。全层与原版逐张量核对。浮点库不同可能改变末位结果，如出现权重摘要不符，程序会停止。

packed 保存三档无损分解，drive 是实际词组编辑因子，pred 是 15 份按行写入的 HIA 结果和整模摘要。patch 是独立意图与动作的权重来源。权重能被简短的确定性公式还原，参数数量不能代表独立知识容量。本包没有自然语言预训练、通用世界知识、外部授权或多代增益证明。

## 资料与使用范围

categories.json 来自 [Casanueva 等人和 PolyAI 的 BANKING77](https://github.com/PolyAI-LDN/task-specific-datasets/tree/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data)，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 原样收录类别表。测试请求、逐项预测、标签和训练集均未打包。原始论文为 Efficient Intent Detection with Dual Sentence Encoders。

传感研究采用 Reyes-Ortiz 等人的 [UCI HAR](https://doi.org/10.24432/C54S4K)，依据 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。第二版以 21 位新受试者做本次留出，使用的是其官方训练分区，未据此拟合。准确率 58.51%，低于同版只用加速度的 62.76%。意图任务为 1,928/3,080。两者均未达到通用代理自动行动的要求。

[主审计与复跑目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c8f86bb4cc228b33449c2b5ac258d4a1a95a475f/research/hcsn_evidence_20261228)记录独立的 Agentd、Rust、HIA 和参数场实验。此包中的直接调用只在本机 CPU 运行。
