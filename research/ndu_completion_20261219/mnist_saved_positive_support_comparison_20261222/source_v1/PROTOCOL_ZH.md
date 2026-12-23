# 保存 post-T 概率的正支持 profile 比较：预先固定协议

状态：SOURCE ONLY 候选。当前只允许源文件读取、AST、字节身份和元数据准备；本比较没有运行。根审阅、源码发布与真实 readback、固定请求齐备后，执行一次有界保存数据比较；不需要另向用户申请许可。

## 1. 固定范围与历史边界

输入是诊断任务保存的 3 个 NPZ，批起点 4320、7680、9280（原批号 135、240、290），每批 baseline 与 edited 两臂的完整 post-T actor 概率。原 seed 均为 7103，baseline 的 c=0，edited 的 c=-10；这是已固定三个原失败批的局部比较，不再挑输入或调 c。诊断完整 MANIFEST、SUMMARY、20 条 BAD_NODES 以及三个 NPZ 逐项固定于 INPUT_BINDINGS.json。

原诊断结果发布 f38bbe57dec146bbc9bfe473cefdaa7ff3dd26ca。原正支持组件资格源码发布 bbdfc9f7ef086c02c5c8c3ac2a090397e0539082，结果发布 08190f03690f4d11077ca7d397142159d42157f5；保存 RESULT cda64c8b…、真实 H 退出派生回执和其全部清单成员作为输入，核 315 cases / 4548 checks / 4863 records、实际 0/双 EOF 及首末身份，不重跑资格。被导入的新组件是 4051 B 的原 positive_midpoint.py，SHA 5d63ea86794c2b275af42c926128bd20e25a400a7440605fa4aa17e62fa74ed8；引用副本必须逐字相同。

原三 edited 批的旧 q52 完整 law 已缺失，96 个输入中只有 3 个输入触发 20 个实际坏节点；其余 93 个是同批缺失，不能写成各自已失败。本比较不填旧 q、不改旧 mask/评分/checkpoint，不计算新叶质量、完整路径概率或新的 CE。baseline 保存 CDF 和 edited 原失败 CDF 只作原件字段保留。

## 2. 三种量及精确数学

原保存的 binary64 向量记 p，不将其浮点求和当作理想归一化概率。独立参照逐项 Fraction.from_float，再计算 P*_i=p_i/Σp_i。P* 是本轮明确的新“精确比例归一化”解释，不能直接替代先前 P 评分。

固定 Q=2^52、K 为原正槽数。原组件先每个正槽保留一格，再用 R=Q-K 的 exact-midpoint 分配；本轮仅调用 compile_positive_midpoint，不调用 select_cell，也不调用旧 compiler。q+_i=counts_i/Q；原零槽必须仍为零。原组件统一 schema 为 hepta.positive-support-midpoint.binary64-ratio.v1。

α=1（K=1）；K>1 时 α=max(1,Q-K)/Q。逐核核 q+≥αP*，精确 TV=Σ|P*−q+|/2≤1−α≤K/Q；不要求 TV 必须小于原 midpoint 的界，也不要求任何新 profile 优于旧 P/q。K=1 要求 q+=P*、TV=0；K=Q 要求每个原正槽恰一格，且 α=1/Q（两者交点 Q=K=1 仍 α=1）。这两个边界已有有限资格，当前保存三分类数据 Q 很大，不能称本数据重新覆盖 K=Q。

每个 mass=counts/Q 和每个整数累计/Q 可被 binary64 精确表示，直接逐序 F64 累加必须等于对应 Fraction，最终为 1；正槽宽度必须严格正、原零槽宽度为 0。所有科学不等式只用 Fraction，不用 float TV 进行通过判定；输出 local_TV_display 只供展示。

## 3. 完整映射、数据读取与检查数

每臂数组为 [32,10,10,3]，轴依次为本批输入 b、初始 token i、T 精修后的 token j、动作 [STOP,T_illegal,I]。flatten 行 r=100b+10i+j；不得把 3200 行当成 3200 个输入。每个 NPZ 只 np.load 一次，每个所需 7 成员只取一次，共 3 次容器解码、21 个成员解码。首末 raw 文件 SHA 复核不再次解码。

遍历次序固定：三个批起点、baseline 后 edited、各臂 flat_row=0..3199，共 19,200 行。每次成功编译有 12 个具名检查，总预期 230,400 个；三个 compiler 逻辑计数（ratio_conversions、integer_divisions、integer_boundary_count）各 57,600。编译尝试与成功返回均预期 19,200、拒绝 0；这些是执行前计划，不是已观察结果。

12 项依次为 table_profile、independent_Pstar、integer_inventory、original_zero_support、exact_dyadic_mass、exact_cumulative_mass、strict_positive_width、domination_and_TV_budget、boundary_K、reserved_residual_inventory、original_bad_node_counts、compiler_work_contract。独立 Fraction 参照不调用 compiler 的比例函数；与返回 weights/total_weight 的归一化值逐项对照。

原 20 坏节点按 (batch_start,flat_row) 全集匹配，另核 input_id/i/j 和原概率 hex；新 counts 预期必须为 (Q−1,0,1)，不得预填。新数据里的其他 19,180 行也全部留存，不按是否“改善”过滤。比较均为已有保存数据后处理，模型 forward、旧 compiler、叶评分、RNG、优化器及 select_cell 的科学调用均为 0。

## 4. 输出 schema 与失败语义

KERNEL_RECORDS.jsonl.gz 保留全部 19,200 行：固定位置、两臂/c、原 p hex/精确总和、P*、新 counts/q+、新 F64 mass/CDF/width hex、精确 TV/α/界、compiler weights/位宽/逻辑工作、12 检查和问题。所有 Fraction 按有符号十进制 numerator/denominator 字符串保存，整数以 JSON 整数保存；解析者不得经 JS Number 丢失精度。原旧 q 缺失作为上下文，不表示新数组是旧结果。

三个 BATCH_<start>.comparison.npz 各保留 id、raw_probability、old_saved_cdf、original_guard_bad、new_counts/new_mass/new_cdf/new_width、local_TV_display、compiled/passed/checks、positive_classes。两臂轴明确为 [baseline,edited]；输出概率/counts 等形状 [2,32,10,10,3]，行级量形状 [2,32,10,10]，checks 末轴长度 12。未编译位置 counts=-1、float=NaN、compiled=false，不能把缺失冒充零概率。

ORIGINAL_BAD_NODE_COMPARISON.json 保留全部 20 条原诊断记录及各自新比较。RESULT.json 给六个批×臂小结、精确最大局部 TV 及其首位置（仅描述，不用于挑选输入）、完整问题/计划/成本。INPUT_IDENTITIES.json 保存首末身份。START.json 保存实际请求和源身份；MANIFEST.json 对输出全部普通文件列 bytes/SHA，自身排除。

声明的 compiler ValueError 记为该行拒绝，继续保留其余固定行；普通检查不通过也保留整行并继续，最后整体失败。源码/输入/形状、不可解析返回、deadline 或 I/O 等致命错误停止后留已完成部分、FIRST_FAILURE 与实际异常；不自动重试、删行、改容差。首次核问题先锁存，最终计数失败不得掩盖它。预 try 的来源/路径失败可能只有外部 H stderr/exit，没有内部 RESULT；不能虚构内部完整记录。最后封存或 stdout 写失败以实际 H 非零为准；内部 passed 绝不能代替进程退出。

## 5. 成本口径及资源界限

单个受 H 管理 Python 进程，无科学子进程。比较只需已有 NumPy 2.3.5 / Python 3.14.4 / Fraction。固定解释器、NumPy 入口、fractions.py 的 bytes/SHA 和版本首末核对；这是这些入口的身份范围，不冒称完整发行版/所有 native 库已逐文件验证。源闭包精确为六件加 SOURCE_FREEZE，引用目录只允许 references；拒绝额外文件、symlink 与源/输入硬链接。

参数 -I -B -X pycache_prefix=<fresh_cache>，禁止 -O，显式检查 __debug__ 与 optimize=0；保留该已用 venv 的 site 入口以找到 NumPy，不悄悄改用 -S。output/cache 为新目录，互不重叠且不能覆盖源/输入/请求/出版收据。实际外部请求：host rog，CPU100%，512 MiB，nice10，120s；内部从 main 入口计时 110s，按固定循环和封存检查合作式截止。H 监督器保留 OS 真实终态与双流；不会用内部异常作外部终态替代。

ledger 使用 perf_counter_ns/process_time_ns。compile_only 的每个窗口仅包原编译调用与异常捕获；Fraction 参照、数组检查、逐行编码/写入、NPZ 压缩、读取/哈希、收尾另列。每个具名窗口互不嵌套；outside_closed_phase_windows_ns 报告未闭合窗口及普通调度/簿记开销，overall elapsed 包含所有窗口，二者不可相加。compiler_work 只是冻结算法声明的逻辑操作计数，不是全部 Python 指令/MAC 或 hardware walltime。

RESULT 的 cost_before_result_seal 截止该结果封存前；最终 stdout 的 cost_through_result_manifest 覆盖 RESULT/MANIFEST 写出与哈希。最后 stdout 写本身、解释器启动/退出、H 调度和传输由外部真实 wall/streams 补足。输入文件首末总读取字节、解码/输出数组数与 payload bytes、compile 次数、比较次数及峰值 RSS 逐项保存；不把逻辑零模型调用当“零服务成本”。

## 6. 执行与来源收据

固定 INPUT_BINDINGS 指定 12 个既有输入，无下载、模型加载或新样本。SOURCE_FREEZE 自身独立 SHA 经请求绑定；出版消费回执要求同 freeze、全部七个文件完整内容/Git blob 回读和真实 ref 的 commit 一致。它是根根据原工具生成的明确派生收据，不称为原工具输出或签名认证。

根审阅与实际出版后，在固定新 owned 根落 SOURCE_FREEZE/receipt/request，按 REQUEST_SCHEMA_ZH.md 的同一幂等 key 运行一次。unknown 只观察原身份；失败保留不自动另 key。成功必须同时满足完整 19,200 行/230,400 检查/20 原坏点、全部来源首末同、输出完整清单、实际 H succeeded/exit0、无 timeout/cancel、双 EOF 完备 durable/terminal-confirmed。已保存 315/4548 的资格只是所用组件的前置，不替代本比较实际结果。

本轮结论只涉及这 19,200 个已保存局部核对新 P*/q+ 的性质。未评估完整路径 TV/CE、selected-only 随机梯度、LHS 联合分布、完整生成质量、MNIST 泛化或生产集成，均不能由本局部结果自动推出。
