# 动态联合反馈有限模型：正常 CPU600 owner 合同 V1

状态：SOURCE_ONLY_UNRUN。本文规定一次未来正常资格运行的包装和审查方法；本包没有调用候选、风险求解器、H 逆、模型、训练或 provider。静态装配及 AST 的实际状态以独立生成的 OWNER_STATIC_CHECK.json 为准，不从本文推断已执行。

## 1. 唯一科学来源与范围

完整科学原件为 Git blob 922896764eace636f923556fffef03c25187d256，213293 字节，SHA256 750b99e260bbdeeccd2a19c5f60bf557b320778eb6aed9ea79a66f5d26769e9a。其 17 成员共 202052 字节，在本包装中全部逐字复制。正式来源 ref 为 fddd47805b0468ac3543df4124255d40fadf2242，目录 research/ndu_portfolio_continuation_20261229/dynamic_joint_feedback_r377/。

主证明 DYNAMIC_JOINT_FEEDBACK_ZH.md 为 20150 字节，SHA256 0cb765442453dd2e0787fa15a704096084af8ad9e2bb0eaa8c0c74de2a715776；SOURCE_FREEZE.json 为 2406 字节，SHA256 7dccedcf93a0e9dd15c6bc87d9cb2aaa4d3cb7737bf7cdfbe9b84bd451d07e2d。原 16 项 freeze 加 freeze 自身构成完整 17 项科学身份。

固定菜单只有 direct_stop 与 two_tick_joint_feedback。两者合计 192 个状态行；后者包含四模态同情景联合事件、共享新 latent、整数硬预算、实际 next-state 核、随机费用及直接 STOP。动作网格、32 位精度、4 个接口拒绝例、递归 NDU/H 次序及既有覆盖界不变。

这是已冻结有限模型的递归目标。它不等于任意 episode 终端 law 的一次性风险值，不证明连续媒体的 encoder 充分性、真实数据总体误差、神经参数全局最优或规划计算免费。不得把 risk-adversary q 当作 output allocation alpha。

## 2. 正常接口与静态装配

唯一资源 profile 为 public-ml-600s-work1g-art32m-v1：

| 字段 | 固定值 |
| --- | ---: |
| max_wall_seconds | 600 |
| max_artifact_bytes | 33554432 |
| max_output_bytes | 8388608 |
| max_work_file_bytes | 1073741824 |

该 profile 来自完整已读 resource_profiles.py，Git blob 0aa43c9a0546e9af93dc305321cdd89f974dd88d，14926 字节，SHA256 c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa。BUILD_SOURCE_ONLY.py 用该固定 schema/name/limits 的排序紧凑 JSON 生成所需 profile 摘要。外部正常 plan、execute、collect、release 回执才证明实际选中了该 profile；entry 内记录 required_resource_contract 不替代正常回执。

没有私有输入，也不绑定账号、endpoint、runtime 或 kernel。由 Root 使用正常可用资源作一次新请求，不接管未知旧 runtime、不重放已提交请求。

BUILD_SOURCE_ONLY.py 的输入是 17 件科学完整原包、既有成功 portfolio owner 完整原包、resource_profiles 原件和本次完整 owner 源码。三个原件先核精确大小及 SHA256。装配过程只复制、哈希、压缩、回读和解析新 owner 的语法，不导入或再次 AST 解析六件科学 Python。

装配生成 RUNTIME_PACKET.json，含未改动的 17 件科学源及 DYNAMIC_BOOTSTRAP.py。排序 JSON 的完整未压缩字节数和全部源字节数各不超过 262144。zlib/base85 载荷有显式大小上限并完整回读；owner 解包也限制最大输出、要求 zlib EOF、拒绝多余数据。最终 DYNAMIC_CPU600_ENTRY.py 不超过正常单 entry 上限 262144 字节。

运行 owner 的工作目录必须是正常新建的独占工作目录。已存在 DYNAMIC_RUN_v1 或任一固定输出路径即失败；不覆盖、不删除原件。受控目录不声称能防御外部祖先目录的恶意并发修改。

## 3. 一次 child 与隔离导入

owner 只启动一次科学 child：

    python -I -S -B DYNAMIC_RUN_v1/source/DYNAMIC_BOOTSTRAP.py --out DYNAMIC_RUN_v1/result

固定 bootstrap 明确检查 isolated/no_site/dont_write_bytecode，固定自己、run_reference.py 与 SOURCE_FREEZE.json 的身份，随后仅把冻结自有 source 目录加入 sys.path，并通过 runpy 运行原入口。保留 -I；没有靠移除隔离选项解决脚本目录导入。

bootstrap 的八个 I/O helper 与父 owner 原件逐段相同。其资源函数仅把 CPU (50,55) 改为 (450,480)，把地址空间 256 MiB 改为 512 MiB；其余 I/O、文件上限和异常收尾语义不变。owner 的十二个 I/O/lifecycle helper 同样逐段保留，capture 只更新固定时限描述。静态 builder 核查这些关系，而不继承父运行的 PASS。

child 的限制为：

| 项 | 值 |
| --- | ---: |
| RLIMIT_CPU soft/hard | 450 / 480 秒 |
| RLIMIT_AS soft/hard | 536870912 字节 |
| RLIMIT_FSIZE | 4194304 字节 |
| RLIMIT_NOFILE | 64 |
| CPU affinity | 一个可用 CPU |
| nice | 至少 15 |

父进程必须已有足够的资源上限才启动 child，不能提高既有 hard limit。没有 cgroup、整个进程树聚合 CPU/RAM 或已终止全部子孙进程的证明。收尾的 killpg/reap 记录仅按实际观测填写。

## 4. 时间先后与未知状态

从 owner 开始计时，准备阶段超过 20 秒则在科学前失败。实际 child capture 截止时间为 min(启动时刻+500秒，owner开始+530秒)。capture 到期后保留已有流、记录失败并执行最多 5 秒的 cleanup wait。owner 在开始后 575 秒作合作式截止检查；正常外层请求为 600 秒。

这些不是四个可相加后扩大的独立科学预算：child CPU 450/480、child wall 至多 500、owner 整体合作式 575、provider wall 600 有包含关系。child 正常完成后还要在余下时间读取全部原件、作保存算术审查并归档。同步系统调用、硬杀、不可写 stdout 或外部断电不由合作式检查保证必定收尾；这类缺件保持 UNKNOWN/FAIL，不推断 0 工作或 PASS。

不自动重试 child。正常 H/CLI exit0 也不单独表示科学成功；provider 的 allocation/ownership/submit/compute 状态须由 Root 与完整本次回执接合。

## 5. 全量空间与产物预算

科学数据最多 6 个 ROWS.partNNN.jsonl，每件至多 4 MiB，所有 ROWS 合计至多 22 MiB；独立 RESULT.json 预留 2 MiB，总科学输出至多 24 MiB。允许实际只产生连续编号的一部分 ROWS。失败时仍收取每个实际存在且可完整读取的有界已知文件，包括不完整 JSONL 和失败 RESULT，不只保留成功候选。

| 原始归档成员类别 | 上限字节 |
| --- | ---: |
| 18 件 runtime source 合计 | 262144 |
| runtime packet 原字 | 262144 |
| owner entry 原字 | 262144 |
| SOURCE_BEFORE/AFTER 合计 | 32768 |
| OWNER_BEFORE_ARCHIVE | 65536 |
| SCIENCE_INVENTORY | 16384 |
| bootstrap 三项 control 合计 | 32768 |
| 全部科学 ROWS + RESULT | 25165824 |
| child stdout + stderr，含各一个溢出字节 | 131074 |
| archive index | 32768 |
| 原始成员总额 | 26263554 |

ZIP 使用 ZIP_STORED、无 extras、成员名 UTF-8 字节数不超过 256、最多 48 成员。固定最大已知成员为 37。header 严格上界为 48*(30+46+2*256)+22=28246 字节，预留 32768，因此 logical ZIP 上限 26296322 字节。

完整 ZIP 只在有界内存中构建，磁盘仅写七个 chunk 槽，不先保留 whole ZIP 再额外复制七份。每个 chunk 至多 4 MiB；实际 chunk 合计仅计一次 logical ZIP 大小。空余槽仍按既有包装写出并列完整映射，不把未用槽误认缺失科学。

外部固定 11 项为 DYNAMIC_ARCHIVE.part000.zipchunk 至 part006.zipchunk、DYNAMIC_PARTS.json、DYNAMIC_OWNER.json、DYNAMIC_CHILD.stdout、DYNAMIC_CHILD.stderr。含 parts 32768、owner receipt 262144、双流 131074 后，总外部产物上限为 26722308 字节，小于 32 MiB。

运行目录内保留所有原成员、七 chunk 和外部控制的合计上界为 52822020 字节；再计正常已提交 entry 的 262144 字节，得 53084164，小于 56 MiB 的 owned-files 门。正常框架自己的其他控制文件在该 owned 求和之外，不能将其称为整个机器的物理空间界。每项实际大小都须通过 new_file、readback 和 manifest，而不只靠上述静态求和。

## 6. 完整保存审查的含义

科学 child 退出后，owner 不导入或调用候选函数。它读取完整 RESULT 和全部 ROWS，并核查：

1. 真正 returncode=0、child 已 reap、双流 EOF、完整 stdout footer，以及 source before/after 17 项等同。
2. 四个原拒绝例按序出现且没有混入风险工作；两个固定 case 的开始、结束、current_case、last_work 与 RESULT 一致。
3. 192 个完整 state、四个网格动作、每个保存 joint atom 的名义 factor product、next-state、整数物理预算及随机费用对应正确。
4. 所有保存 lower/upper risk 的完整 KKT、归一化、区间、截顶值和 original-equality 关系，通过原 7027 字节 independent checker 的保存代数验证。每个风险记录的谓词数为 27+6*n，其中 n 为该记录正概率原子数。
5. reward 在风险值后加入、H 逆在外、STOP 直接返回，逐行次序一致；独立 policy recursion 不偷用 grid optimum continuation。
6. 256 个 grid backup，0 到 64 个 policy backup；若总 backup 为 B，则完整 ROWS 为 202+B，风险/isqrt 原工作为 2B，H 逆为 B。每条 H 的 steps、记录的宽度/盒及总工作关系相容。
7. 三套 source 身份（owner、自有 runtime、bootstrap）以及 bootstrap START/FINAL 与实际 child exit 交叉一致。
8. 所有成功行、失败文件、流、源与控制原件进入完整归档，完整 ZIP hash/CRC/chunk readback 和外部映射一致。

这里重新相乘名义 factor、做 Fraction 关系检查属于保存算术。owner 的新增 risk、isqrt、H inverse、模型、训练调用全部为 0。

原 H backup 只保存汇总 steps 和区间，不保存每个 point 的完整级数 witness。因此 owner 明确记录 H_point_values_independently_reevaluated=false，H_containment_uses_reviewed_frozen_interval_algorithm=true。H 数值包围的数学依据是已经全文审阅且逐字固定的 interval_h.py 和 NUMERICAL_BACKUP_PROOF_ZH.md；不得把 owner 包装成独立重算每个 H 点的证明。

## 7. 失败和最终接受

第一主错误与所有收尾错误分别保存。源码后核对位于 finally；保存审查失败仍尝试清单和归档。缺失结果不表示零风险/零模型工作，未观察到的子进程状态不填成功。未知文件或超过门限的原件列明无法保留项并失败，不静默截短后称全量。

SOURCE_BEFORE、SOURCE_AFTER、OWNER_BEFORE_ARCHIVE 只描述各自写入时刻。bootstrap FINAL 明确是 BEFORE_FINAL_FILE_AND_PROCESS_EXIT，accepted_before_final_write 只有与真实 child exit0、双 EOF 和完整文件回读共同成立时才被接受。

owner 的状态文件也先于最后 stdout。只有最终 stdout 的 PASS、owner 文件完整身份、owner 真实 exit0/双 EOF、完整 11 工件与正常生命周期回执同时成立，才能记本次有限资格完成。receipt-only、phase-only、仅 status 字符串、仅 provider H0、完整源静态检查，都不替代科学完成。

本包不会调用正常 plan/execute/collect/release。Root 审阅后使用独立 request-id 正常提交一次；资源未就绪、所有权拒绝和未进入科学的结果保留原样。
