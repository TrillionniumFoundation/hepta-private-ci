# R372 Tail / Frontier v1 — SOURCE_ONLY

## 目的与状态

本包把一个已定义 joint law 中未求值的 payoff/continuation 尾接到递归 NDU 的端点区间证书。证明包含 chi-square 分组精确性、尾块上下界，以及“一次 lower 证书 + 同一可行 qhat”的 upper bound。风险对手会改变尾权重；本文同时给出 chi 球界和更紧的 optimizer-only O(tau) 界。

新增菜单未执行。MENU 的 40 项是冻结计划，不是通过数。此次只允许源码全文检查与 AST 解析；不导入候选，不运行 sqrt、风险求根、native、模型、训练或 provider。

## 文件与范围

- TAIL_FRONTIER_PROOF_ZH.md：完整 T1–T13、细化、概率误差、递归 STOP/inverse、接受条件和反例。
- tail_bounds.py：有限有理分组、比例提升、尾压缩、给定 exact KKT witness 验证、可行 qhat transport、optimizer tail cap、区间交集。
- frontier.py：有限 DAG 参考，保留 reward/gamma、负 continuation 的区间乘法、STOP、cost 和 outer 次序。
- QUALIFY_TAIL_MENU.py：固定 40 项入口，读取已有 52-case RESULT 的 interior 和 active_face，不导入原风险求解器。
- MENU.json：32 个正向断言、8 个必须拒绝的合同，以及全部固定数据。
- SOURCE_FREEZE.json：所有源码和菜单身份，运行时另传其实际 SHA256。

## 生产接合的明确前件

1. p 必须是同一个 endpoint/state/action 的真实完整 joint decoder law。8 marginal laws 不够。tau 是该 law 的真实未展开总质量，不是 sample 未出现频率。
2. 每个真实 tail payoff 必须被 [m,M] 覆盖；可来自完整 reachable-domain、budget/terminal invariant 或 uniform critic。程序不验证语义标签或 critic 真值，返回值保留外部前件。
3. transport_from_certified_lower 的 lower bound 是外部已认证前件。该函数检查同一个 qhat 的可行性与 penalty 平方 enclosure，但明确返回 lower_bound_verified_in_this_entry_point=false，不把任意数伪装成下界。现有独立审核的 root interval 可以提供生产下界。
4. transport_from_exact_witness 只验证已给有理 threshold 的 KKT 等式，不搜索根；本固定菜单使用这条完整可核验路径。beta=0 单独为均值。
5. frontier.py 对 identity/affine inverse 的有限参考完整实现。生产的非线性真实 h inverse 需要已审核的 monotone endpoint interval adapter，并按 T13 接合 cost 与数值误差。代码对其他 outer profile 显式拒绝；不能悄悄把 nonlinear h 替换为 affine。
6. STOP 不经过 continue inverse。未知动作不是 decoder 概率尾；有限 max 需要全动作 upper，连续动作另需 cover/selection。
7. conditional_mean 是固定 context 权重下的条件目标，不是 single mixed-law NDU。fixed endpoint 的 refinement 不等于 theta 更新。
8. native binary64 仍须既有端点数值桥，或明确把捕获机器 endpoint 定义为目标。本包不把点 jet 冒作整段 Hessian。

## 冻结菜单

共 40 个数学断言，其中 8 个 negative contracts；实际执行后才记录完成数。主要覆盖：

- 两个已有 saved 基点与精确 KKT value/q 区间接合。
- 三原子分组、比例提升、非比例的 chi 正剩余。
- tau=0/1、beta=0、constant tail、坏尾权重提升，以及 qtail=0 时好尾不确定性不影响风险值。
- 尾 [0,3/8] 的真实宽度 13/64，大于 nominal tau-width 12/64；optimizer cap 19/32 小于 chi-ball cap 5/8。
- 负 continuation 的区间乘法、cost 两端、STOP、两层风险与 conditional mean。
- recursive value=11/32，而 flat leaf value=(220-sqrt(1841))/512；仅用平方不等式验证，不计算 sqrt。
- 原未截断风险在不安全盒内的尾单调性反例。
- 8 项拒绝：mass 不归一、尾区间倒置、分组重叠、错误 KKT、错误 penalty、前向依赖、STOP 误用 continuation、负 gamma。

计划 new root search、sqrt、native、训练、模型调用均为 0。给定 KKT threshold 的分数代数验证是实际算术，不计作原求解器重放。

## 一次执行入口

仅需标准 Python 3，无新增依赖。Root 完整审阅并核 SOURCE_FREEZE 实际 SHA256 后，由正常 owner 执行一次：

    python -I -S -B QUALIFY_TAIL_MENU.py \
      --freeze-sha256 ACTUAL_FROZEN_SHA256_FROM_DELIVERY_MANIFEST \
      --saved-result /absolute/path/to/original/52_case_RESULT.json \
      --output /absolute/path/to/new_output_directory \
      --execute-frozen-menu

原输入必须为 204518 B / SHA256 96dc663b492bc7ed3884af1ee0f39322a7c9a8140e7e7394e108ef2eba2540ec；可按 blob 15a2063df5afb8c75b0037afec526979e403b85a 原字恢复，不能重建结果。

沿用既有正常有限算术 owner 的 wall 60 秒 / CPU 45 秒 / 768 MiB / 单文件 4 MiB / 总产物 12 MiB 门即可；本程序不提高资源门。外层 owner 须预存解释器和源身份，以普通文件保留 stdout/stderr 和原失败。候选还会复核全部源码/原输入 before/after，输出目录必须新建，RESULT create-only、fsync、全文读回；primary、integrity、final-write 错误分开保存。

代码不主张 normal-provider qualification；环境资格由正常外层回执证明。旧 52/40 actual 和独立 2930 项保存审计不变。

## 与原目标的距离

本包为大 next-law 和递归 frontier 提供可计算余量，避免必须先求值全部输出，也不要求把 1e19–1e20 的 body Hessian 作为唯一接受门。仍必须有真实 joint law、真实 tail box 和可信风险/outer endpoint 证书；缺少时只能得到条件结论。

新 endpoint 的根 lower 可与旧根 upper 比较，并继续扣既有 retained-policy、部署误差和质量约束项。区间跨零时细化真实尾/continuation，或保持未决。有限演示通过不能宣称整个全模态训练目标闭合。
