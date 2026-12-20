# 独立求解入口、保存数据契约与新的位长账

本文配套已独审方法 e96401ed638b6f35183fbf2f5e0f81f72aa97a33。源码尚未运行、导入或作 AST 检查；没有新增 DP、LP、exp/log、模型、HIA 调用。ROOT 是唯一执行者和 ref writer。

## 1. 入口与可复用边界

入口为一个独立纯 Python 程序 p50_all_floor_solver.py。其 argv 固定为：

    python3.12 -I -S -B -u SOURCE sourceSHA INPUT inputSHA DATA_ROOT OUT

要求实际 Python 3.12.16、给定绝对解释器路径、隔离／no-site／不写 pyc／无缓冲输出。安装资源限制后，唯一 child 内只执行标准库有理与数据处理。不会 import 任何被保存的旧 operator、旧 solver、interval core 或模型源码；旧 source 仅作原字身份材料。

DATA_ROOT 固定为 .audit_tmp；十个 INPUT 角色分别是 public mapping、feature mapping、保存的 exp cache、旧 baseline certificates、旧 baseline interval、prior admission／manifest／receipt、原 operator、原 v2 solver。完整相对路径、大小、SHA256 和 Git 内容身份写在 INPUT.json。

前八种旧实际原件中的八个对应成员还与 prior manifest 对照；feature matrix 另有独立原件针。这里只重读所需十件，未宣称重收旧 v2 全部二十件或重新验证所有 raw public histories。feature/public 相等 reach 的支持拓扑按实际固定矩阵全量比对。

保存 cache 有 408 个 reward 项，grid=2¹⁹²，原中心 2662452046/2³²。完整 584 叶重新按原 chance 把缓存下／上端点分别加到条件 c−／c+；所有 360 变量、叶 path、合法 STOP、质量和原质量行都核对。没有 exp 调用，也不将旧五次 log 结果当成本次新根的 log。

保存 baseline 的 360 个 occupancy 直接恢复 72 个 D16 表，并核全部 P 不等式、16 份矩阵中的原四底线、保存 baseline 的 quality/cost 与总体 partition 两端点。baseline 只是实际固定点的准入，不是旧 F32 类的 ratio guard 认证。

## 2. 最小函数职责

| 函数 | 输入／输出及必需检查 |
|---|---|
| admission | 十原件 → 16 个固定 block；原 E/minimum/quality 全保留并追加 cap/pair；只读保存数据 |
| local_p50 | 五个有理 cost → A/B 顶点、t 和完整局部非负乘子；五列与 RHS 精确相等 |
| price | 单 block 与四个 λ≥0 → whole-policy、t、14/29 个 equality dual、270 个 local dual、四 λ；全 45 列核对 |
| inverse / basis_state | 五行基 → 精确 inverse、xB、dual、B⁻¹B₀；basic rc=0、实际与形式可行性均核 |
| pivot | 任意严格负 entering → 唯一 lex leaving；固定 B₀，不修改 κ；保存 BEGIN/END |
| solve_root | 先清已有列和 slack 的负 rc，再完整 pricing；只在 t=v 时闭合 |
| final_certificate | 至多五个正基变量 → 完整 45 维 primal、四质量／slack、原所有行的 dual；c− primal=dual |
| global_bounds | 每域八个已闭根按 1/8 求和；同一个最终 primal 的 c+ 只作上界；不计算 log |

pricing 列可违反质量底线，因为这些 floor 在 master 中联合约束。最终混合必须满足原全部四条；不得先选单一 active floor，不使用旧 λ₀=0 或 λ≤65536 搜索边界。

全策略身份是固定动作顺序的完整 45 个 count 词，与 domain/context 一起解释。加入负列前同时检查身份重复和数值列 (a,C) 重复；已存列 rc 全非负时，这两类重复都与“新负列”矛盾。

## 3. 不沿用旧 497 位结论的独立格点推导

固定实际数据给出 D=3377596642099200000<2⁶²，H=1024D<2⁷²，S=2²⁰²。原 source 的位长常数不是本证明的前提；下面从五行 basis 重新推导。

所有 master quality 和 κ 的分母整除 H，且位于 [0,1]；所有完整策略 c−/c+ cost 的分母整除 S，且位于 (0,1]。理由是条件 occupancy 的分母整除 512，原 leaf chance 为 1 或 1/2，保存质量与相应行系数的分母整除 D，exp 端点分母为 2¹⁹²。SOURCE 对每个实际生成列再次核 H/S 格点，不只相信上面的证明。

设 R=diag(1,H,H,H,H)，A=RB。A 是整数矩阵，首行只含 0/1，其余项绝对值≤H。沿首行展开：

\[
0<|\det A|\le120H^4<2^{295}.
\]

对 xB、d=B⁻¹a 和 T=B⁻¹B₀ 的 Cramer 替换列，首行仍为 0/1、其余项仍≤H，所以各规范分子／分母≤295 位。该界包含四个 floor 同时参与的任意可逆五列基，不依赖单 active floor。

令 k_B=S c_B 为整数，0≤k_B≤S。dual π=R A⁻ᵀk_B/S。删除首行的 cofactor≤24H⁴；删除任一 quality 行的 cofactor≤24H³，外乘该行的 H 后同样≤24H⁴。五项求和遂给所有 π 的一个分子界 120SH⁴，分母 S|det A|，各≤497 位。这里数值 497 恰好出现，是上述五行推导的结果，不是从旧两极点算法继承。

一个 reduced cost 用共同分母 S det A 表示，其分子可保守界为 720SH⁴<2⁵⁰⁰。无须先对各 Fraction 做浮点近似。

对完整 DP lift，把 d=c−−Qᵀλ 写成同一 S det A 分母；quality 行分母整除 H，而 λ 的未约分分子带 H，故相消后每个 d 分子<2⁵⁰⁰。子 alias 平均可统一到 2S det A，分子<2⁵⁰¹；局部乘子是至多四倍绝对系数和，分子<2⁵⁰³；子 t 可统一到 32S det A，分子<2⁵⁰⁵。

根 cost 可统一到 64S det A，分子<2⁵⁰⁷；根乘子分子<2⁵⁰⁹；根 t 可统一到 1024S det A，分子<2⁵¹¹、分母<2⁵⁰⁷。alias β、全矩阵目标及同 primal c+ 同样有有限共同分母表示。保守的 1024 位 root guard 因此覆盖这些证书端点；源码仍对每个受检分数结果设 guard，不以此承诺任意消元中间步骤或有限时间一定通过。

八根各自的最终 c−/c+ cost 分母整除 S det A_c。汇总 prior 1/8 的共同分母可取：

\[
8S\prod_{c=0}^{7}|\det A_c|<2^{2565}.
\]

归一后 cost∈(0,1]，故其分子／分母均≤2565 位。源码为全局聚合单独允许 4096 位；不能用单根 497/512 位阈值截断八根汇总。所有整数交叉乘法另设 8192 位 scratch guard。

Gauss–Jordan 的具体中间数值仍逐结果／乘积检查。任何 guard 触发只给 UNKNOWN；这份端点界不是无限资源或运行时间保证，也不回填旧算法的完成声明。

## 4. 已冻结候选预算

| 项目 | 候选界 |
|---|---:|
| domains × contexts | 2 × 8 |
| pricing 尝试准入总数 | 128 |
| pivot 尝试准入总数 | 512 |
| 新策略列总数 | 128；另有 16 baseline 与 64 固定 slack |
| 受检分数结果总数 | 2,000,000 |
| 每根／全局规范分数位数 | 1024 / 4096 |
| 临时整数位数 | 8192 |
| active CPU / RLIMIT_CPU soft / hard | 140 / 150 / 151 秒 |
| active wall / child alarm / parent child-phase wall | 170 / 175 / 180 秒 |
| child RLIMIT_AS | 256 MiB |
| child affinity / nice | 一个允许的 CPU / 至少 15 |
| child NOFILE / 单文件 FSIZE | 32 / 4 MiB |
| child 总输出硬字节界 | 16 MiB |
| 21 个 child 文件 cap 之和 | 14,986,204 B |
| hard total 与 cap 之和的余量 | 1,791,012 B |

“受检分数结果数”是 checked 计数，并非所有算术操作数；Fraction 比较、构造发生在 checked 前的部分、取负、整数／JSON／hash／I/O 不计入该计数，仍受固定结构、位长、CPU、wall 和字节界限制。pricing/pivot 的 attempted 计数在 BEGIN 写入前递增，故是尝试准入数；verified_saved 才表示完整结果及 END 已写入。

child 的 21 件包含 10 个原输入拷贝（合 1,321,948 B）、源码、INPUT、ADMISSION、BASELINE、两个 JSONL、列目录、完整根证书、RESULT、RECEIPT、manifest。QUERIES/PIVOTS/CERTIFICATES 各≤4 MiB；列目录≤512 KiB。所有逐文件 cap 见 INPUT，超 cap 不静默删掉某条证书或改为 PASS。

成功 caps 与规范化 publication 有明确上界；进程被 OS 硬杀、输出 I/O 故障或 final publication 再次资源耗尽时，只承诺保留已写 prefix，不保证 RESULT／manifest 都能产生。正常完整接收还要父 receipt、子 manifest 与原终态共同成立。

## 5. QUERY、PIVOT、终态与异常

每个 QUERY BEGIN 保存 context/domain、basis、四 λ、v、固定 B₀ 身份；END 保存完整 column、occupancy、t、所有行乘子及逐列核验口径。没有 END 的 BEGIN 不计为已验证定价。每个 PIVOT END 保存前后 basis、进入列、实际 xB、d、B⁻¹B₀、全部 eligible ratio、leaving 与原 b，允许独立读者完全复核 lex 比较。

异常可能发生于 append 与内存记账之间。最终 seal 因此从同一 fd 重新累计两个 JSONL 的实际字节、SHA／Git 内容身份及尾部换行状态，核七项 stat、单件／总量界；出现未记账的其它文件则只保 UNKNOWN_PUBLICATION_PREFIX。非空流末字节不是 LF 时直接抛出 incomplete_jsonl_record 并保留原字 prefix，只输出 UNKNOWN_PUBLICATION_PREFIX；被打断的末尾 JSON 记录不得当作完整 END，verified_saved 不因原字已部分落盘而增加。

最终 certificate 保存 basis 列和权重、45 occupancy、四原 κ／质量／slack、相同 primal 的 c−/c+、全部 dual 及 exact objective equality。相较方法稿的 445 个纯 c−字段，同 primal c+ 最多再加 7 个分数字段，即每根≤452 个；实际字节仍必须经过 4 MiB CERTIFICATES cap，位长界本身不保证这个 publication cap 一定够。

EXACT_ALL_ROOTS_CLOSED 只在 16 个完整根、两域八根汇总、全部原 floor 和精确 t=v 都完成时成立，child exit 0。额度／时间／MemoryError／ENOMEM／EMFILE／ENFILE／EFBIG／ENOSPC／EDQUOT 或其他执行异常为 UNKNOWN，child exit 2。明确的数据／证书断言失败为 INVALID_INPUT_OR_CERTIFICATE，exit 1；均不能解释为数学不可行。

RESULT 只按已完成 certificate 数目声明哪些根计算过同 primal c+；未完成根不补 0。已完成根证书可保留，但只要全局步骤或 publication 未完成，总体仍不闭合。程序不写输入；实际输入保证是每件读取时 full SHA＋同 fd 七项 stat 前后相同，没有做整任务结束后的输入全集后像扫描。

## 6. 正常一父一子载体

复用正常已执行过的 launcher 9e2db537e39d1b316dfd6641a58b9093ef7066de，保留 start_new_session、绝对 argv、无 shell child、双流有界读取／SHA、180 秒 child wall、TERM 2 秒＋KILL 3 秒 cleanup、200 秒 parent hard alarm。

新载体只换版本标识、parent CPU hard 161→151、21 件／16 MiB 的新 child manifest schema 和状态核验，并明确缺完整 child manifest 时语义为 UNKNOWN。parent 仍是额外一个进程，AS soft128/hard256 MiB、CPU soft20/hard151 秒；这些是逐进程 rlimit，不是 parent+child cgroup 总限。parent 日志各≤512 KiB，六件 parent cap 合 1,179,648 B，父累计界 2 MiB。

RUN 绑定完整 source/input/path/hash/argv，新 OUT 与 parent OUT 均须不存在；PROCESS 是正常 exec_command 准备请求，作者不派发。source/input 以及正常 carrier 的 hash 均须由 ROOT 全字核验后执行。没有新云配置、H 请求、默认 owner 改动、合并或 ref 写入。
