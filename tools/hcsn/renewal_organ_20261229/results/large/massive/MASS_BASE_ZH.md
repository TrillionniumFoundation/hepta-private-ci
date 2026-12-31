# MASSIVE 双语指令与共享冷启动特征

[Amazon MASSIVE](https://github.com/alexa/massive) 由 SLURP 英文请求本地化而来，见 [FitzGerald 等](https://arxiv.org/abs/2204.08582)。使用 [1.0 官方包](https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.0.tar.gz) 的 en-US 与 zh-CN 两个成员。授权以原发布为准。分支保存程序、模型参数、摘要及汇总，不附语料和逐条结果。只测 18 个场景、60 类意图，不含槽位完备、答案生成及设备执行。

## 来源与切分

[流式读取](mass_fetch.py) 核对总长度并计算整包和成员摘要。仅保存两个固定成员，拒绝同名、非文件及超限成员，不按包内路径解压。[投影](mass_partition.py) 按编号对齐，分别保存输入、答案、去重标志。投影接触原始文件和标签，预测仅用 x，核分才另读 y。隔离为程序级分工，不代表可信硬件盲测。

依 train、dev、test 顺序，各切分按数字编号排序。对每种语言分别做 NFKC、大小写归一、仅留字母数字。两边皆非空且各自未出现才计入严格面板。原始三组 11,514、2,033、2,974 对，严格三组 10,983、1,871、2,683 对。[指纹](mass_partition.json) 只防精确重复。相似改写可能跨组，两种语言有共同来源，不能算两次独立试验。

## 三档共享状态

按 [完整重建步骤](../REPRODUCE_ZH.md) 准备公共依赖，将本目录、上一级和 results/clock 加入导入路径。只需源文件，无需 SCAN 语料。每档在内存按摘要写入全部张量，分化成同一个 SCAN 版本。按 64 条一批，将 512 个地址从相同冷状态送入所有层。检查开关间距和原先 16 行输出，回滚后再复核父本。跨领域复用最后隐层 H，后续可以换头。单个概念仅取一次冷向量，不代表整句连续密集前向。

设 U 为原主干的地址 DCT 列，C=HU/2048。三档 C 对角均在 [0.7566505,0.7566511] 内。最大同行非对角绝对值和相对主值依次在 0.000144、0.000186、0.000228 以内。[原始摘要](mass_features.json) 覆盖 H 与 U。先单测 [显式整数表](mass_lex.py)。[首版开发对照](mass_dev.json) 含 175 个地址，双语同时正确 1,215/2,033，去掉合取得 1,023。词表和分数直接指定。查看开发汇总后改权不能再用开发成绩证明迁移。

~~~python
from pathlib import Path
import mass_fetch, mass_partition, mass_features, mass_lex
a,b,c,e=map(Path,('archive','split','banks','dev'))
for t in (a,b,c,e):t.mkdir(mode=0o700)
if mass_fetch.obtain(a)!=mass_partition.ARCHIVE:raise ValueError('source')
mass_partition.run(b,a)
mass_features.run(c)
mass_lex.dev(e,b,mass_lex.Program())
~~~

## 主仓联合边际算法的核验

使用 [7a242b9 的原程序](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7a242b9fdd3ae9b951d96ab7c6a69ffdb7aa9cea/tools/parameter_field) 及同版测试，文件由 [主仓增量表](../../clock/main_39.json) 固定。在导入路径含该版仓库根的环境中按下方运行。16 个测试全过。[64 组独立原始问题数值对照](joint_verify.json) 均求解成功，最大相对能量差在 2.65×10⁻¹² 以内，差分范数误差小于 2.73×10⁻¹⁰。保护检查 64/64，但严格比较存储后边际时只有 32/64 整体通过，最大违反约 3.55×10⁻¹⁵。因此后续另留构造余量，并在 F32 写入后复验。

~~~python
from tools.parameter_field import test_joint_margin_dual as t
import unittest, numpy as np
from clock_draw import save
r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromModule(t))
assert r.wasSuccessful()
save(e,'joint_verify.json',dict(n=r.testsRun,oracles=t.RECORDS,failed=len(r.errors)+len(r.failures),numpy=np.__version__))
~~~

记录含机器计时，不要求耗时逐位一致。主干与简化表、保护边际及端到端能力需分别验证。
