# 补全两处原终止捷径的 C_K：执行前方法合同

## 本次增加什么

本项仅处理已曝光的 iid_17（425 状态）和 iid_60（585 状态）。原 17-world 方案在这两世界直接选根上的共同安全终止动作，因此保存的 K_full 和 eligible_masks_full 均为 null。我们没有这两根的 WAIT 后缀可存活证明。

原 run_viability.py 在已有完整 K 的分支早已使用“BP4 动作在 C_K 内则保留，否则选最小 action ID”。本项复用该规则，只补原 ROOT_TERMINAL 捷径跳过的两个 Boolean 逆序扫描。它不重新运行其余 15 个世界，也不把 BP4-first 命名为新算法。

当前七处多 local-safe 标签中，已有 C_K 表明 iid25/s87、iid43/s9、iid49/s176、ood51/s179 都只能选当前目标；ood51/s81 的 READ 虽局部 safe，却不在 C_K，已有 BP4-first 仍选 WAIT。仅 iid17/root、iid60/root 的 WAIT 还未被完整 K 判定。本项不以任何价值结果挑选第二条策略。

## 数学对象

固定两种原评价法则 l，原状态图、费用、正概率边和保存包络 L_l(s)=max(V_P,l(s),V_R,l(s)) 不变。采用原输出保存的

S_Q(s)={a：a 对两 law 的单步包络优势均非负，且在固定 BP4 B/terminal 下逐状态可能由 Q-only 取胜}。

K 由有限 DAG 逆序确定：

K(s) iff 存在 a∈S_Q(s)，其两 law 全部正概率后继都在 K。

C_K(s) 为满足该后继条件的全部动作。终止动作的后继为空，条件为真。扫描同时保存每个被排除动作的最小坏后继，以及该边在哪些 law 中为正。所有法则的支持分别提取，再只为 K 构造并集；并集不是概率法则。

固定策略选择：在根的支持闭包内，若保存 BP4 动作属于 C_K，则保留；否则取 C_K 中最小动作编号。无 terminal-first 捷径，不强制 WAIT，也不在结果失败后换动作。闭包外保存原 BP4 动作。

## 为什么逐 law 的根保证成立

保存的每个所选动作都满足 T_l,a L_l−L_l≥0。所选策略的正概率后继留在所构造的闭包中。对每个固定 law 单独作有限 DAG 的逆序数学归纳，即得 V_pi,l≥L_l；此处是引用证明，不重新数值计算 V。

原 fixed_value_core.prepare_law 实际要求每条边 i<child，且 child.tick=parent.tick+1；tick 范围为 0..6。原 run_audit.law_graph 同样要求 tick+1。因此该有限展开图里的 Reset 不引入循环。

若未来改成可回到同一时间状态的无限 Reset，closed K 本身不足以推出总收益下界。还必须证明吸收/有限期望终止、共同 Lyapunov 下降条件，或使用单调收缩的折扣算子。零收益自环可能满足 T L=L，却永不实现终止价值。这一无限期结论不属于本次。

即使支持切换仍留在 K，也只声称每个原固定 law 各自的包络下界；不声称逐步切换 law 的混合回报超过两个不同包络。

## 实际输入与来源

输入为原六成员世界 TAR、原完整 ENVELOPE、原 SQ 终止捷径计划/uint8 policy、以及已验证 2272 H 的身份表。准备阶段已逐文件重读 size/SHA，两个原世界 TAR 来自此前已恢复的本地副本，没有重新生成。

原世界源/图：
- frozen five-endpoint fresh128 的 INPUTS.private.json.gz 与 WORLD_RESULT.private.json；
- 17-envelope 既有 exact 优势和 mask；
- fixed_value_core.py 为已执行原件，Git blob 7f1e94cfa3d78188ea6127893acde8cd15fac72e，SHA256 b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314。

所有字节身份见 PROTOCOL_FROZEN.json。完整保存的模型参数及 H 不作为此 Boolean 作业输入；只读取 2272 行身份表，确认这两个世界当前只有 root 的 H 已捕获。

## 预算与阶段边界

- 两个新 Boolean passes；1010 个 Boolean 状态更新；最多 6060 个 Boolean 动作测试。
- 两 law 分开校验，最多 4 张原 law 图、16104 条原边记录；该边上限沿用已经通过的完整 17-world 原预算，实际只取其中两世界。
- 最多 2 条完整 abstract policy；共 1010 个 uint8 policy words。
- 最多 2 次 switching-support 闭包遍历、4 次原 fixed-law 支持遍历。
- 对已有 rational advantages 只查符号并保存 witness；不调用 backup、不递推新 value。
- 0 Actor、0 head、0 H、0 value DP、0 solver、0 梯度、0 native、0新世界、0随机数、0权重。
- 同一进程：硬 CPU 10 秒、共享 wall 20 秒、AS 512 MiB、冻结单 CPU affinity；限额先于输入校验。启动前 /tmp 至少 32 MiB，输出最多 16 MiB。
- 唯一 execution root 和 create-only claim；失败保留，不换身份自动重跑。内核 SIGKILL 时可能没有 Python final receipt，必须保留外层真实退出记录，不能声称完整落盘。

先保存全部新策略、K、C_K、闭包和所需新 H 身份，再输出结果。没有未来 value DP，因此不存在按新价值挑策略。原 2272 标签、99 支持不可行证明、原候选和生产模型均不修改。

## 如何进入后续阶段

结果只能说明两条抽象闭合策略及其原 law 下界。BP4-first 逐状态减少对既有动作的任意改动，但不最小化权重距离，不保证共享 147 维 Q 可分，也不最小化根可达改动总数。

若新策略字节与原捷径完全相同，不重复拟合同一已证明不可行标签。若有不同策略，先冻结对其余 15+111+161 世界保护合同不变的新标签版本；只提取新 fixed-law 根闭包中缺少的 H，单独审阅捕获；随后才可提出新的共享权重可行性问题。不得把本次 Boolean 可行性当作神经网络已修复。

switching-support 闭包和两个 fixed-law 闭包均保存；未来只要求两个固定 law 根保证时，最小 H 需求应取两 fixed-law 闭包的并集。不得把跨 law 混合路径当成某一原固定 law 的实际概率路径。
