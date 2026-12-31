# 固定精确仿射结果的单次 binary32 后处理 V1

状态：源码准备、人工静态检查；尚未执行 Python、边界控制、实际归档读取、求解器或模型。只有 affine_rne_postprocess.py 和逐字保留的 round_binary32_exact_draft.py 两份可执行源；没有子 runner、二次资格或后台 monitor。root 负责正常 H durable job、终态、完整进程成本、归档与发布。

## 1. 唯一输入与执行接口

归档固定为 2765970 B，SHA256 efad138bcaa85e86a703eaec5d858499de1b45a1a421741af83ee2e5f248f6aa。已发布 commit a70d423807d68f5ef85ccedc47e8e273e2614922，路径 research/pft_stable_transport_20261230_9712/exact_affine_actual_result_v1/AFFINE_RESULTS_ARCHIVE.zip。实际调用用 root 已观察到的原 ROG 路径，不另下载归档。

命令形状：PYTHON -I -B -S affine_rne_postprocess.py ARCHIVE_PATH NEW_OUTPUT_DIR POSTPROCESSOR_SHA256。PYTHON 由 root 绑定已有 CPython/Linux；本源接受 3.11–3.14，记录实际 sys.version。两源同目录，辅助文件必须精确 2541 B / 59b22bce2744b4e17376f6d386b70095cebb007fe566d32772ce858282b2c456。主源以最后参数的完整 SHA 验证；新输出目录只允许 mkdir 首次成功。不得更换输入、复用已存在输出目录、重试或重派 UNKNOWN。

先装同进程 RLIMIT_CPU=29/30 s、AS=128 MiB、FSIZE=1 MiB、CORE=0、NOFILE=32，固定在当前允许集合的一核，nice 至少15；SIGALRM35 s。root 外层应留有限收尾时间并观察原 durable job，建议45 s；此建议不授权派发。脚本不 spawn/kill 任何子进程，不使用网络，不安装依赖。不导入 archived affine core、NumPy、Torch、模型、NPZ reader。只 compile/exec 已核完整字节的69行 RNE helper。可信边界包括该脚本、标准库和执行环境，不是针对恶意 Python/同 UID 攻击的沙箱。

## 2. 读取、身份与有限解码

归档 os.open 一次，O_NOFOLLOW、regular-file/大小门、单流读、同 fd 前后 stat 和完整 SHA；后续 ZipFile 使用内存 bytes，不再打开或提取归档。核17个名字、stored 方法、无flags/comment和 regular mode，仅读5成员：ARTIFACT_MANIFEST，以及三个硬 pin 的 witness/input/summary、一个由已硬 pin summary.trace_identity 与 manifest 双绑定的 trace。后三个硬 pin：

- witness：2562091 B / d58660df9544790958aafae744da78c4a8e205c7f91305646e53491696b1a51f。
- AFFINE_INPUT：86463 B / 1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316。
- summary：29795 B / 4d3f04e0dd466ede25c686313f518efcd30bc02f4ec05a3a5eb389afe4f28df6。

trace 固定3870 B，但准备阶段只知道完整 SHA 的6f6c0f10前缀，因此不补造完整 SHA；执行时从上述已固定 summary 读取完整64位摘要，要求与归档 manifest 一致并实际核字节。完整归档本身已覆盖 trace 原件。

JSON 解码5次，拒重复键/非有限常量。capsule 的42008 B / 77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8 只base64解码一次；只把前五段解释成数：6400个有限F32字、3个I64行号、36个F64 hex dyadic。末16384 B仍随完整capsule被读取和hash，但不解码其新32 hidden 数值，不进行新32评价。原 NPZ 解码数为0。

成功路径两源码各前后完整读取一次，归档只读一次；共5次显式文件读取。失败会如实保留已发生部分计数，源后读未达到就明确 source_after_complete=false。不声称归档文件使用后又全读了一遍：archive_full_read_after=false。原始输入是已 SHA 核验的内存快照。哈希/CRC与内存 member 解码的额外字节不混成物理磁盘 I/O。

## 3. 精确整数计算与不变量

所有有限F32位值先精确解释为 U/2^149。保护32列在前、teacher12列在后，K=[protect32;teacher12]^T；P是原三行，Y是原KL存储三行；行号固定[0,2502,4797]。36个固定D以原F64 hex精确dyadic解释，指数经门为[-56,-49]。构造 B=PK+[0,D^T]，以共同分母2^298保存整数分子。

程序复现原 problem_sha 的原规范字节序列 K、P、B、Y、dual:none，共6532个约分dyadic；只允许与原context.problem_sha256相等。不是仅检查数学等价，也不是重新求解。rank44、6 RHS、最优性与全部原约束已经由此前唯一实际完成；本次只明确沿用固定 witness/summary/trace 的这些证据。检查原core work906554、最大返回5906bit与已完成状态，不把它们记作本次工作。

对384个绝对 optimum 元素直接调用精确RNE。不得改成“先舍入增量再加P”。输入是规范 Fraction，不经F64。只接受有限结果，任何overflow立即失败；原helper的32768是规范输入bit cap，不是所有临时整数/误差Fraction的bit上界。本例 witness 解析按已观察5906bit cap。精确零只在对应父字本来为负零时保留负零，否则为正零；非零负微量由helper自然产生负零。该符号合同不宣称等同某个未执行Torch cast。

分别计算新存储X、旧Y各132个 R=stored K−B，用整数点积；也重建132个PK。因此三组共50688次整数乘法和50688次整数累加，132次B加法、264次残差相减。新旧两个更新能量各384项，合计768次减法、平方、累加。旧Y的132残差和旧半平方能量逐原witness精确交叉乘法复核，合计266次交叉乘法；解析的规范有理记录共518（384+132+2）。

共同分母表示使每个R分子绝对值<2^563；每个总更新平方能量分子<2^565。程序记录最大这些整数的实际位数并检查相应上限。原问题hash最多8MiB；点积work cap50688前置检查。此账本只含明确登记动作，不等于全部Python指令、Fraction约分/交叉临时整数或所有hash内部成本；总成本必须看真正进程观察。

输出完整新旧132个残差分子、两个精确更新范数平方及半平方目标、新旧相对已知理想目标的带符号差、384个与父/旧Y的逐字XOR及差异数。只有全部新R精确为0时才填 new_optimum_gap_ONLY_if_feasible；不可行时保留null，带符号目标差不能冒称最优性gap。旧Y固定证据为不可行；本次重新核其残差并保持旧gap为null。

new_protected_STORED_residual_le_1_over_5000 只是这些固定hidden上的实数存储点积判据。目标D原先来自F64概率构造，B本身不是已证原生margin。native_gate=null，不评新margin、argmax、EOS、KL、新32保持；新行不安装。更小能量、相近位字或小残差均不能替代原生验收。

## 4. 唯一进程内的22个固定边界控制

不新增资格进程、不运行旧suite。控制输入与预期字由手算固定，分列于实际384次：

0,+0→00000000；1,显式负零→80000000；
2/3,±2^-150→00000000/80000000；
4/5,±3·2^-150→00000002/80000002；
6/7,±(2^24−1)·2^-150→00800000/80800000；
8/9,±(1+2^-24)→3f800000/bf800000；
10/11,±(1+3·2^-24)→3f800002/bf800002；
12/13,±(1+2^-24+2^-80)→3f800001/bf800001；
14/15,±Fmax→7f7fffff/ff7fffff；
16/17,±(Omega−1)→7f7fffff/ff7fffff；
18/19,±Omega→7f800000/ff800000，必须返回overflow而非有限值；
20,分子2^32768和21,分母2^32768必须抛INPUT_BIT_CAP。

其中 Fmax=2^128−2^104，Omega=2^128−2^103。精确18个有限返回、2个overflow返回、2个预期拒绝，共22次入口、20次返回；有限返回另由位字精确解码核value/error。实际384次均单独计 attempted/returned/validated。任何控制失败，后续归档读取/实际转换不开始。

## 5. 落盘、失败、终态与费用

四个create-only输出采用0600的.partial，写返回字节立即记账，再close，最后rename。目录新建成功才写；失败不向已有目录补写回执。每个文件只写一次：

| 文件 | 最大字节 |
|---|---:|
| INTENT.json | 8192 |
| OPTIMUM_RNE_ROWS_F32_LE.private.bin | 1536 |
| ROUNDING_RESIDUALS.private.json | 262144 |
| POSTPROCESS_RECEIPT.json | 65536 |

文件总上界337408 B。脚本stdout JSON≤4096 B；脚本底层未处理异常诊断≤256 B（仅类型，无私有路径），合计≤341760 B，小于1 MiB。标准库/解释器在脚本入口之前的故障输出、H服务日志不伪称受脚本账本覆盖，root保留实际正常日志。没有压缩率假设，没有第二份完整输入/归档输出；输出1536B不是完整model/checkpoint。

成功必须同时具备：正常H所观察的本次Python终态exit0、完整输出文件身份、receipt.completed=true/errors为空、source_after_complete=true、控制22项符合登记、实际384转换和264残差工作到达成功计数、旧残差/旧目标与原witness全部吻合。结果非零残差仍可代表“后处理完成”，不代表原生候选通过。只看先写的receipt或stdout而没有最终exit0不够；stdout短写/输出失败必须判失败。源码只准备，不因某个结果不理想而重跑。

普通异常保留当前STAGE、已完成返回字节/部分counts、已写输出身份及结构化错误；没有raw异常文本或外部路径回传。硬kill、进程启动UNKNOWN、回执写不出、H传输中断由原durable supervisor证据处理，不能补造completed或把未知工作算0，不换key重试。

本进程计时起点在标准库导入之后，截止于最终receipt序列化之前；不含初始导入、receipt本身序列化/写回、stdout最后写、解释器退出。receipt内writes/counts也是该序列化前快照；后续stdout包含更新到receipt写后的counts，但仍不是完整父服务费用。whole_process_cost=null。root应记录正常H已有的完整Python终态及可获得CPU、wall、RSS；没有则留null，不再为成本另开process、二次资格或monitor。源/input read计数是显式返回字节，不是物理磁盘扇区/缓存命中/网络流量。

## 6. 证明与本次结论边界

令每个F32有限值为整数U乘2^-149。K与P都来自冻结位字，因此PK各积在2^-298整数网格；固定D也是这一网格的整数倍。直接RNE绝对Xstar得到Xstored后，程序的整数分子精确等于2^298(Xstored K−B)。这不需要浮点减法、BLAS、torch求和误差假设或重新解线性系统。与旧Y逐项原witness交叉核及原problem规范hash同时校验了符号、行列顺序和原问题身份。

原理想Xstar为精确可行最小范数解沿用已验原证据。本次只能新证明被转换位字的精确残差、能量和与旧Y位差；F32格点上不一定存在精确等式解，存在时RNE也不保证保持等式。原稿的3x=1与(1,2)·x=1反例仍适用。若R非零，不能把Cstored−Cstar当可行gap，也不能仅因它接近0就使用原理想约束证明。

完整理论和原RNE来源为未引用tree51eb06f3fec44335c111fd9218000af78f8d14e3；理论SHA a05c1e876f86960e6125884f050d1585bba126336c8cc338e9d24782be67def4。根已审理论和RNE，当前新增的是这个固定实际问题的一次后处理接线；本准备阶段未读实际witness/数组，也未执行任何控制。保留所有此前成功、失败、UNKNOWN原件。
