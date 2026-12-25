# 分支快照复查

[全仓主树与跨分支覆盖](README.md) · [上一份目录统计](r2_inventory.json) · [本次变动](branch_refresh.json) · [更新脚本](refresh.py)

2026-12-24 15:13 UTC，再读取同一远端所有分支头。主树仍为 `c85ff8b89`。按远端分支名顺序排列提交，省略名称，和上一份有序清单比对。由 5,902 项变为 **5,903 项**，对应 5,877 个不同尖端。出现一项插入和七项替换。每一替换都与先前相应尖端比较，插入项与固定主树比较。新增分支可能包含其他分支早已有的内容。有序提交差分不推断分支改名或分叉关系。

逐对比对整棵目录的文件路径、对象模式和内容标识。按原[关键词和扩展名](sources.py)筛选，读取各对新增源码集合的并集，复算 Git 对象标识并按内容去重校验 **138 份、642,288 字节**。其中本研究分支相对上次为 126 份，新增项相对主树为 12 份，另外六个变化尖端在这组筛选下无新增源码对象。分支覆盖清单固定在本次分支 `2438d016`。后续本目录的提交另用实际提交树与检查程序验证。此差分不能直接加到跨分支去重总数。

## 对模型判断的影响

[变动尖端](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9c9603ea36f9b67fdf19d69672e4c5358a9dafa0)相对主树增加的相关源码包括归档搬运、再现实验说明和以下既有研究。此处只检查源文件和已报告结果。

- [固定表示岭回归与递归最小二乘](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c9603ea36f9b67fdf19d69672e4c5358a9dafa0/tools/hcsn/frozen_readout_rls_20261222/README.md)的两种方法得到相同的平方损失解，分类变差。
- [交叉熵 Newton 更新](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c9603ea36f9b67fdf19d69672e4c5358a9dafa0/tools/hcsn/frozen_readout_ce_20261222/README.md)中，四次更新达到驻点阈值，开发集交叉熵降低，正确率也降低。它调用了读出导数。
- [反射模型比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c9603ea36f9b67fdf19d69672e4c5358a9dafa0/tools/hcsn/reflected_comparison_20261221/README.md)和[归一化 BP](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c9603ea36f9b67fdf19d69672e4c5358a9dafa0/tools/hcsn/reflected_normalized_bp_20261222/README.md)固定原模型起点，166 个参数中只更新 32 个有效坐标。不能将其和[只用标签的从头构造](GROW.md)按同口径合并。

这些结果都要求把训练目标、外层分类和求解成本分别报告。本次没有恢复已撤下的原始数据或运行归档复原程序。

## 复算

沿用[仓库复算环境](REPRODUCE.md)。在已具备差分中 8 对提交的树和选定源码对象时，可用以下命令复核。缺少历史对象的环境可能无法重新取得完整清单。

```bash
python refresh.py > "$out/branch_refresh.json"
cmp "$out/branch_refresh.json" branch_refresh.json
```

## 第二次复查

2026-12-24 16:25 UTC 再次读取远端。主树仍为 `c85ff8b89`，5,903 个头、5,877 个不同尖端。与 15:13 名单逐位置比较，有五项移动。四个其他尖端相对各自上一份树的变动文件数为 273、208、30、94，各自新增的匹配源码对象数均为 0。本分支从 `2438d016` 到 `5fe3b5d5` 变动 52 个文件，新增 39 个匹配源码对象。

[第二份清单](branch_second.json)相对 5,902 个头的同一基准重算，核验 174 份新增匹配源码共 802,523 字节。前两次的统计有交叠，不能累加。重算需要相应 Git 对象。以下以保存的头部变动重建差分，无需再读当日远端。

```bash
python -c 'import json,refresh; refresh.audit(json.load(open("branch_second.json"))["delta"])' > "$out/branch_second.json"
cmp "$out/branch_second.json" branch_second.json
```

## 第三次复查

2026-12-24 18:24 UTC，用新的全量分支引用重新核对同一基准。主树仍为 `c85ff8b89`。[第三份清单](branch_third.json)记录 5,905 个头、5,879 个不同尖端。相对 5,902 个基准头，共七个替换和三个插入。这里的比较受原来有序分支清单的口径约束。重新读取 246 份匹配源码，合计 1,089,796 字节。其中本研究分支在 `29864dcd` 相对基准新增 234 份，之前的 `9c9603ea` 对应 12 份。其他八项中没有相对各自参照树新出现的匹配源码对象。文件删除或路径变动仍会改变目录统计。本次后续提交另做树比对与回放。

```bash
python -c 'import json,refresh; refresh.audit(json.load(open("branch_third.json"))["delta"])' > "$out/branch_third.json"
cmp "$out/branch_third.json" branch_third.json
```

## 第四次复查

2026-12-24 22:17 UTC 再读全部分支。主分支仍指向 `c85ff8b89`，[第四份清单](branch_fourth.json)含 5,905 个分支引用与 5,879 个不同尖端。相对第三次有六个位置变化，含当前研究分支。按同一基准的十组树差异去重后重新读取 420 份匹配源码对象，共 1,871,507 字节。其中研究分支 `b446aa8b` 相对原参照树新增 408 份，另 12 份仍来自 `9c9603ea`。其余变动有文件路径命中，但在这一口径下没有新增的匹配源码。此处只按对象与路径核对，未把改名或跨分支复用计为额外的实现。

```bash
python -c 'import json,refresh; refresh.audit(json.load(open("branch_fourth.json"))["delta"])' > "$out/branch_fourth.json"
cmp "$out/branch_fourth.json" branch_fourth.json
```

## 第五次复查

2026-12-24 23:58 UTC 再读全部分支引用，主分支仍为 `c85ff8b89`。[第五份清单](branch_fifth.json)含 5,905 个分支引用、5,879 个不同尖端。与第四份相对共同基准的十项变动清单逐项对比有四处变化。本次按基准树差分核验 481 个匹配源码对象共 2,139,363 字节。469 个来自研究分支 `fd888072`，其余 12 个来自 `9c9603ea`，没有在这批移动中发现其他新添的匹配源码。这是路径和对象层面的全量更新，其他名称下的实现仍需沿调用链核实。

```bash
python -c 'import json,refresh; refresh.audit(json.load(open("branch_fifth.json"))["delta"])' > "$out/branch_fifth.json"
cmp "$out/branch_fifth.json" branch_fifth.json
```

## 第六次复查

2026-12-25 01:04 UTC 再读全部引用。与第五次相比，十项变动清单中有三处更新。主分支仍为 `c85ff8b89`。[第六份清单](branch_sixth.json)含 5,905 个分支、5,879 个不同尖端，新匹配源码对象共 522 件、2,343,760 字节。其中 510 件来自研究分支 `1d1fafdf`，12 件来自 `9c9603ea`。该快照上的研究分支相对主分支已有 241 个提交。路径和源码指纹审计不会自动检验所有算法语义。

```bash
python -c 'import json,refresh; refresh.audit(json.load(open("branch_sixth.json"))["delta"])' > "$out/branch_sixth.json"
cmp "$out/branch_sixth.json" branch_sixth.json
```

## 第七次复查

2026-12-25 02:45 UTC 全部分支引用重查。主分支为 `c85ff8b89`，研究分支 `c96cca966` 对应 266 个提交差。[第七份清单](branch_seventh.json)含 5,907 个分支、5,882 个不同尖端。与第六次的差分按原始索引和对应目标集合逐项比较，新增六个差异项，消失三个。由于插入导致排序变化，未采用单纯的同位置计数。相对同一基准的 13 项比较去重后，核查 573 份匹配源码，共 2,566,710 字节。其中本分支贡献 561 份，`9c9603ea3` 贡献 12 份。`a4169f150` 的 87 个命中全部是相对基线减少的路径。另有若干分支的命中更新集中于 JSON 记录。所有比较保留原有分支。

```bash
python -c 'import json,refresh; refresh.audit(json.load(open("branch_seventh.json"))["delta"])' > "$out/branch_seventh.json"
cmp "$out/branch_seventh.json" branch_seventh.json
```

## 第八次复查

2026-12-25 03:43:53 UTC 读取了 5,910 个引用，对应 5,885 个不同尖端。主分支仍为 `c85ff8b89`，本分支 `bb9c50f00` 当时领先 287 个提交。[第八份清单](branch_eighth.json)相对同一基准有 16 项编辑，和上一份编辑集合相比多八项、少五项。四个连续新增引用插在同一索引 2151。复查工具现可拆开同位置的新增和删除，以逆序重建精确顺序。插入以主分支作比较，删除比较到空树。索引差分描述有序的提交列表，不能用来认定分支改名、合并或作者行为。

本次读取、重算指纹并筛查 2,759 个不同的匹配源码对象，共 21,220,683 字节。分项新增分别是 592、12、909、1,249 件，合计含三个重复。下面两棵大树的内容相对主分支计数，已有研究的汇入也包括在内。

- [3f9622129 的共享编码器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f962212900842f0f554f0ccd031cfc748da94d3/codex-rs/hepta-neuron/src/hcsn_rollover.rs)所在的变动中，3,363 个路径命中，1,249 件匹配源码新增。只读驱动使用 HXRFL001 表和 HXRHD001 参数。输入为带缺失标记的 Q24 窗口，运动为 8 帧各 12 维，音视频为两路各 12 帧每帧 10 维。两层各 24 单元，通过 4,096 段表和反馈状态更新，输出均值、标准差及末态共 72 维。每次请求重置。若要接收本研究的跨窗时钟，须增加明确的前后状态接口及逐窗一致性测试。[分区记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f962212900842f0f554f0ccd031cfc748da94d3/codex-rs/hepta-neuron/HCSN_PARAMETER_PARTITION.md)所列 19 项测试针对 10,664 字节 HCSNPD01 手写数字模型的共享部分及 24 个单元重建，属于已有记录。
- [a9d6327fa 的神经元入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9d6327fa7f6d7a60a984bd3563ee92de5088e7f/codex-rs/hepta-neuron/src/lib.rs)所在的变动中，2,319 个路径命中，909 件匹配源码新增。这里可见 native24、恢复和流式组件，未见上述 rollover 模块导出。[模型加载端](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9d6327fa7f6d7a60a984bd3563ee92de5088e7f/codex-rs/hepta-agentd/src/hcsn_native24_model.rs)消费已选中的 CURRENT。[混合学习交换格式](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9d6327fa7f6d7a60a984bd3563ee92de5088e7f/codex-rs/hepta-learning-artifacts/src/hcsn_hybrid.rs)针对全部系数带正则的平方和、双精度大端数值及相应的拟合证据。非线性反解、局部字节写入都需要各自的运算定义和独立复算，不能直接标成该格式。

以下第一条只需仓库文件，核验历次清单的引用数量、散列、比较对象和插入删除。后两条还需能读取清单中的 Git 对象。

```bash
python check_refresh.py
python -c 'import json,refresh; refresh.audit(json.load(open("branch_eighth.json"))["delta"])' > "$out/branch_eighth.json"
cmp "$out/branch_eighth.json" branch_eighth.json
```

## 第九次复查

2026-12-25 04:34:09 UTC 的[第九份清单](branch_ninth.json)为 5,911 个引用、5,886 个不同尖端。主分支仍为 `c85ff8b89`，当时研究分支为 `c206a0fee`，比主树多 307 个提交。相对同一基准，17 项差分对应 2,826 份不同的匹配源码、21,505,004 字节，经对象指纹复核。和上一次清单的差分集合相比多五项、少四项。

[cb74699d 的两阶段定价](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cb74699ddac3e2946851f7c0debe2c08f9f8100f/tools/hcsn/erlang_flow_20261224/THEORY.md)是重要的独立扩展，相对主树 54 个变动路径全部命中，30 份匹配源码新增。该模型以两个指数阶段替代确定到期，校准回收值使新债损失本身在停止边界平滑。与本目录的期限组合相比，改变了债权到期机制，也直接约束了可用回收率。两条路径都把普通首达概率与零斜率通道分开。[群体计算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cb74699ddac3e2946851f7c0debe2c08f9f8100f/tools/hcsn/erlang_flow_20261224/population.py)穷举了第一步再取第二步条件期望。原[通信推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cb74699ddac3e2946851f7c0debe2c08f9f8100f/tools/hcsn/erlang_flow_20261224/SIGNAL.md)保留了一般时长的梯度收敛问题。这里按固定提交写出[继续检验的约定](RENEWAL_PLAN.md)，原分支没有改动。

## 第十次复查

2026-12-25 05:13:57 UTC 的[第十份清单](branch_tenth.json)仍为 5,911 个引用、5,886 个不同尖端。主分支 `c85ff8b89`，研究分支 `31af5c359`，多 324 个提交。相对同一基准，17 项差分对应 2,888 份不同匹配源码、21,812,819 字节。与第九次相比，差分集合中五项被替换。

[两阶段分支 12ef25af](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/12ef25af15e40b53b44b277e61d799f670127b4a/tools/hcsn/erlang_flow_20261224)相对主树有 114 个变动路径、64 份新增匹配源码。以下差异影响结果解释。

- [听觉](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12ef25af15e40b53b44b277e61d799f670127b4a/tools/hcsn/erlang_flow_20261224/SPEECH.md)用 16 帧、7,158 条训练、11 号单独验证。双通道直接写入 66.17%，固定 Put 升至 71.07%。本目录[听觉群体](RENEWAL_AUDIO.md)用 8 帧、8,156 条官方训练，另做留人测试，不能跨协议比较准确率或归因于通道。
- [HIA](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12ef25af15e40b53b44b277e61d799f670127b4a/tools/hcsn/erlang_flow_20261224/NATIVE.md)采用 26 位小数、四次平方的条件均值实现。本目录[三入口](renewal.hepta)用 30 位小数、七次平方，把触发概率和真实计数转移分开。两者可独立检查。
- [锁存器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12ef25af15e40b53b44b277e61d799f670127b4a/tools/hcsn/erlang_flow_20261224/RELAY.md)将反馈增益改为 3，在两个矩形内保持记忆。[连续和随机收缩证明](RENEWAL.md)使用 .35。不能把该证明的全局常数搬到锁存状态。

```bash
python -c 'import json, refresh; refresh.audit(json.load(open("branch_tenth.json"))["delta"])' > "$out/branch_tenth.json"
cmp "$out/branch_tenth.json" branch_tenth.json
```
