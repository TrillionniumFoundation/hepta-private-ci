# 主线整合与跨环境复验

[合并提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bbfa0a4e04e72cac9f83433ea95833ca0c59966d) 的两个直接父提交是上一轮研究 e828ef331cb7d99a1d19146be0e1f9329294f345 和审计时主线 a09f6a410113eea200c5d4651d1c61d8dc7e0fea。两者的共同祖先是 da9e4800954dba524804a4e5ad93ca60c29af66e。主线差距从上次记录的 27 个增至 112 个。逐项比较根目录与 research 层的文件名、对象类型、模式和对象标识后，研究侧仅新增本目录，主线没有占用该路径。合并后本目录树仍为 e2a685c3c455792dae63995e36dc8262a58f07d9，其余目录均与新主线相同。GitHub 回读相对该主线落后数为零，主线没有改动。

## 复验

先用 Git 对象核对取回的文件。首次装载未完成时有四个必需文件还缺失，运行报错。补齐并核对后，Linux x86-64、Python 3.12.16、NumPy 2.3.5、OpenBLAS 0.3.30 单线程下，原始 44 项 MASSIVE 测试中通过 41 项，两个 JSON 逐字节断言失败，一项需要原生 collect_sum.so。早期报告的 Python 是 3.14.4。本次还分别以 Haswell、Zen 和 Sandybridge 参数复跑两个失败用例，均仍失败，不能仅凭 CPU 指令分派解释差异。

[独立对照](massive_replay_check.py)保留原始字节断言、输入和原始输出。原参考文件必须首先通过固定摘要。复算后只允许梯度谱及误差、曲率误差与界这三个分组中的指定浮点诊断值发生极小漂移。绝对容差为 64 倍 max(1, |参考值|) 处的 binary64 相邻间距。这是工程复核阈值，不能证明任意线性代数后端的误差上界。方法选择、步数、停止阈值两侧关系、数据分组、帧摘要、全部动作计数及成对比较原文仍需分别检验。严格模式仍要求逐字节相同。

[本次结果](replay_linux_312.json)共 2,078 个标量，5 个梯度诊断和 55 个曲率诊断存在差异。最大绝对差 2.274 × 10⁻¹³，6,413 字节的配对结果逐字节相同。四项[变异测试](test_massive_replay_check.py)通过。该结果解释两项失败，未把原始字节测试改为成功。原生复验、相邻 PR 和整仓 CI 分别记录。

~~~sh
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -m unittest test_massive_replay_check
python3 -B massive_replay_check.py
python3 -B -m unittest discover -v -p 'test_massive_*.py'
~~~

## 主线变化对实验设计的影响

[第十批](../wsp_continuation_20261226_29b5/TENTH_BATCH_FINDINGS.zh.md)新增对特定初始终端范围的三项条件性成功。[第十一批](../wsp_continuation_20261226_29b5/ELEVENTH_BATCH_FINDINGS.zh.md)增加原生接线与两个旧开发世界上的共同策略结论。原九臂 216 项未过的判据没有被重写。新研究须把条件域、此前看过的数据、独立终局和额外计算成本分开。系统工程还需沿用[普通学习宿主设计](../cell_system_review_20261227/review/ordinary_learning_slice/ORDINARY_LEARNING_SLICE_DESIGN.md)的单一生产写入者约束。公开演示用的本地回放不具备签发真实收据的权限。
