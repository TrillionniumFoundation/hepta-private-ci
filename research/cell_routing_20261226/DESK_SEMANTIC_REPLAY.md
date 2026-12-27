# 复现固定表示上的多语言读出

[结论与对照表](DESK_SEMANTIC.md) · [执行原理](DESK_REPLAY.md) · [替换门](DESK_SHIFT.md)

## 复算已有观测

用原试验的 Python 与 NumPy 2.3.5、单线程。在研究目录执行。work 为已有的临时目录。第一组不需要模型或 SDK。复算结果只比较与计时无关的值。BP 对训练锚分解的本征向量符号有显式规定，不同数值库仍可能对接近重根的空间选择不同坐标。

~~~sh
set -eu
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B desk_languages.py | cmp - desk_language_catalog.json
python3 -B -m unittest test_desk test_desk_cell test_desk_evidence test_desk_languages
python3 -B desk_fit_semantic.py "$work/fit"
for mode in raw center rank
do
  name="desk_sem_${mode}.json"
  cmp "$work/fit/$name" "$name"
done
python3 -B desk_language_evidence.py . | cmp - desk_language_check.json
~~~

[复算程序](desk_language_evidence.py)重训全部读出，检查六张核矩阵的摘要和压缩内容，重新展开每个策略在 480 张卡上的动作，逐题重算参数、返回、停止和错误。记录内的 scores 只列主比较及相关对照。每行依次为选行规则、单卡正确数、路径正确数、工具次数、有成功的开场数、十二组正确数及十二组实际调用数。调用 evaluate 返回全部 531 行，成绩完整摘要在 scores_digest。样本和名字按 UTF-8 对应的 Python 字符串顺序构建。旧面板的 24 个词项策略均对齐。

## 核与读出

对 120 个短语只保存其与 30 个旧训练短语的内积。中心只用这 30 个短语，之后各行归一至长度 4。原始隐藏向量在本实验程序里只用于计算，不作为对外共享的特征。核也不能被当作隐私保护。三模型核取平均，相当于每块乘 1/√3 后拼接。加词项时每块乘 1/2。完整核加一次常数项。设 K 为加常数后的内积，A 为训练示范实际覆盖的锚，n 为每锚次数，Y 为该锚上的标签均值，直接读出为

$$
K_{:,A}\left(K_{A,A}+4\,\operatorname{diag}(1/n)\right)^{-1}Y.
$$

另外从未加常数的训练块取特征值大于 10⁻⁹ 的坐标。若本征向量与特征值矩阵为 V 和 D，取 K₀VD⁻¹ᐟ² 再补常数列。重建内积的最大误差小于 6.1×10⁻¹⁴。此坐标上的直接解与原核直接解的数值差和类别都经核验。BP 只保留相同训练锚张成的输入空间，额外学习非线性读出。未校准、中心化、中秩三个文件名后缀指示范录用，文件中 raw 与 chat 才指不同的隐藏表示。

## 全部调用数的另一条推导

在读对行的情况下，令 q 为四个工具请求上没有选停止的个数。长度为 n 的路径上，前 d 个正确调用有 P(k,d) 种排列。下一步需要发出调用时有 q−d 种尚未用过的选择，后面任选 P(3−d,n−d−1)。即使该次调用错误也要记账。d 从 0 到 min(k,n−1)。另有 P(k,n)(1−s) 次在该停时仍调用。将两个长度的总和乘 8。公式对所有 3,125 种五短语行动表穷举核对，实际已学行规则正确的配置中又核对 6,108 个组。其他配置依赖干扰项，单独逐条重放。

## 重跑上游前向和 SDK

沿用[开放模型](THREE_REPLAY.md)与[工具环境](DESK_REPLAY.md)。在本研究目录的临时副本运行，使用独立的 work 和已有模型目录 src。保留上游命令输出中的模型版本、令牌序列摘要和每种表示的 6 个 CPU 对照。重新取特征时计时字段一定会变，不能为通过检查而覆盖已绑定的核文件。对比每个文件的 basis.hash，再决定是否可以使用相同读出表。

~~~sh
export OPENAI_AGENTS_DISABLE_TRACING=1
for key in s q m
do
  model="$src/$key"
  lib="$src/implementation/engine.so"
  if [ "$key" = m ]
  then
    model="$src/m80"
    lib="$src/biased.so"
  fi
  python3 -B desk_latent.py "$key" "$model" "$lib" "$work"
done
python3 -B desk_multi_sdk.py "$work/desk_langrun.json"
~~~

[六组取特征计时](desk_sem_reference.json)各自覆盖 120 次 GPU 前向，不含读入模型与分词。原文 S、Q、M 分别约 3.512、1.174、2.030 秒，带说明约 1.834、2.363、1.838 秒。对话模板的令牌总数为 10,147、9,557、9,077。此轮没有控制跨模型冷启动与设备负载，耗时不作排名。带说明 M 的单次读出对照为 0.396 和 7.651 毫秒，直接解包括双路线核验。SDK 的 elapsed 为 1,075.086 秒，包含执行、分组和检查。单独运行所有策略时的工具调用合计为 3,563,808 次，该数由完整重建得到。固定表示的提取、拟合成本和工具执行时间不能相互替代。
