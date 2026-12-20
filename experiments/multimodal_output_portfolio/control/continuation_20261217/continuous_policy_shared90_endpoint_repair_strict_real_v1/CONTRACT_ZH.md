# 新修复端点三角色严格实数核验合同

状态：仅静态准备，尚未运行。ROOT 是唯一执行者。该包不预填严格可行性、区间端点、胜负或新的下界；实际运行正常结束并完整接收全部 8 个输出后，才允许更新相应 profile 的已证下界。

## 1. 本次实际输入

修复 producer 的原始正常调用为 session 46215，launch chunk aac26f，终态 chunk 142ecd，exit 0。全 11 件共 2,051,100 B，ROOT_NORMAL.json 为 53,424 B，SHA256 3436576b29e4a1ba6666c911221fda340dc6b724898d786518e02ca3fecd07f2，Git 9e922d09e1b4ce12ea17de238d3b698af1d2b397。该证据只证明实际生产和接收过程完整；其中 new_strict_lower_accepted=false、actual_Torch_law_checked=false 均保留。

新完整 HEADS.f32le 为 19,320 B / SHA256 0653e4a4fb78f392138dd1b98c18785d4298dd1e743caea4db946afbf4761f52 / Git f19d3f423c330c1ba2928b0cf16bc3b23ffadd15。旧完整 HEADS 为 12,420 B / SHA256 851c54499a4f94058f3624672fa49e20799000da82a03514597caab6f2da7600 / Git 1316656cdda9940d383d0543f4bcd693412af0e7。两个 origin 始终分别索引；不能将新头索引错误地用于旧 27 件文件。

| 角色 | 完整候选族内的选择定义 | 实际 origin / index | offset / bytes | 460 B SHA256 |
|---|---|---|---|---|
| A | mean 族中最大 mean | repair_v1 / 3 | 1380 / 460 | 940257de0136ed147af3959d99518aef3b72c14eb39627803a3eda7751036c31 |
| B | 同一完整 mean 族中最大主 NDU | repair_v1 / 3 | 1380 / 460 | 940257de0136ed147af3959d99518aef3b72c14eb39627803a3eda7751036c31 |
| C | 完整 NDU 族中最大主 NDU | repair_v1 / 21 | 9660 / 460 | e74b9c8637ea55f527c4a56596e6f2db00a2a13315009fdb386757bb7f8afde0 |

每族都包含共用 seed、对应原来的 13 个端点和新 21 个修复 trial，共 35 个成员。两个族共有 69 个唯一 origin/index；共用 seed 计入两个族，因此 family membership 计数为 70。所有重复参数、失败 proposal 的显式零修正、强 mean 对照和三个 profile 均保留。A=B 仍运行 A、B、C 三个独立角色，不跳过 B。排序从保存的完整 numeric records 重算，保存数字只决定被检验的角色，不作为严格区间输入。

## 2. 准入与参数来源

先逐字读取并核验原 27 个 strict 输入；原 v2 的 A2/B2/C15 关系仅作为历史数据验证。新 admit 另行绑定修复 producer 的 source、INPUT、ROOT_NORMAL、全 11 件成果、三角色 STRICT_FOLLOWUP、最新已接受的 strict source/INPUT/normal/result，以及修复输入中另四件原始 seed/feature 证据，共 49 个外部输入角色。

对两目标各 3 轮、每轮 7 个固定 trial，严格检查以下参数来源：

\[
\theta_{r,k}=P(w^{\mathrm{carry}}_r)+2^{-k}d_r,\qquad k=0,\ldots,6.
\]

\(P\) 是原始 115 个 F32 系数到 90 个有效参数的精确投影，\(d_r\) 来自保存的完整 90 个 binary64 返回字，或由已声明拒绝原因产生的显式零向量。六个 current binary64 输入须逐项等于实际 carried F32 参数的精确投影。42 个 trial 的 3,780 个坐标关系全部以 Fraction 核对。

新代码还核对所有 42 件最终 F32 参数的原 box4／90 维 hexagon 域、距各自原 full endpoint 的半径，分别保留 pre-RNE 相对 carry、post-F32 相对 carry、post-F32 相对原 endpoint 三种距离。局部 proposal 的内裕量、局部半径和 QP 状态只用于来源一致性；不被解释为 QP 最优性证明或非线性约束的严格证明。carry 验证限定在当前点或已保存为 eligible 的本轮 trial，并核对后继链；它不重新证明数值 Jacobian 或 carry 最优性。

随后对选定的三角色各自重新检查 90→115 精确 midpoint lift、五个动作的 S/u/v/bias/masks 证据、115 个 pre-RNE 分数、nearest-cell/ties-to-even 舍入，以及全部实际最终 115 个 F32 字。A 与 B 的 345 个总参数核验和 345 个舍入 cell 不合并。不存在原 seed 到完整端点的二分、半步假设或旧 q 空间二次 prefix 条件。

## 3. 真正执行的科学菜单

interval_kernel.py 保持原件：22,994 B / SHA256 4d99b028963a3be3fa3b4618c036770d6e104c338300b83607328dd631e3da02 / Git 23acc5a0836c30f120d49f42b137cc8a1a41783b。其原 45 个功能用例的正常证据仍由原完整 pins 绑定。本包不重新执行功能菜单或修改 kernel。

科学对象是固定 677d checkpoint 和原 72 个 feature nodes 下，最终 115 个 F32 参数被视为精确实数后定义的 tanh/softmax law。每个角色完整检查原 32 个 κ 与原 24 个 δ+γ guard，并分别评价 mean、recursive mean variance、implicit cubic q8over9。即使某角色质量不通过，也照常保存其全部三个 profile 的区间；只有全部原始质量门通过的角色才有资格提高下界。

固定菜单仍为 3 个 head、216 个物理节点、1,080 个 tanh、3,240 个 exp menu、103,680 个 Taylor 项、10,800 次平方、9 个 profile cohort、30,720 个 inverse midpoint；概率格 128 bit、inverse 格 80 bit、每个 inverse endpoint 固定 80 次比较。所有核验阈值、精度和菜单见 WORK_BUDGET.json；无精度重试或追加候选。

额外的 provenance 计数只是已存在字节、分数和记录关系核验：27 个继承记录、42 个新 chunk、70 个 family membership、3,780 个 trial 坐标、各 540 个 current/returned binary64 字、44 个缓存最终投影的 5,060 个 F32 字、3 个 followup role、3 个当前 profile 绑定和 3 个新 C 与旧 strict C 的区间差。它们没有新增模型 forward、Jacobian、SLSQP、采样或原始训练。

## 4. 下界、对照与不同计算 law

已接受起点绑定 continuous_policy_shared90_strict_real_v1/ROOT_NORMAL.json，Git 46c215bbd53079c7181d83bd4373553871f81e18，session 32288，terminal de8dc1。主 NDU 已证下界仍是精确分数

\[
6101950862283476080337319 / 9671406556917033397649408.
\]

每个 profile 都从该最新证书的已有下界开始，原始上界逐字保持；更早 ancestral 下界和三个旧 reference 区间完整保留。新下界只取原下界与合格新角色区间下端的最大值。差 \(U-V(\theta)\) 不是 global optimality gap 的下界；报告的严格 gap 仅为 \([0,U-L_{\mathrm{best}}]\)。

每个 profile 保留新三角色对三个 ancestral references 的九个区间比较，并增加新 C 对当前 strict C 的差。C−A 和 C−B 均输出；A/B 字节与独立区间一致后，两差可共享相同区间值。若 mean 控制更强、区间重叠或质量门失败，结果照实保留，不筛去不利比较。没有证明全局最优。

本次严格对象不是 pre-RNE exact90 law，也不是实际 Torch 运算顺序的 F32 law。不能由本次结果推出 fine64、Hamilton16、动态路径全程可行、encoder/backbone 已训练或部署已完成。源码所有相应 closed/certified 标志仍为 false。

## 5. 有界运行与接收

原全进程预算保持：工作 CPU 25 s / wall 40 s，封存 28 s / 43 s，RLIMIT_CPU 30/31 s，alarm 45 s，地址空间 512 MiB，单 CPU、nice≥15、各线程环境 1，单文件 1 MiB、输出总量 4 MiB、Fraction 位数 8192。未设置 HOME、home 或 CODEX_HOME。

49-pin INPUT_FILES.json 实际 17,195 B，超过旧 stdin 16 KiB 上限，故用原有 1 MiB read_pin 限额下的单独文件。INPUT.json 实际 3,238 B，仍受原 16 KiB cap；自身 source、INPUT 和 index 也参与完整后像核对。49 外部输入共 4,897,033 B；含 source/input/index 的完整读取集合共 5,003,132 B。没有扩大任一资源上限。

PROCESS.json 和 RUN.sh 提供唯一明确完整调用。实际输出必须为 ADMISSION.json、ROLE_A.json、ROLE_B.json、ROLE_C.json、COMPARISONS.json、RESULT.json、RECEIPT.json、MANIFEST.json 八件；ROLE 文件含原 HEADS 身份、460 B 参数、精确参数和完整区间。只有实际 exit 0、publication_complete、完整八件字节、全部菜单计数和 source/input 后像同时正常，才允许 ROOT 接受更新。UNKNOWN、限额、I/O 或部分产物保留原件且不更新旧下界，不自动重放。
