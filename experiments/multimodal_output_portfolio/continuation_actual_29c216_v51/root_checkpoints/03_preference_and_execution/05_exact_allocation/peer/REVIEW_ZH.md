# 四维精确配置六案：独立源码与数学审阅

## 1. 结论及准确范围

结论为 **ADMIT_CONDITIONAL_SOURCE_ONLY**。对冻结的六个有理凹二次问题、完整面枚举、独立 KKT/比较验证器、两项损坏见证和有界执行入口，未发现必须修复的数学或调用阻断。不要求修改本次冻结源码。

本结论允许 root 在原固定请求、原六案和原资源界内开展一次资格执行。它不是实际资格 PASS；本审阅没有导入或调用求解器、验证器、fixture、安装器、模型、原生算子、codec 或区间函数，没有 H 启动或 Git ref 操作。未来实际结果、完整返回、终态正常回执及归档仍须另行取得。`JOINT_HEPTA_INTERFACE_ZH.md` 的 J1 联合生成方案是未实现设计，不能由六案资格推成真实 Hepta/NDU 接线已运行。

冻结来源：

| 项 | 字节 | SHA256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 6628 | bb681ca6819e71fb28cc6064ae03a733222fc16c2dd41cd5cc5eaff0c15536a0 |
| SOURCE_ORIGINALS.zip | 130548 | db186b152f60001ad44bf0f5b0a8577b10f7f9c3b5eb50d358a3cf52ece294bf |
| delivery/HANDOFF.json | 4174 | dffe54c9d4ce664b81162e5dab9087a1cb541125601ba2fe113d4fd1a2aec264 |
| 原科学 NORMAL_REQUEST.json | 772 | 44bf697b86d8189336078021ebf42931d3d4a417cecc77820fc230bcfdbbf543 |

本轮完整语义阅读九个 `source/*.py`、两个 `controls/*.py`、THEORY/PROTOCOL/STATIC_RESOURCE/INDEPENDENT_READBACK_PLAN/JOINT_HEPTA_INTERFACE、固定计数、来源范围与正式控制请求。二十份继承原件（含十六 Python）作完整字节和原来源身份核对；不把该身份核对冒称本轮重新审了所有继承模型实现。`METADATA_CHECK.json` 列出全部 41 payload、42 ZIP 成员、27 AST 及原来源的精确 pin。

独立元数据检查实际通过 **290 项**：完整包 SHA、ZIP 每成员 CRC/EOF/字节、精确命名空间、27 AST/compile-only 且零 warning、二十份继承原件、正式 stdin 与源包、安装代码、固定 normal 及元数据构造器参数。没有执行任何被审函数。

## 2. 问题定义与 KKT 符号

固定问题为

\[
\max_{\ell\le r\le u,\ c^Tr\le B} f(r)=g^Tr-\tfrac12r^TMr,
\quad M=G^TG+\operatorname{diag}(d),
\]

其中 (d\ge0,c_i>0,0\le\ell\le u,c^T\ell\le B)。有限盒、非空性和连续性给出存在最优解；Gram 加非负对角给出半正定 Hessian 的负号。这里不需要把 (M\) 误设为正定。

源码的乘子约定正确：

\[
g-Mr-\lambda c+\mu-\nu=0,\qquad
\lambda,\mu,\nu\ge0,
\]

\[
\lambda(B-c^Tr)=0,\quad
\mu_i(r_i-\ell_i)=0,\quad
\nu_i(u_i-r_i)=0.
\]

因此 lower 面要求 `gradient-lambda*c <= 0`，upper 面要求其非负；固定坐标可用两类盒乘子表达任意剩余梯度。验证器的符号与求解器一致。对凹目标、凸多面体，这些条件给出全局最大值证据；没有把 Slater 当作必要前提。等上下界和紧预算可由多面体法锥处理。

## 3. 162 面覆盖、退化与有限完整性

每坐标枚举 L/F/U，另枚举预算 slack/active，故每案记录 (3^4\times2=162) 个尝试。固定坐标只接受 L 表示，其他代码作重复面跳过；F 要求严格在上下界内。预算 slack 必须严格小于 B，active 必须精确相等，因此每个可行点的最小面有对应编码。

对有 free 坐标的 slack 面，解 (M_{FF}r_F=g_F-M_{FB}r_B)。active 面解带预算一行的对称 bordered 系统；最多五维。解算只做 Fraction Gauss–Jordan；奇异系统保留原矩阵和返回并跳过，不做浮点逆或任意正则化。

跳过奇异面仍能找到最优解的论证成立，但需要保留原稿的“最小最优面”条件。取包含一个相对内部最优点的最小维约束面。若其切空间存在非零零曲率方向 (v)，半正定性与一阶驻点使沿该线的目标恒定；有限盒使线段到达更低维面，仍为最优，矛盾。因此该最小面上的切空间曲率正定。slack 情况给出 (M_{FF}\) 可逆；active 情况因 (c_F\ne0)，带预算 bordered 系统可逆。零维顶点另由乘子区间处理。

无 free 坐标的 active 顶点使用

\[
\max(0,\max_{i\in L}\nabla_i f/c_i)\le\lambda
\le\min_{i\in U}\nabla_i f/c_i.
\]

固定坐标不限制此区间；无 upper 项时没有有限右端。源码按该规则选择可行乘子，再独立验证，覆盖 (B=c^T\ell)、固定坐标及退化风险例。tie-break 仅在已枚举最优见证中按 allocation 字典序选一个，不声称求出了所有最优点或连续最优集合的唯一解。

## 4. 六案手算与两个有意拒绝

以下是独立手算的等式，不是运行本包得到的数值。六案 lower 均为零，cost 均为一；具体 Gram/diagonal、upper 和 B 保持原 `cases.py`。

| 案 | 一个最优 allocation | 联合值 | 最佳单轴值 | 均匀封顶值 | 联合减单轴 | 联合减均匀 |
|---|---|---:|---:|---:|---:|---:|
| Q1 内部联合 | (1/4,1/4,1/4,1/4) | 7/8 | 1/2 | 7/8 | 3/8 | 0 |
| Q2 共同风险退化 | (1,0,0,0)，及任意和为 1 的可行点 | 1/2 | 1/2 | 1/2 | 0 | 0 |
| Q3 收益差边界 | (1,0,0,0) | 5/2 | 5/2 | 11/8 | 0 | 9/8 |
| Q4 预算不活动 | (1/8,1/4,3/8,1/2) | 15/32 | 1/4 | 1/4 | 7/32 | 7/32 |
| Q5 上界活动 | (1/10,3/10,3/10,3/10) | 24/25 | 1/2 | 24/25 | 23/50 | 0 |
| Q6 上下界活动 | (1/4,3/4,0,0) | 19/16 | 23/32 | 5/8 | 15/32 | 9/16 |

Q2 的目标只依赖总投入：(s-s^2/2)，预算给 (s\le1)，故它确实测试非唯一且秩亏的最优面。Q4 的逐坐标无约束解 (r=g/2) 用量为 (5/4<2)，预算乘子应为零。Q6 给出同一见证中上界、下界和紧预算并存。

第一负例将 Q1 的预算乘子从 (3/4) 改为零，保持 r、盒乘子和目标值原字；只有 stationarity 应失败。第二负例将 Q4 的报告目标加一，保持见证其他项；只有独立目标重算等式应失败。`experiment.py` 明确要求恰好指定条件为 false，其他七个条件全部 true，没有以笼统异常或 `not passed` 替代两项负例。

## 5. 独立验证器与比较对象

`verification.py` 的导入仅为 `fractions` 和有理表示/计数器 `rational`，不导入 solver 或 baselines。它逐 Gram 行外积重建 M，独立双重循环计算二次型，并检查盒/预算、非负乘子、四项 stationarity、三类 complementarity 和目标相等。算术表示可共享，但最优性逻辑没有通过调用求解器自证。

单轴对照分别解四条轴线，允许选零投入。验证器检查其他坐标为零、可行性以及一维导数在下界/内部/上界的正确符号，再按完整四返回值选最佳单轴。均匀对照是按共同 amplitude 封顶并填满预算或容量的固定规则；它不是另一个总体最优算法，Q4 中即有主动把未必有益的剩余预算填完的情况。文稿和结果不能把它称为“最优均匀策略”。

六案各八个 KKT 条件加十二个比较条件，合计 120 个正条件；六求解返回保留全部 972 面。两负例额外有两项预声明拒绝门。成功路径为 34 个 request/return 记录，42 个 ZIP 成员。这些是静态合同，实际是否完整仍由未来返回核对。

## 6. 执行、资源及失败保全

科学 normal 使用 `/usr/bin/python3 -I -B -S`，固定 root/key、完整 bb681ca MF、create-only `first_exact_v1`；无可选模型输入或附加样本。BUILD_REQUEST 仅核源码并产生这一份请求，不调用资格；正式安装请求使用真实 `stdin`，与 174418 字节 SOURCE_PACKET 完全相同，内嵌安装器与已审 5814 字节源完全相同。

| 界 | 原固定值 |
|---|---|
| 工作 / closing / 绝对 wall / normal | 45 / 15 / 60 / 90 秒 |
| CPU soft / hard；AS | 45 / 55 秒；256 MiB |
| 单条保存记录 / run / archive | 4 / 32 / 34 MiB |
| 源空间 / 单文件 / 文件数 | 2 MiB / 1 MiB / 64 |
| 每 solve / 其他调用 / 总有理算术 | 100000 / 10000 / 800000 |
| 输入 / 中间结果 Fraction 位数 | 256 / 4096 |
| 最大线性系统维数 | 5 |

固定六案的面与位数估计有余量，实际记录和总输出仍有硬计数门；800000 覆盖六次 solver、十八次其他正调用及两次负验证。该计数只指封装的有理四则运算，不是 gcd、比较、序列化或硬件耗时的完整计量。任意可接受表示域内的问题仍可能触及位数/操作/时间上限；本资格没有承诺所有任意有理输入都会成功。

work 到期先锁定并武装 `min(entry+60, now+15)` 的不可捕获 closing 截止，再抛工作异常；重复 close 不延长。成功尾部没有取消绝对 timer，通过全门后以 `os._exit` 退出。CPU soft 转入同一 closing，hard CPU/绝对 timer 到期只保证已经耐久的前缀。

每个已完成记录经过 create-only 写入、文件 fsync、父目录同步和全字节读回后才返回 ACK；full source before/after、PROCESS、RECORD_INDEX 和 ZIP/report 均进入成功闭合。ZIP 全成员独立读回 CRC/字节/hash；源码处理异常、数学异常和 closing 错误不会变成 passed。解算中的当前面/已完成面和计数在异常路径尝试保全；尚未写出的算术临时状态或硬终止之后的完整封档没有被承诺。不会把 `SOURCE_ONLY` 或将来 failure-prefix 成功保存当作资格成功。

## 7. J1 联合 Hepta 设计的额外限定

J1 文档准确区分了共同事件、同一物理 parent 的两 child 与四个不同候选分数的混合。共同两原子噪声的协方差含跨模态交叉项，不能用独立 clock 的对角式替代。每条符号分支共用一次物理推进后让四模态候选实际执行的设想，会改变真实调用和费用；不能从 gain 连续变小推出省掉候选算力。

其隐式二次导数公式正确：令 (D=a+3\kappa y^2\)，则

\[
\nabla^2y=\nabla^2C/D-6\kappa y\,\nabla C\nabla C^T/D^3.
\]

用 (C=\mu-A\tanh^2z)、仿射 z、(\mu\) 凹、(A,\kappa\ge0,a>0,y\ge0\) 及 (\lvert\tanh z\rvert\le1/\sqrt3\) 可得到文稿所述充分凹性条件。去掉 y 的符号或局部 z 域后，不能无条件宣称凹性。共同噪声本身的秩一项，加 cubic 的一个秩一项，也不保证四维或预算切空间上的严格凹性。

该 J1 profile 的 r 范围、固定四模态 support、共同 law、费用与反向链是另一个未来定义；本包没有实现 J1 producer、部署 sampler 或 hard-codec 梯度。六案中联合配置赢过单轴的等式，不证明真实生成质量、速度、自然泛化、动态全局最优或共享 115 参数策略可实现性。

## 8. 后续实际验收

无需为本次六案增加新的科学矩阵。root 可沿原 normal 执行，再按原 INDEPENDENT_READBACK_PLAN 取完整 42 成员、34 原记录、6 解/6 对照/8 KKT/6 比较、两项精确拒绝、完整 source before/after、正常 stdout/stderr/exit 和 closing。该文档目前是读回计划，不能写成已有自动独立 reader 实际通过。

本 peer 的 actual 槽保持 null，所有已存在父版本和冻结源保持原字。源级条件准入与后续真实执行结果分别记录。
