# 标量仿射 NDU 固定 20 例：独立本地 owner

## 1. 范围与不变原件

本包只为已经静审的标量仿射 NDU 组件添加一次性本地进程 owner。13 份原源码、证明、手写 oracle、原审查与读回文件保存在 upstream/，逐字不变。三个实际定义模块是 exact_affine_planner.py、scalar_affine_ndu.py 和 fixed_scalar_cases.py。目标函数、4096-bit 输入接受上限、原 20 例及其预期均不修改。

这不是 HIA/native 实现，也不借用原 24 或 18 例的实际成功。新的 execution_id 为 wsp-bd719729-scalar-affine-ndu-fixed20-local-v1；新根为 /dev/shm/bd719729_wsp/scalar_affine_ndu_fixed20_local_v1。原目录保持原字，所有模板仍 false。作者只编写源码与静态元数据，不运行 fixture 构造、规划、根式比较或 F32 解码。

## 2. 实际入口和前置门

Root 独占实际数值执行。先取得本 owner 的独立 source review，再在同一个名义 CPython 路径下创建独立的新进程运行 source/prepare_environment.py SOURCE_FREEZE_SHA256。命令必须使用 -I -B，且 optimize=0。metadata 只核源文件并导入列明的标准库来绑定身份，记录名义解释器及解析目标、版本、Linux 平台、CPU affinity 和运行时文件 SHA；不导入任何目标或 fixture 模块。

metadata 自身受 8 秒内部直接退出触发器、CPU soft/hard 5/6 秒、AS 256 MiB、单文件 1 MiB 和真实独立 10 秒外层约束。它最多列 64 个运行时关键文件、总计 64 MiB，显式读取累计不超过 144 MiB。实际 20 例运行必须使用 metadata 中同一名义解释器、同一关键文件字节和 CPU。不得根据 metadata 内部完成文本替代外部退出码。

Root 在 metadata exit 0 后 create-only 写入真实 INDEPENDENT_SOURCE_REVIEW.json、EXTERNAL_LIMIT_BINDING.json、ROOT_ADMISSION.json；所有引用以绝对路径、bytes、SHA 三元组绑定。外层从目标进程创建覆盖到退出，固定 10 秒，不允许自动重试。不能把 timeout 工具名称或已有成功任务当成本轮实际外层绑定。运行请求为同一名义 Python -I -B source/run_once.py ACTUAL_ROOT_ADMISSION_SHA256，且 actual_once 必须不存在。

## 3. 同步进程和依赖身份

owner 自己就是单一新 CPython 进程，没有额外 worker、服务、lease、模型或 H 进程。进程最前安装 SIGALRM/SIGXCPU 直接 os._exit 处理和资源限制；标准库加载、身份读取、三模块 compile/exec、fixture、输出 fsync 都在 8 秒内部/10 秒外层预算内。成功末门再次检查实际 CPU 小于 5 秒及内部 wall 小于 8 秒。

三个模块通过冻结绝对路径读取。每份读取字节先核 SHA，再对那一份 raw bytes 显式 compile/exec。exact_affine_planner 先以精确模块名登记，随后 scalar_affine_ndu 的 nonnegative_f32_value 对象必须与之同一，MAX_F32_WORD 必须相同；__file__ 和 sys.modules 身份前后都核。不会通过当前目录搜索另一个同名实现，也不替换函数来计数。定义模块显式 compile/exec 各 3 次，仅定义加载，不代表 Hepta 编译或 HIA native。程序入口和标准库加载不包含在这个计数里。

原 fixture 的 execute_fixed_cases(scalar, emit) 只调用一次。其内部 fixed_cases 构造只按原源码发生一次；owner 不另调用 builder 来生成预期。ORACLE_CASES.json 中符号说明和手写 Python 预期源均以原 SHA 固定。每例保存完整 arguments、expected、actual_result 或 actual_error，再经过原类型精确检查；不通过目标输出重造 oracle。

审计钩子拒绝新增 NumPy/Torch/随机数/网络/子进程/ctypes 等入口和输出目录以外的写操作。它是本进程合作代码边界，不声称替代 OS sandbox。没有数据库、权重或服务状态可回滚；失败保留原源码与输出前缀，不补造恢复。

## 4. API 与内部工作分别计账

成功需要 20 条完整、按固定 ID 顺序且逐条 fsync 的记录：

- 17 次 maximize_scalar_f32 API 尝试：S01–S14 返回，E01–E03 精确预期 ValueError。
- 3 次 radical_difference_sign API 尝试：R01–R03 都返回。
- 总计 17 次返回、3 次预期拒绝，原 fixture 的 cases_started/cases_completed/case_records_persisted 都是 20。
- owner 另记一次 fixture entry attempt/completed、20 次持久化回调、以及显式定义加载的三个模块。

14 个成功规划返回中的 counts 单独累计：bisection_comparisons ≤ 124、derivative_sign_calls ≤ 143、F32_decodes ≤ 173、objective_difference_calls = 8。这些是被原返回对象报告的内部工作，不另加为直接 API 次数；导数符号比较是精确代数比较，不是 autodiff 或训练。

原 fixture 还逐例验证内部关系：线性/单点为 (derivative,B,objective,decode)=(0,0,0,1)，左端为 (1,0,0,2)，右端为 (2,0,0,3)，内点为 (B+2,B,1,B+5)，每例 B≤31。八个内点例中四个相邻区间无需二分，四个全词域各至多 31 步。

根式函数内部递归、被拒绝调用中的内部步骤、Fraction/GCD 的操作数和峰值不加仪表，不报告假造的总数。最大输入分量 301 bit、保守源表达式分量 32768 bit 是原固定 20 例解析上界，观测峰值为 null。它们不证明一般 4096-bit 输入的成本，更不授予 u512 native 覆盖能力。

emit 中的 fixture counts 快照在 case_records_persisted 自增前传出，因此第 j 条回调内该字段通常为 j−1，owner 的 durable_rows 则在写入和 fsync 后为 j。异常时最后持久化记录只是已完成前缀；即便下一条记录不存在，也不能推出下一次 API 或其内部步骤尚未进入。完成后的 COUNTS 才用于 20/17/3 的成功全量门。

## 5. 输出、失败及全程预算

owner 输出统一在 create-only actual_once/。RECORDS.jsonl 上限 1 MiB、单行 64 KiB；其他每件最多 64 KiB，总目录上限 2 MiB，OS 单文件硬限 1 MiB。正常成功五件为 INTENT、RECORDS、RESULT、ARTIFACT_MANIFEST、TERMINAL；可捕获失败最多追加一件 FAILURE。成功文件容量上界为 1 MiB+4×64 KiB；追加 FAILURE 后为 1 MiB+5×64 KiB=1376256 B，仍低于 2 MiB。目录扫描最多八件只是拒绝门，并不允许新增科学输出。

回调先持久化原记录再更新 owner durable 计数。成功前核原源码与列明运行时关键字节，输出清单逐 SHA 读回。TERMINAL、目录 fsync、最终 inventory/CPU/wall 门之后才写有界 stdout；实际外部退出仍是必要条件。某份 RESULT 或 TERMINAL 已写成 completed 而末门/信号失败时，组合门必须失败。

Root 无条件保存 metadata_once、ENVIRONMENT、actual_once 全目录、stdout/stderr 和外部工具原对象，包括仅有 JSONL 前缀、内部 os._exit、SIGKILL 或没有 FAILURE 的情形。不能依赖成功 ZIP 才收集。OS 的直接终止由独立外层回收，不安装重试、继续运行或第二次 fixture。

## 6. 当前不成立的结论

即使未来 20 例全部通过，complete_payoff_law_authenticated、protected_word_interval_authenticated、whole_network_optimality_claimed 仍须为 false；weight_bytes_written、model_calls、gradient_calls 必须为 0。每个 law 和保护词区间只是固定合成输入，不读取实际 checkpoint、收益、费用、Reset、parent guard 或未来标签。全部候选值只是返回的整数 word 与精确有理描述，没有物化权重。

连续目标、非均匀 F32 格点上的理论选择、原 F64 consumer 的实际运算和 HIA 整数 ABI 是分别需要绑定的对象。这个 owner 只验证原 Python 有理组件的 20 个固定接口例，不把固定成功外推为全网络最优或真实金融 NDU 提升。

## 7. 审核与派发状态

源码冻结后只允许新控制文件的 AST 元数据核验，禁止作者执行任何目标模块。独立 reviewer 签 source eligibility，Root 在真实 metadata 与 10 秒外层绑定后才能签组件 admission。SOURCE_FREEZE、4 个 false 模板、派生差异/计数说明和原 13 件共同交付。Git 只创建不可变 blob/tree，refs 不变。任何实际失败保留其原身份；不得以改名规避未知执行或自动重放。
