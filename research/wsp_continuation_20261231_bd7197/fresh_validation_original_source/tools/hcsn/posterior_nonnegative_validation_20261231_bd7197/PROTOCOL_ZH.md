# 固定联合正残差字段的一次新 seed 验证：实施合同

本目录从 R4 历史源码 93a45fc0561cd4c958dfc37cf56e2a69123aa64d 派生独立模块。源代码身份以执行前生成并显式传入的 SOURCE_FREEZE.json SHA256 为准；historical_base_commit 仅表示 R4 来源，new_source_git_commit=null 不冒称新版本已提交。此次实现准备没有生成观察、运行模型、调用 LP 或改动任何候选。

PREDECLARED_PROTOCOL_ZH.md 保留先于候选资格的新 seed 协议原字节，SHA256 dd3cef65b4ae16aeb397dc4babc3ef97ba9abe2bf5bfb3ad0523dde2b9b63886；其中“等待候选”是制定时状态。本实施仅填入随后已通过原 354 条保存行、原 μ、F32 读出包络、两行绝对 RMS L1 预算 4 和独立复核的两个固定字段，不用新数据选择候选或调整阈值。旧 R2/R4 数据仍为已曝光开发背景。

## 字段及准入

统一 --fields 指向 ADMISSION.json，所有资产路径相对该文件。只允许原四数组包、各自携带 parent 与候选的 HCSN 两数组包和 EWMA 两数组包；固定三个资格报告是两份实际 QUALIFICATION.json 及 INDEPENDENT_RECOVERY_REVIEW.json。admission.py 为纯标准库预检，不导入 NumPy、模型、生成器或求解器。它校验全部档案/资格 SHA 与已完成资格字段，避免无来源 accepted=true。contract.load_fields 再校验六个数组的全部 96 个 F32 原字 SHA、形状 (2,48)、小端 <f4、有限性、中心化、新 q 配对及非负有效系数、实际 old24 改变量与原资格 Fraction 记录。原 354 个特征行不在此重放，原 guard 不在此重跑。

| 表示 | parent | 旧固定对照 | 新主字段 |
|---|---|---|---|
| HCSN | hcsn_parent | hcsn_mixed_sign_control | hcsn_nonnegative_residual |
| EWMA | ewma_parent | ewma_mixed_sign_control | ewma_nonnegative_residual |

HCSN 新数组 SHA 为 3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff；EWMA 为 8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e。原数组包 SHA 为 b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade。具体 archive SHA、array key、六资产相对路径及全部资格 SHA 均在 ADMISSION 内，且被 SOURCE_FREEZE 再绑定。两个新档案各含本表示 prior 与 joint_candidate 两键；库存明确允许这两键，并逐一核验附带 prior 的 384 个数组字节与原四数组包对应 parent 完全一致。六个评分角色不因冗余 prior 增加或改变。

字段资格仅针对原保存行与有限字节合同，不预先声明此次新任务、总体分布、NDU 或生产采用合格。旧 mixed-sign 字段保留为已拒绝的固定对照，不改变其旧失败。

## 生成合同与隔离

保持原 R2 tasks.py、model.py、两模型权重与其全部 20 项来源摘要，不引入新 main 的 leased_stem 改动。NumPy 必须精确 2.3.5，x86-64 小端，版本门位于任何 seed 调用之前。普通 predictor 只取得 numeric32 观察，不取得 family、seed、真实 p/h、时长或标签。known_process_bayes 是单列过程参数诊断，未使用真实初始状态或 latent 标签。

SEED_SCHEDULE.json 原字 SHA 为 228c383db28d178223d1a4ade90ca451c2d6715599134f6b855212e7de88ffd9。规则为 seed=2026123100+100000*g+j，g=0..5，j=0..127，镜像顺序 +1、−1；bootstrap 为 2036123100+g，各 2000 次。嵌套整数列表的 canonical JSON SHA 为 f50c12f567b24658a6e7b29a65d4cfecd0434f409ed84f21956d85177541029f。执行先核整个名单和六场景，再从名单取 seed。row_id=2*seed+int(mirror==-1)，以 Python int/至少 int64 保存，最大 4053246455，不能使用 signed int32。

六族仍是 static_iid、markov_iid、forced_iid、static_long_shift、markov_high_hazard、double_switch；每族 128 个独立 seed 对，共 768 对、1536 episode。完全保持 Generator(PCG64(seed)) 的 flips、correct、N×31 distractors 顺序，包括未使用的 flips。镜像对共享底层随机轨迹，统计采样单位是 seed 对而非 1536 个独立 episode。

每 episode 只运行原 ObservationBank 一次；真实 HCSN 零 query 和两次 erase query 保持原时钟。q 在最后真实观察后提取，不做 query hazard 更新。HCSN、EWMA、parent、新字段、旧对照共用同一 q。q 的顺序仍是 p 外 (.6,.75,.9)、h 内 (0,.02,.1,.3)，每个 pair 为 plus/minus。实际分数仍是 F64 features 对 promoted-F32 两行各做点积后 row1−row0，不替换为预合并权重或先相减的 q。

## 比较、消融和门

显式 method_roles 决定角色、表示、参照和消融，不用名称子串猜测。每个新字段比较自身 parent、旧固定对照、unknown_bayes 和 known_process_bayes；旧对照比较 parent 和两个 Bayes；同时保留原 fast/slow、clock_gate、hcsn_equal=sum(margins)/3、last、majority、uniform，以及 HCSN 新字段对 EWMA 新字段的诊断。

五项消融仅对新字段评分：erase_fast、erase_slow、erase_both、reset_belief、erase_both_reset_belief。HCSN 先真实清状态再零 query，EWMA 清对应旧四坐标；reset 使用均匀联合 1/24，不把 q 强行改为全零。清空状态和 belief 后平衡镜像集准确率应为 50%，无需强制分数为数值 0。旧对照不增加状态推进。

两表示 × 六族共 12 个主门保持原要求：两个 static 族准确率变化至少 +5pp，四个 dynamic 族至少 −2pp。256 episode 的精确整数等价门分别是 repairs−regressions≥13 与 ≥−5；代码同时检查与原浮点阈值等价，不加容忍，也不按新结果改门。一次面板结果均保留，禁止选字段、改规则或重试部分 seed。

配对 bootstrap 仅为描述性区间。原逐比较 Hoeffding 半宽 sqrt(2 ln 40/128)；仅 12 个主门的同时 95% 半宽 sqrt(2 ln 480/128)，约 31.0589pp。增加的 Bayes、旧对照、跨表示和消融比较不混入 12 项同时覆盖声明。有限面板通过不等于总体 2pp 非劣或 HCSN 独有优势。

## 独立数值与机械检查

verify 不导入 HCSN、R2 模型、LP 或 SciPy。它按同一 seed 合同重建已有 1536 条观察，属于确定性复核而非新增样本，并核输入、distractor、truth、row_id 和分数列清单。另用已固定过程数学核 known_process_bayes；普通 predictor 仍没有这些参数。

原 Fraction 读出检查不变：48 维保存 F64 feature 与 promoted F32 参数的精确分数，gamma_99 乘绝对项和加 196×2^-1074，覆盖双点积/相减；新主字段、旧对照、parent 与新字段五消融都检查。旧24的 feature 生成未被整个 Core 区间包络覆盖，此界只对保存 feature 行成立。

精确整数 posterior 仍使用冻结 F64 p/h 的二进制有理值、精确 complement、均匀联合先验，不加入末端 query transition；总质量 bit_length≤111N+11。逐坐标检查实际 q 与 exact q 的最大差≤1e−12，保留最大精确差的 hex 分子分母。对于每个新主字段，E_q=Σ|W1−W0|×coordinate_q_error；在同一保存 old24 上检查 exact stored-q score±E_q 与实际判决一致。该理想 q 检查重新用于本次新字段/新观察，不能继承旧候选的通过。最终每表示组合门要求六个有限主门、q 容差和全部主字段 ideal-q 判决稳定，以及机械检查完成。

冷消费重放第一 static 正镜像已有输入，启动新 worker，从相同三档案重新加载：比较 features、q、parent、旧对照、新字段与所有 observation-only baseline；known_process 基线由独审按固定场景另核。冷消费不引入新 seed，不重复消融状态推进。

## 来源与资源、失败保留

待全部文件与独立只读审阅就绪，由 owner 在 source 根运行纯标准库命令：

    python3 -B -m tools.hcsn.posterior_nonnegative_validation_20261231_bd7197.admission --fields /absolute/inputs/ADMISSION.json --write-source-freeze

它只检查文件/资格 metadata 并 create-only 写 SOURCE_FREEZE.json，不生成状态或导入科学模块。实际启动必须带该文件真实 SHA：

    python3 -B -m tools.hcsn.posterior_nonnegative_validation_20261231_bd7197.execute --fields /absolute/inputs/ADMISSION.json --output-directory /absolute/new_actual_once --source-commit 93a45fc0561cd4c958dfc37cf56e2a69123aa64d --source-freeze-sha256 ACTUAL_SOURCE_FREEZE_SHA256

run 保留 --run 和 --cold-inputs 两模式，并额外要求 --source-freeze-sha256；verify 保留 --directory 和 --output-file。execute 是唯一 64MiB 常驻监督器，依次启动一个 960MiB worker；总应用地址空间上界为 1GiB，一 CPU affinity。外部 bootstrap 安装/核 NumPy 后必须 os.exec 进入 execute，不能常驻额外父进程。HCSN_OUTER_DEADLINE_MONOTONIC 从整个 payload 开始计 420 秒，execute 消耗剩余预算并预留 10 秒封存；不会重置外部时钟。

main+cold 共 240 秒、cold≤60 秒、checker≤120 秒、三者科学总额≤360 秒；若依赖准备已耗时，剩余 outer deadline 会更早中止。失败按原身份保存日志、已有行与最后已落盘计数，未完成账不冒充精确总数。没有自动重试、覆盖 actual_once 或放宽 profile。完整科学完成的预定账仍为 252034 次 Core（主阶段 251904、cold 130），122944 次浮点 bank 更新、1475328 次 hypothesis 更新；checker 独立 122880 个事件/1474560 次整数假设更新，不是 Core 调用。这些是计划断言，实际数只从本次结果取。

唯一输出包名 FRESH_POSITIVE_VALIDATION_V1.zip，create-only，最多 32MiB，保留原始成功或失败输出、六资产及准入、源码与所有依赖、实际 SOURCE_FREEZE。没有生产采用、在线 owner 成功或完整 WSP 目标闭合的声明。
