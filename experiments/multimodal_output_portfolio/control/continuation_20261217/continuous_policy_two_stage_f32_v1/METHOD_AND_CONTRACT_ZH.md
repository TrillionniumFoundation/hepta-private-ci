# 固定 index 3 的两阶段共享 policy：115 词 F32 构造

状态：PREPARED_NOT_EXECUTED。ROOT 是唯一执行者。本程序只从已经保存且独立核验的 index 3 构造一份 460 B policy 参数片；不调用模型、优化器、科学旧源、随机源或实际控制器，不创建完整 checkpoint，不移动 Git ref。

## 1. 固定输入和已经成立的结论

候选固定为 `continuous_policy_two_stage_head_v1/actual_one/CANDIDATES.json` 的 `records[3]`，SHA256 `44b0108d7d47f8b6e39765926ba87043f003f3cd4ca09c35e33d0e3848770bb0`。六条原记录、31/34/35 等历史迭代字段不重写，也不重新选择候选。原搜索实际 `814c88 → 56289 → 8c9138` 正常退出 0；独立只读核验实际 `0e578a → 93371 → 0a12dc` 正常退出 0，40,921 checks / 134,151 个受计数 Fraction 操作。两者均已完成，本次不重跑。

准入读取并绑定独立 REPORT、FINAL、MANIFEST 和 ROOT_NORMAL，核正常退出与完整三原件、REPORT 对原 CANDIDATES 的 pin、index/name/q/tau/32 margins 一致。再核两阶段 exact p、q 的五维归一、`q=(1+11p)/16`、`max(p)≤15 min(p)`、32 margins 非负和 tau 正。此前独立核验已对原 232 E、1832 F、32 κ 和二次式做了完整检验；本程序的简短再读不是新的全矩阵证明。

原 ZIP 固定 670,503 B、SHA256 `74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d`，16 成员声明展开 2,903,455 B。仅解包 layout 1,234 B 与原 policy 460 B；不执行或 import ZIP 内 model/tree。layout 声明原 full checkpoint SHA 为 `677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8`。该完整 checkpoint 本次未读取，后续 caller 必须自己核完整原字。

## 2. 精确实数构造与 F32 的边界

每个阶段取 `ell_i=log(p_i)−(max log(p)+min log(p))/2`，`R_i=atanh(ell_i/1.5)` 或 `C_i=atanh(ell_i/1.5)`。P15 给出 `|ell_i|≤log(15)/2`。已核的有理 Taylor 证明为 `exp(4)>103/3`、`exp(14/5)>720653/46875>15`，所以 `log(15)<14/5<150/53<3 tanh(2)`，从而 `|R_i|,|C_i|<2`。

保存的实际特征为 `(h16,r,1−r,mask4)`，根 r=1、下一阶段 r=1/2。令 `W16=R−C`、`W17=−(R−C)`、`b=C`，其它 W 为 0；精确实数根 preactivation 为 R、子节点为 C，且原每词 box [-4,4] 成立。这是一组真正共享的 115 参数实数构造，不给各 context 各自独立参数。

本次有限实现先把 exact p 转 binary64，调用 10 次 `math.log` 和 10 次 `math.atanh`。它们只是记录了精确机器词的 libm 数值提案，不具有已证明的实数误差界。记录转换后的 p、log p、中心值、logits、R/C、R−C 的完整 binary64 little-endian 原字。禁止把这些浮点数直接称为原 exact p 的实现。

固定舍入顺序为 `W16=RNE32(R64−C64)`、`W17=signflip(W16)`、`b=RNE32(C64)`；不先各自舍入 R 和 C 再相减。其它 W 词为正零。共 10 次 binary64→binary32 RNE，输出中再次核全部 115 个词 finite、绝对值≤4，以及每个阶段权重严格符号翻转。

整数 RNE 的证明：有限 binary64 绝对值写成 `M·2^E`。正规 binary32 令 `k=floor(log2(abs(x)))`，目标格为 `2^(k−23)`；整数商余数比较半格，恰半格时只在商奇数时进位。若进位到 `2^24`，移位并提升指数。小于最小正规数时使用统一格 `2^-149`，允许结果恰为 `2^23`，自然连接最小正规数。原符号保留，零保留符号。本域输入绝对值≤4，不涉及无穷或 NaN 输出。此证明只涉及已给 binary64 值的精确窄化，不证明 libm 或 Torch 算法等价。

## 3. 与实际 Torch caller 的固定接口

输出 `POLICY_CANDIDATE.f32le` 恰 460 B；先 row-major `policy_w[5,22]` 的 110 词，再 `policy_b[5]`。完整 checkpoint 中对应 offset 57088 / bytes 440 与 offset 57528 / bytes 20。JSON `words_le_hex` 是 115 个字符串，每个表示四个 little-endian binary32 原字节，不是十进制数或大端 u32。

`CANDIDATE.json` schema 为 `hepta.two-stage-policy-f32.candidate.v1`，包含 selected_index=3、base_checkpoint_sha256、policy_f32le_sha256、policy_f32le_bytes、policy_layout、words_le_hex、root_q/child_q/root_p/child_p、原候选与独立核验 pins、全部构造中间词。actual Torch probabilities、quality pass、Hamilton pass、recursive NDU improvement 和完整新 checkpoint SHA 均为 null。

后续 caller 必须核原 677d 全 checkpoint、原 72 个保存节点、完整原 policy/counts；只替换这 460 B，全部非 policy 字节原样。以实际 `model.policy` 输出的有限非负 F32 词为 Fraction，先按其精确总和归一得 p，再分别报告：(a) 连续 `q=(1+11p)/16`；(b) 既有 fine64：N=2^60，对 Np 作最大余数、余数降序及动作索引升序打破平局得 w，`q64=(N+11w)/2^64`；(c) 原 Hamilton16。不得把直接舍入 `2^64 q` 偷换为既有 fine64。

fine64 的动作 law 等价仍以每步新均匀独立 64 位输入、不向公开 filtration 额外披露内部 U/T、保持原 physical kernel 为条件；本构造和 saved-node caller 都不采样，不证明真实随机接口已实现。三类 law 各自核原 32 κ 与原三 profile，原三个目标/κ 不改变。实数余量不是 NDU 胜过原 baseline 的证据。

## 4. 资源、失败和出版

固定 Linux CPython 3.12.16，`-I -S -B -u`，stdlib。7 个 pinned 输入（含自源）927,870 B；请求≤16 KiB、单输入≤1 MiB、输入合计≤2 MiB。工作 CPU≤5 s、工作 wall≤10 s；出版 CPU≤7 s、wall≤12 s；RLIMIT_CPU 8/9 s、AS 256 MiB、FSIZE 1 MiB、NOFILE64；单核 affinity，nice至少15，默认 SIGALRM 15 s。CPU 使用进程 CPU；wall START 在 stdlib imports 后赋值，不声称覆盖解释器启动或 imports。没有 cgroup 或独立外层 watchdog。

成功必须正常退出 0 且五件齐全：ADMISSION、460 B binary、CANDIDATE、RECEIPT、MANIFEST。单件≤1 MiB、合计≤2 MiB；exclusive 写、fsync、原字回读、实际长度/SHA/Git blob identity、末端 namespace 检查；manifest 不含自身。输入成功前再次逐字 SHA 核未变。任何不足、数值域拒绝或出版失败保留原 prefix/primary status/reason/counts；不换 index、不缩幅、不换实现、不自动重试。信号强终止或原生 I/O 失败可能没有完整最终件，必须由正常 terminal 决定，不能只信早期 JSON。

## 5. 准备过程记录

作者未执行、import、AST、compile 或测试本程序，也未计算新 R/C/F32 候选。仅对已有保存文件进行 JSON/元数据读取与源文本编写。一次准备性 reader 初误读原 CANDIDATES 容器为 `candidates`，产生 KeyError（工具 chunk ef7d41）；随后完整字段读取确认应为 `records`（fdaaad），源码固定使用 records，未运行任何科学源来复现。原首次 SOURCE Git `05b0391e5e8fa1e54d534c91b4f8e78b5c9c0eb4` 仅有 wall START 元数据措辞不准，修后仅该一个字面改变，数学/预算/调用顺序不变；原 blob 保留。
