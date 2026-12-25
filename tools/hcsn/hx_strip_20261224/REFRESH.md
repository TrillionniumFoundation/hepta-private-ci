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
