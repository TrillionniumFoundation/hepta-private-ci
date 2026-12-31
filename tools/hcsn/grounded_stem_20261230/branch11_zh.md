# HCSN 具名分支复查与两个整数读出反例

原清单的 264 个名字全部找回，260 个提交号相同，4 个向前移动。另有本研究分支，合计 265 名、265 个不同提交号。分支数不代表架构数。对新增研究的判断以固定提交的代码、文档和已记录实验为依据。本包独立执行了清单重建和整数反例，未重跑仓内模型、设备或 HIA。

## 对象与时间

- [旧清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/555700258f7ea8d355527baa56e90ee109349629/tools/hcsn/grounded_stem_20261230/hcsn_heads.tsv)的读取版本为 `555700258f7ea8d355527baa56e90ee109349629`。该提交沿用了更早的清单。其提交时刻是观察窗的终点，并非当时实时采集 264 个头的时刻。
- 11 小时窗口为纽约 2026-12-30 09:54:15 至 20:54:15，即 UTC 2026-12-30 14:54:15 至 2026-12-31 01:54:15。组织内按 `HCSN` 和 `committer-date` 检索命中 28 个提交，均在本仓，其中 7 个是较早的成本与重置分卷，21 个在旧主线审计截止点之后。该索引对非默认分支、无关键词或未索引提交没有穷尽保证。
- 本轮按 `org=TrillionniumFoundation` 枚举到 37 个可见仓库，其中 14 个公开。[早期审计](AUDIT_ZH.md)的 41 是当时的 37 个组织仓加 4 个个人仓。本轮未重新统计个人仓，也没有证明两次的 37 个对象逐一相同。以下分支表只针对 `TrillionniumFoundation/hepta-private-ci`。
- 分支名按 `hcsn` 分 100、100、65 三批读取，再用 GitHub REST `git/matching-refs/heads/<前缀>` 核对提交号。16 个前缀见下。对返回的 `refs/heads/` 名字再做不区分大小写的 hcsn 过滤，去重后与三批名称集合相同。请求依次完成，期间分支会移动。这里保存一次观测的对象号，不能还原所有推送时间、曾被删除或短时存在的分支。未检查全部无关键词分支的源码。

```text
research/hcsn-   audit/hcsn     codex/hcsn       diagnos
docs/hcsn        evidence/hcsn  feature/hepta-hcsn
fix/hcsn         fix/hepta-hcsn hcsn/            integration/hcsn
integration/rust-consolidation-hcsn  qualification/hcsn
repair/hcsn      research/ndu-hcsn   research/perc2-15-hcsn
```

[增量表](branch11_delta.tsv)只存变动和新名，新增的旧值记为 `-`。下表时间取提交元数据 UTC，日期均为 2026-12-31。相对旧清单的提交数可跨越 11 小时窗口。三个达到 300 路径上限的比较只采用提交数，不以该路径数充当完整变化量。

| 分支简写 | 旧头 → 新头 | 新头时间 | Git 比较 |
|---|---|---|---|
| integration | [ca663ac4 → 7b724cd0](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/ca663ac4129664ca461af0fa2b94c23b9578dce0...7b724cd03c2ee783297ee8ede8ec1a0e5fafc430) | 00:51:28 | 前进 74，路径达上限 |
| razr-gles | [3c6601d5 → 744632a5](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/3c6601d5795cda3c6b44733ef306b397bd84b662...744632a5ea7e4d5d061648a31178559ce2d490e3) | 01:51:16 | 前进 6，187 路径 |
| programmed-stem | [fad954b4 → 3260713b](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/fad954b410ee4e7e320c9e6880d1243e584e5a3a...3260713bfd210f6342bfaa5b68a0b72527c7b74a) [→ b6232894](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/3260713bfd210f6342bfaa5b68a0b72527c7b74a...b623289436e88643a4cb8d584b95b3aca42c1876) | 01:59:03，窗后 288 秒 | 首段前进 282，路径达上限。再前进 2，14 路径 |
| renewal-organ | [d1a65ca6 → b83906af](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/d1a65ca6371b3cbb6a524273333fc04778cd1564...b83906afa3f2b0be757b83253b1f5af2aa99b73f) | 02:00:23，窗后 368 秒 | 前进 248，路径达上限 |
| grounded-stem | [653bae6c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/653bae6c96f62fc700f96d4ba8523f3ddb7c3374) | 仅取引用 | 本研究分支在旧表中缺席，不据此推定创建时间 |

## 对架构选择有影响的变化

**核心重写需要区分可逆重参数化和一般编辑。** [joint_replay 的程序与报告](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b623289436e88643a4cb8d584b95b3aca42c1876/tools/hcsn/programmed_stem_20261230/joint_replay)中，`operator_edit.py` 从 1B 逐址解码出 37,380 个 F32 和 30 个 F64 参数的小细胞。残差乘对角符号矩阵 $D$，输入和层输出左乘 $D$，依赖残差的预激活矩阵及读出相关列右乘 $D$。平方和不变且 $D^2=I$，谱速率加倍并将外部间隔减半时，合同内记忆及补偿后的读出可逐层归纳。刻意改变的正回执分数不改善分类。1B 在该实验中提供载荷，逐事件前向在小细胞上执行。

若新特征 $X$ 确有线性目标 $W_*$，最小改动解满足 $W-W_*=(W_0-W_*)(I-X^+X)$。16 行新特征校准误差仅 $3.99\times10^{-8}$，504 个同源留出事件却全超差。追加 120 行、秩 71 才恢复这组目标。`stability.py` 计算校准矩阵 $Z$ 到查询 $Q$ 的最坏逐项噪声增益 $\|QZ^+\|_\infty$。71 维全开为 64.3275，限定为回执、空标志和常数时为 1。选择可写子空间要同时检查可达性与噪声增益，不能仅按校准残差准入。

**保持符号不足以保持决策。** [joint_precision](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3260713bfd210f6342bfaa5b68a0b72527c7b74a/tools/hcsn/programmed_stem_20261230/joint_precision/README_ZH.md) 的 1B 全 F16 存储重载为 F32，2,723,840 个投影位零翻号，原门限下仍只有 24,117/97,280 个合法地址可读。66,560 个空地址均超静默界。逐张量 I8 校正后首批 39 个全层探针都过，全部投影却漏 5 个地址，补做全层后重现。逐列定标修复了该批。全域投影与全层抽测必须分开。

**角色先于读出。** [quantity_roles/ambiguity.py 及报告](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b623289436e88643a4cb8d584b95b3aca42c1876/tools/hcsn/programmed_stem_20261230/quantity_roles)中，同问设备 J 的剩余空间，写入发生在 J 或 K 时得到相同求解输入，真实答案分别为 623、640。两例等概率时，仅从该压缩状态非空作答至多对一半。应保留事件与目标是否同源的信息。另编 216 题里，等价直接规则与 1B 主臂答案完全相同，英语净分为负。[renewal-organ 索引](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b83906afa3f2b0be757b83253b1f5af2aa99b73f/tools/hcsn/renewal_organ_20261229/RSI_STATUS_ZH.md)另记 SQA 整段 286 增至 301/1,809，仍损失 5 个旧正确段，普通位移算术同输出。两类证据均需保留等信息基线和逐例退化数。

**原生与设备边界。** [Joint9 审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b724cd03c2ee783297ee8ede8ec1a0e5fafc430/research/hcsn_joint_execution_20261230/hia_numeric/ROOT_REVIEW.zh.md)给出 $S=2^{31}$ 的保质量舍入一步 $L^1$ 界 $40/(9S)$，外层连续时间马尔可夫链仍需计初态、核量化和 Poisson 尾。文中 130 与 4,052 次调用是执行前计划。[手机记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/744632a5ea7e4d5d061648a31178559ce2d490e3/tools/hcsn/mobile_razr_20261227/ACCEPTANCE_018_20261230_ZH.md)有三个指定备忘录读回任务和 12 次真实业务输入的 NPU 并行比较。业务状态仍取 GPU 输出。京东搜索、携程查询、NPU 独立提供业务状态均待验收。

## 两个可独立复算的反例

依据 [history_route_split.cpp 及分段推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b83906afa3f2b0be757b83253b1f5af2aa99b73f/tools/hcsn/renewal_organ_20261229/results/capsule/HISTORY_ROUTE_SPLIT_ZH.md)构造。四行、宽 1,024，只有第零行偏置 $b$、首系数 $w$、输入首项 $x$ 可非零。其余行和两个排序零锚均为零。令 $Q=2^{24}$，$M=\lceil Q/25\rceil=671089$，每行即使掩蔽也先验分数在 $[-4Q,4Q]$ 内。当前行启用且分数至少为 $M$ 才会获选。分数除法向零截断。

分解 $w=64H+R$、$x=4096h+r$，余数取 $-32\le R<32$、$-2048\le r<2048$。精确分子 $N=Qb+wx$，高位分子 $T=Qb+2^{18}Hh$。由 $N-T=Rx+64Hr$，沿用原式的保守全宽半径

$$
|N-T|\le 32(4096|h|+2048\cdot1024)+64\cdot2048|H|.
$$

把两端除以 $Q$ 向零截断。区间无法证明合法时先补算。已知合法且掩蔽或上端非正时可忽略该行，区间为单点时可直接使用，其余情况补算。取 $x=Q$ 即得两个差一整数单位的例子。

| 启用 | $w$ | $b$ | 高位分数 | 精确分数 | 只用高位 → 依约补算 |
|---|---:|---:|---:|---:|---|
| 否 | 1 | 67,108,864 | 67,108,864 | 67,108,865 | 拒答 → 输入无效 |
| 是 | −1 | 671,089 | 671,089 | 671,088 | 选择第零行 → 拒答 |

[脚本](branch11.cjs)用 BigInt 复算上述两例，并遍历 21 种系数、10 种输入、20 种边界偏置和两个掩码。8,400 例中纯高位法改变 475 次判断。保守区间触发 4,800 次补算，最终零差异。这里只核合法性和选择，未检验原生执行、稠密输入全域、完整分数、速度或动作授权。网格集中在临界点，不能用作错误率估计。

## 离线复核

在此目录用 Node.js 18 或更高版本执行。只读两个表，结果写标准输出。默认输出与 [固定摘要](branch11.json) 比对。`--table` 输出按 ASCII 分支名排序、带表头和末尾 LF 的全表。脚本内先检查旧表 Git blob、两份输入 SHA-256、旧提交号与唯一性，再对全表检查 SHA-256 和计算出的 Git blob。全表的 Git blob 仅表示可重建字节的对象号，未声称该对象已单独提交。离线复核不查询当下远程引用，摘要也不证明引用在同一瞬间存在。

```sh
set -eo pipefail
sha256sum -c branch11.sha256
node branch11.cjs | cmp - branch11.json
node branch11.cjs --table | sha256sum
```

全表应为 22,616 字节，SHA-256 为 `faf06e184598ae632468812683f4954e389b861e3fd37d95292ef0ff5aa64215`。本轮在 V8 以只读内存接口代入两份表和摘要函数，检查了重建全表与按前缀独立取得的 265 项逐字节相同，并对输入截尾、旧提交号改动、差分改动和多余空行作拒绝测试。未在本轮调用主机上的 Node、编译器或设备。
