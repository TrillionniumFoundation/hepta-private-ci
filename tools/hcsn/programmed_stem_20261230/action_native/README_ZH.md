# 离线编译七个动作读头

采用相邻 [action_integer](../action_integer/README_ZH.md) 原有的两份完整程序与 8 对拆分程序，不改变 HIA v8 清单、身份字、特征坐标、归一化或原用例。编译器使用公开 [Hepta 固定提交](https://github.com/TrillionniumFoundation/Hepta/tree/632c7a928a762b2de842fed56f4d658ad07ff675) 和 [renewal 分支恢复的 75 件依赖清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1602f81f481a6ffb55f9b751929f290f7c4794a5/tools/hcsn/renewal_organ_20261229/results/hiarestore/hia_sources.json)。审计时从 GitHub 逐项提取并核对标识，四件 ABI 按上游指定布局。这里只发布依赖清单和本次实现。此前验证服务的 unknown、容量故障等原始记录未改。**这项本地工作不授予独立服务验证资格。**

## 验证思路

- [verify_program 与发射入口](probe.py)按 Git blob 编号逐项核对 75 件源文件。完整读出接收四个 u32，拆分读出五个。HIA 将结果平移 12,289，0 留作拒答。核验普通操作数与位置后才运行已固定源。没有外部动作。
- [执行程序](all.py)对 18 个清单分别核对既有 CHECK.json 的来源和用例摘要。让原生编译器对每份程序分别验证、发射和链接两次。比较两次的 Core 标识、对象和 ELF 全字节，从首份 ELF 实际调用 score。C 只负责枚举与独立参考，使用 HIA 原生编译器生成被测分数。
- 2×284 和 16×140 共 2,808 次既有调用通过。同一批样本在不同程序上复用，不能按独立数据计数。[编译摘要](pilot/compiler.json)及[小范围复核](pilot/complete.json)可重放。首轮覆盖一个网页角色 8,388,608 个合法输入、一个安卓布尔掩码的全部 3,794,772 个输入，以及安卓左右两半各自完整的 326,432 和 11,904 个输入。小范围和全量的 compiler.json 一致。后续[全域记录](all/complete.json)的 40 段全部完成。[独立复核](all/VERIFIED.json)重算每段并验证两半的组合与安卓完整汇总一致。两份完整程序各测 3,936,178,176 个合法输入，另有网页拆分 2×50,331,648 和安卓拆分 2×338,336 次。仅此轮枚举共 7,973,696,320 次 HIA 原生调用，不含编译自检、短测和样例。
- [单线程枚举器](enumerate.c)对每个完整网页输入调用两种整核及相应两种拆分核，安卓对每个完整输入调用两种整核，另逐项枚举两侧拆分域。安卓两边分别为 5 个布尔值加 101×101 和 4×93 种计数。两个部分相加须减去一份平移量。两个表的笛卡尔积遍历全部 1,024×101×101×4×93 个安卓输入。加六个网页角色的 6×2¹⁷×64 个输入，合计 3,936,178,176。未对身份不符和所有非法 u32 输入穷举，另有[源级证明](../action_integer/prove.py)。
- [独立检查](check.py)重建每段应有计数、极值与前两阶矩。坐标 i 独立遍历 0 至 mᵢ。令 wᵢ 为其权重，偏置含掩码固定位。均值 μ 为偏置加 Σ wᵢmᵢ/2，方差为 Σ wᵢ²mᵢ(mᵢ+2)/12。计数 N 乘 μ 与 μ²+方差为和及平方和。在布尔掩码分段对每个掩码做一次小规模精确有理计算，再相加。矩核对增强差错检测，逐输入等值仍靠实际回调。硬件损坏、不可信编译器、执行权限和现实语义超出这项证明。

## 复验

在本目录，Linux x86-64、系统 Python 3.12 和 NumPy、GNU ld、cc。依赖根需专用，避免夹入其他模块。按 DEPENDENCIES.json 的 path 从指定提交原样读取，仅在本地写到 deployed 指定相对位置。也可用下方 prepare.py 获取。pilot 为短测，all 只处理尚无持久校验记录的分段。要独立复跑应选全新输出目录。环境差异可能导致 ELF 摘要不同。

~~~sh
set -eo pipefail
w=$(mktemp -d)
python3 -I -B prepare.py "$w/deps"
python3 -I -B probe.py "$w/deps"
python3 -I -B all.py "$w/deps" "$w/short" pilot
python3 -I -B check.py "$w/short" pilot
cmp "$w/short/complete.json" pilot/complete.json
python3 -I -B all.py "$w/deps" "$w/long" all
python3 -I -B check.py "$w/long" all | cmp - all/VERIFIED.json
cmp "$w/long/complete.json" all/complete.json
~~~
