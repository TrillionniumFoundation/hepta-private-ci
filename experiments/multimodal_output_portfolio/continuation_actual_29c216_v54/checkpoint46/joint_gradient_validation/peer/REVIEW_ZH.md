# d2bece 联合梯度有限验证载体：独立完整源码审阅

## 1. 结论与所绑定的原件

**结论：ADMIT_CONDITIONAL_SOURCE_ONLY。在本报告实际全文审阅的范围内，没有发现必须修改冻结源码才能执行的确定阻断。** 可以由 root 完成当次源安装、资源和六项审阅标志后，分别执行 producer 与独立 saved reader。这个结论不代填任何安装、运行、数学结果或最终实际准入。

本报告绑定唯一冻结源：

| 原件 | 完整身份 |
|---|---|
| SOURCE_MANIFEST.json | 6,787 B；`d2bece59af5ee9ffa58d9661a88a9f7b9af2dc83c8353616a2b50d3e59fbabe2` |
| SOURCE_ORIGINALS.zip | 213,114 B；`c441dd5ae717d2b50b8f7e5337405931b58c80fb428e45aeded2f75a9b6bc65f`；43 成员 |
| 数学父 MF | `8cd860734a7916d6ecab40a86a6be08f38075dde56ad225e04f1011471b11486` |
| 完整数学父 ZIP | 89,902 B；`4cf21af1dce9f6d24724811d8080b3168101b7596ccc7992a439bbec4432a5ff`；27 成员 |
| carrier 父 MF | `ebd65033322428840ea4910409d4661a01bf715b529abab0b1500f0e0b53419c` |
| 全控制差分 | 50,157 B；`71b1268dba5a932033206fdad96a86b7f52da1e990c3d705e23943d2aaac2bad` |

原源目录：`/workspace/library-files/hepta_private_ci_29c21622_work/ndu_theory/ndu_joint_gradient_validation_v1/source_package`。原交付目录为其同级 `ndu_joint_gradient_validation_v1_delivery`。本次完整审阅读本在 `/workspace/library-files/hepta_private_ci_29c21622_work/runtime_hia/ndu_joint_gradient_validation_peer_v1/readset/`，不修改作者源。

本次完整读过 19 个活跃 Python 文件，共 155,444 B：15 个新增或适配模块 123,178 B，另 4 个原数学模块 32,266 B。19 个文件包括新 producer、八个 saved 模块、HOST_RUN、五个 controls。另全文审阅 PROOF、RESOURCE_PROOF、FORMAL_IO、INDEPENDENCE、README、作者自审、执行合同、全部正式模板和六文件完整控制差分。父数学理论和原四模块在前次 8cd 同行审阅的基础上复核本次接口；四模块在本轮又完整读过，并逐字核同父 ZIP。

独立静态脚本只使用标准库读取字节、ZIP、AST 和 JSON 元数据，完成 888 项记录：43 源成员、27 数学父成员、21 交付归档成员、全部 local/MF/ZIP/CRC/EOF 关系、四数学原字、六 carrier 原字、25 个 Python AST（含六件历史 carrier）、19 活跃读本、安装 normal 和两个阶段 normal、false/null 模板关系。数字是字节与元数据检查数量，不代替下述语义审查，也不是科学断言数量。

**本次执行计数：项目函数 0、模型 0、native 0、数学 checker 0、H 0、云 0、Git 0。** AST 解析和源包字节核对没有导入被审项目。producer、saved、root actual 均为 null。

## 2. 数学对象、梯度和原父保持

### 2.1 固定图的合法域

`data/REFERENCE_INPUT.json` 与原父 3,575 B 输入逐字相同。图有 10 个节点、11 条有向边：4 个 affine 叶子、5 个风险节点、1 个 reset，三维共同参数。参数盒是 `[-1/16,1/16]^3`，continuation 盒是 `[-1/16,1]`，直径 `D=17/16`。两个输入的根使用固定 μ=(1/2,1/2) 的风险聚合；它不是外部线性期望。非叶费用固定且为非正 offset；reset 的费用只扣一次。

原 `math_source/jg_reverse.py::parse`（24–103）和独立 `saved/jvr_model.py::admit`（21–100）分别完整核拓扑、节点字段、概率 affine 行、每列切向和为零、参数盒中严格正概率、固定非叶费用、深度及整个盒上的值域归纳。该准入并非只检查中心点的概率总和为一。根、节点 id、children 顺序和三维参数宽度也受到约束。

对每个风险节点，h>0、β≥0、βD<1，所有 p_i>0，故对真实子值域

\[
S=\sqrt{1+\operatorname{Var}_p(v)/h}\ge1,
\qquad q_i=p_i\left(1-\beta\frac{v_i-m}{S}\right)>0,
\quad\sum_iq_i=1.
\]

于是对固定 p，风险算子对子值坐标单调，且值在子值最小、最大值之间。source 中先取全部下端和全部上端的两次点值，再与已证明的全参数盒范围相交，具有明确的区间依据。它没有把这条 G 的性质外推为含费用、障碍或离散选择的整个程序的平移性质。

### 2.2 q/g、共同参数和 reset

`PROOF_ZH.md` 第 3 节、原 `jg_reverse.py::reverse`（162–191）及新 `jvr_reverse_fd.py::reverse`（9–56）一致使用

\[
dG=\sum_iq_i\,dv_i+\sum_i g_i\,dp_i,
\qquad
g_i=v_i-\frac{\beta(v_i-m)^2}{2S},\qquad\sum_i dp_i=0.
\]

g 只需作为概率单纯形切空间的余切代表；给各分量加相同常数不改变合法导数。q 是值路径种子，不能代替 g。原 affine Jacobian 已表达同一参数对该字段的总导数，另外附加一条未经定义的“物理状态导数”会重复计算。

新 reader 先独立构造 incoming-edge 列表，再汇总共享节点 upstream。`shared_continuation0` 的 request0 直接边和 request1 的 reset 路径都进入总和；不能只保存最后一条边。reset 的子值系数是 1，不能乘 flow 的 4/5。所有 11 条边、全部概率余切、3 个共享参数坐标的累积和原 reverse 表均被核验。

h、β 在本图固定。文稿列出的未来偏导

\[
\partial_hG=-\frac{\beta(S-1)^2}{2S},
\qquad\partial_\beta G=-h(S-1)
\]

由固定方差下直接求导成立，但本轮没有对应的可训练 owner。不能把公式列出当作已在实际 actor 中消费这些种子。

### 2.3 区间种子与有限差分

`jvr_forward.py` 点方差用 raw second moment 减均值平方，与原 producer centered sum 在精确点上恒等；seed 的区间方差仍逐项核 pairwise 表达式。不同 interval extension 往往宽度不同，本源没有把 raw-moment 区间与 pairwise 区间擅称逐字相同。

原 `jg_reverse.py::directional_curvature`（194–218）和新 `jvr_reverse_fd.py::curvature`（59–82）使用同一已证明的全参数线段界。令 P1 为概率方向导数的 l1 范数，V1、V2 为子值一、二阶上界。将现金平移到宽度为 D 的区间后，有

\[
|m''|\le2P_1V_1+V_2,
\]

\[
|(s^2)'|\le3P_1D^2+4DV_1,
\]

\[
|(s^2)''|\le8P_1DV_1+4DV_2+2V_1^2+2(P_1D+V_1)^2.
\]

结合 S≥1，二阶风险界为

\[
\gamma\left(2P_1V_1+V_2+\frac\beta2 r_2+
\frac\beta{4h}r_1^2\right).
\]

一阶的概率项使用切向和零及 g 的振幅上界，因此其 `P1/2` 因子有依据；不是遗漏了一半。原非叶费用固定，叶子为 affine，因此没有遗漏本轮非零费用二阶项。

每个方向的两个步长为 1/256、1/4096，完整 minus/plus 图都重核全部十节点。若整个线段 `|U''|≤B2`，中心割线与中心导数之差不超过 `B2·δ/2`，来自对 `B2|t|` 的积分。这里没有假设第三导数或误称二阶中心差分精度。与反向区间的相交只是必要条件；本包更强的有限实现核验来自完整局部关系、共享边和根端点约束，不能单以八次交集宣称梯度正确。

## 3. Producer 的真实调用范围

`math_source/jv_producer.py::run`（84–180）在原函数外加入观察器，传入原参数并返回原返回对象；没有用观察器再调用原函数一遍。包装的绑定均在 finally 中恢复，成功出口还检查对象身份已恢复。

计数可以直接由冻结输入与静态循环得到：

| 项目 | 固定计数或上限 |
|---|---:|
| `jg_reverse.produce` | 1 |
| 中心及 FD 全图 forward | 1+4×2×2=17 |
| forward 节点 / risk 行 | 170 / 85 |
| shared reverse | 1，完整 10 节点、11 边 |
| 原 Q96 根区间 / isqrt | 255 / 510 |
| 原独立 raw-moment JVP | 4，全 40 节点 |
| JVP 原标量根 / 二分迭代上界 | 40 / 4040 |
| law16 / law_vjp / exposure_vjp / softmax_seed | 2 / 1 / 1 / 2 |
| 确定保存字段负控制 | 8 |

law_vjp 内部的第二次 law16 已显式计入。JVP 调用的是 `directional`，没有再通过 `compare` 隐藏额外四次 JVP。根观察日志是既有返回的保存；第 j 条 JVP 的十条根记录及 stage、index、local_index 被 host 锁定。每项观察前调用 guard，成功必须等于全计数，少执行或额外执行都不算完成。

局部 law/exposure 小表独立于十节点图。它们验证局部接口，不能被描述为四个真实模态编码器、400-state worker 或模型推理。这条边界在 producer RESULT 和 saved RESULT 中都保持 false/null。

## 4. 八个 saved 模块的独立性和全字段关系

### 4.1 数字、根与完整前向

`saved/jvr_words.py` 只接受规范、约分的有理数字符串；每个分子和分母受 12000-bit 帽。数学 JSON 拒绝浮点字、重复键及非有限常量。比较使用规范 JSON，不会因 Python 的 `True==1` 或 tuple/list 自动相等而把字段域放宽。

`Audit.root`（140–158）不求根、不做 root search，而验证 Q96 网格和四个端点平方条件：

\[
a^2\le l<(a+2^{-96})^2,
\qquad(b-2^{-96})^2<u\le b^2,
\]

另单列零上端。条件唯一确定下取整、上取整，不接受任意宽区间。前向 255 个返回和 JVP 的 40 个标量返回共 295 个全部计数消费。reader 中无 sqrt/isqrt/bisection 调用，也不 import 四个原数学模块。

`jvr_forward.py::inspect`（21–74）逐节点核 offset、p、均值、方差、radicand、根、G、q、g 和最终 value；中心图与全部十六个偏移图都核全部记录。`jvr_main.py::inspect`（13–74）最后对完整 REFERENCE_RESULT 字段集、全部 null/false 适用域字段、输入 canonical SHA、全 observer 返回 hash 和本轮 RESULT 做闭合，不只抽 root/value。

### 4.2 独立方向与共享 reverse

`jvr_jvp.py::inspect`（7–80）独立按 raw moment 微分核每个方向：

\[
m'=\sum_i(p_i'v_i+p_iv_i'),
\quad(s^2)'=(\sum_i p_iv_i^2)'-2mm',
\quad G'=m'-\beta(s^2)'/(2S).
\]

它只消费本条 JVP 保存的根观察及子值/子导数，不拿 reverse 的 q/g 来推 JVP。四条十节点记录和全部根的顺序、radicand、返回端点均连回冻结输入。与 reverse 点积的相交不升级为充分条件。

reverse 采用独立 incoming-edge 汇总实现；保存的 upstream 不是不加验证地作为真值使用。完整边、概率种子、共享参数梯度与原表相等后，才建立八个负控制的已验证目标表。

### 4.3 十六原子 law、exposure 与八个负控制

`jvr_local.py::inspect`（20–116）没有重跑原概率多项式。它在中心基 `z_j=b_j−u_j` 上用 16 个矩约束唯一确定 16 质量：空集矩为 1，单点和三/四点矩为 0，二点矩为 `c_ab u_a(1−u_a)u_b(1−u_b)`。每坐标基 `(1,z_j)` 的二点矩阵可逆，张量积也可逆。

导数矩满足

\[
\sum_b(\partial_{u_j}P_b)z_S
=\partial_{u_j}M_S+1_{j\in S}M_{S\setminus\{j\}},
\]

是对基也求导后的正确关系。四个 u 导数列和六个仅作诊断的 c 导数列各有 16 个约束，加质量共 176 个矩等式。仅核归一化或导数列和为零不足，本源没有停在这两个条件。

固定 ordinal/16 种子给出 law 顺序 `(8,4,2,1)/16`，A/I 两项不同，所以项目顺序 T/I/A/V 的置换负例非空。4×5 exposure 的 held、完整驱动种子、share 种子与两类 softmax 余切均逐字段核；温度固定、概率为正。没有把这个实数小表称为 RN64 左折、真实 actuator 或 primitive VJP 的资格。

`jvr_negative.py::inspect`（6–52）核完整八目标、原字段和替换字段，先要求替换确实不同，再使用同一严格关系谓词确认拒绝；只捕获预期 RelationError。八类是 q 冒充 g、删叶子值路径、reset 错乘 γ、覆盖共享累积、μ 冒充初始 G 的 q、删相关导数、遗漏 A/I 置换、重复总状态导数。

这是八次保存关系破坏检验，不是重跑八个坏模型，也不是对任意程序错误的穷尽性证明。其清楚保留 q/g 解析反例和预给 √2 区间的端点平方；没有为这个反例暗中再求根。

## 5. 来源、安装和两阶段生命周期

### 5.1 源码和导入闭包

`controls/desktop_saved.py::source_snapshot`（48–161）完整枚举固定 source namespace，逐文件长度、SHA、fd/path token 与全部目录 token 关联，明确拒绝额外/缺失文件。完整数学父 ZIP、MF 的真实 list ABI、26 个 payload 和四数学映射都核验；历史 carrier 六件与原 ebd MF 的原 pin 相等。仅保存旧源，不继承旧 implicit 的 actual。

HOST bootstrap 在 import 控制模块前核其原字，要求 `-I -S -B`，固定绝对 source 路径，之后显式添加 controls 及本角色目录。producer 的五个数学 import 与 saved 的八个 import 分开；成功时检查所需模块实际 `__file__` 及另一角色未导入。AST 与本轮完整读本未发现需要未随包提供的非标准库模块。

`INSTALL_SOURCE.py` 完整 preflight source ZIP/MF 后才新建 namespace，O_EXCL、完整读回、文件 0444、目录 0555，并 fsync 新根的父目录和新目录链。正常请求的内联 7,415 B installer 与独立源码逐字相同，284,590 B stdin 与 INSTALL_INPUT 原字相同；解码 ZIP 精确等于源 ZIP，低于 1 MiB 正式 stdin 帽。源码安装不启动数学核。安装期间失败可能只有部分只读源和正式平台日志，不承诺安装器自有完整失败归档；不可在同一半装目录盲重放。

### 5.2 Saved 只接受这一次真实 producer

`desktop_saved.py::admit_producer`（346–444）在数学读取前完整保存并核八角色：producer archive、report、receipt、normal、start、status、logs、root collection admission。archive 内固定所有 source、20 个成功 run 原件和 FILE_INDEX；正常 producer 成功档应有 64 成员。每个单件及全 ZIP 原字都有明确 path/size/SHA。

`read_archive`（243–287）逐成员核 STORED、局部头与中央目录、CRC、实际物理顺序、无前缀/无间隙/无重复/无额外尾字节，以及非自哈希的完整 FILE_INDEX。report、receipt、PROCESS、STATE 又独立接回这些实际成员；STATE 的 passed 保持 null，不能被当终态通过。

`lifecycle`（306–343）要求同一 actual job 的 start/status/logs；normal 包含完整实际 stdin；source、role、args、cwd、key、无额外 env、fresh/reused=false 均核。status 必须 succeeded/exit0、output_complete/durable、无 timeout/cancel/automatic_retry。完整 stdout 的 offset/EOF/seen/stored/同步状态均核，且 stdout 必须逐字等于 receipt，stderr 为空。原封套只从保存的唯一 content text 解码，不借 JS structuredContent 的数字值。

root collection admission 另锁七个完整外部原件 pin 和当前 source/job，`independent_saved_reader_actual` 必须仍 null；saved root review 再绑定完整 producer_actual 对象。作者不能用 future template 自动自签。源码安装、producer 成功、root 完整回收、独立 saved 成功、root 最终准入是五个不同阶段。

## 6. 资源、保全和执行前条件

两个数学角色各用独立正常请求：work 120 s、close 最多 60 s、absolute 180 s；CPU soft/hard 90/120 s；AS 512 MiB；FSIZE 64 MiB；NOFILE 64；CORE 0；单个已允许 CPU、nice≥15。H 请求 timeout 210 s、memory 1 GiB、CPU quota 100%。程序明确不把自身 rlimit 记录当 cgroup 证明。

`desktop_budget.py::Budget` 工作 alarm 进入关闭并抛 WorkExpired；关闭 alarm 直接 `_exit(124)`，不会被普通异常保全吞掉。absolute 截止以入口 STARTED 为原点，最终 stdout receipt 写出至退出仍留 watchdog。代码没有自动重试、创建云 runtime、终止其他任务或增加模型调用。

十数学原件单件帽相加是 40,108,032 B，小于总 40 MiB；source 全包实际 417,750 B，小于 1 MiB。根日志上限 12000×512=6,144,000 B，小于 8 MiB。producer archive 48 MiB、saved archive 64 MiB，ZIP 精确预算包含 FILE_INDEX、本地头、中央目录及 EOCD；saved 中保留 producer 原 ZIP 一份，而非只引用摘要。

Store 最多 64 个一层名字，单件 64 MiB、总非退款预留 192 MiB；失败写入不退款。stream 在写前预留整帽；普通原件先 O_EXCL、fchmod0600，fsync 文件和父目录，再完整回读。archive 自身也计入 Store。任何 byte/bit/log/时间帽被触发就是失败，不裁去证据后返回成功。

这些是有限合同与硬约束，不是对 Python 对象开销、Fraction 中间值或目标机器速度的完工保证。位数检查约束被保存和函数返回的有理端点，不能解释为每一条 Python 中间整数乘法从不暂时超过该位数。AS 和实际 CPU/wall 限额仍必须发挥作用；内存不足或截止会保持失败。

hard close 只保留已完成写入/fsync 的前缀和平台日志；流的父目录屏障在 finish 阶段，因此 finish 前的硬退出不能额外承诺目录项在断电后仍持久。未进入 output 目录前的 bootstrap/source/input 失败只能由真实 H 原件解释；source-after、完整 archive 或 receipt 缺失均不能追认 PASS。源前后及 import 检查在正常和可关闭错误路径都保留，没有因为读取失败而跳过准入门。

## 7. 一个非阻断解析范围提示与未闭合项

**JV-N01，非阻断，通用 JSON 文案范围。** `controls/iv_io.py::parse`（23–31）和 installer parser 使用 `parse_constant` 拒绝显式 NaN/Infinity，但没有专门的 `parse_float`；因此不能把它们的错误文案 “Finite JSON only” 解读为通用 JSON 的 `1e999` 也必在解析层拒绝。本次数学 `jvr_words.parse` 明确拒绝所有 JSON float，固定 source/input 身份由全字 pin、字段类型和 canonical `allow_nan=False` 关系保护；PROCESS elapsed 还要求有限区间 `0≤elapsed<180`。本审阅没有找到借此绕过本固定成功门的字段路径，不要求为本次派发修改冻结 d2be。后继若复用为通用 JSON 接口，应单独补 finite-float 解析合同和拒绝例。

仍待真正发生的门如下，均不因本报告而变 true：

1. root 当前完整源审、资源决定和六项 flags；安装完整原件及实际只读 source。
2. 一次新的 producer actual：真实 17/1/4 和局部调用计数、输出 byte/bit 帽、源前后、完整生命周期。
3. root 完整回收 source/数学/正常原件，逐字填写 producer_actual 和 collection admission。
4. 独立 saved 实际进程、295 根见证、全节点/全边/矩关系、八个非空拒绝，以及完整 own source/归档/终态。
5. root 最后实际准入。任何一阶段 FAIL/UNKNOWN 都保留，不用未来字段掩盖。

更广的未证明事项包括：真实 W/encoder 参数导数、keep_live 生命周期、机器舍入 VJP 误差、hard codec 的不可微变化、动态 actor 导致 action/support/topology 改变、可训练 h/β、真实 paid J 与 own-U 双严格端点改善、全局 NDU 优化。DS 当前 forward 与 witness 可以是后续接线对象，但此十节点 affine-data 和 4×5 小表没有执行该接线。本报告也不对尚未完成的最新 main 增量审计作能力结论。

## 8. 审阅原件与可复核交付

本目录保留作者 source_package 43 件和 delivery 23 件的完整读本，完整数学父 ZIP 也随原 source 保留。`READSET.json` 列每件精确 bytes/SHA 与活跃 import；`ZIP_AND_PARENT_CHECKS.json` 给全部成员、CRC、物理偏移和整档 pin；`STATIC_INTERFACE_COUNTS.json` 只做可数的拓扑、调用和 byte 帽元数据算术；`CHECKS.jsonl` 的 888 行与 `STATIC_RESULT.json` 一致。`AUDIT_STATIC.py` 是本次仅字节/AST脚本，不是项目验证器或新的科学 runner。

报告和交付只授权范围内的源码审阅结论。保持作者 d2bece、四个数学父、全部历史结果原字不变；本次不上传 Git、不执行 source、不设置 root flags。
