# Extractor V4 与本线程 R2 的并发协调复核

## 结论与范围

采用固定 commit 8a13999f664e6e69d89577a821bda4f090b897ed 中的 feature_extractor_v4 作为未来新提取任务的统一入口，保持其当前源码原字节。本次要求的 R1、R2、R3 没有必须从 a71 R2 再回移的未闭合源码项。旧 feature_extractor、原 V3 的 98 次前向、原科学产物、本线程 R2 的 22-case/108-assertion 资格和 V4 的三项故障检查分别保留自己的执行与源码身份。

这是只读源码和既有记录复核。本代理没有导入被审模块，没有执行其测试、资格、模型或云任务，没有读取真实 NPZ，没有改 Git。只做文件读取、Git blob/SHA 校验、标准库 AST 字面量比较和元数据 JSON 核对。

V4 没有已准入的实际私有计划，也没有新环境资格或科学终态。选择统一入口不等于一次新提取准入；版本协调不需要重跑旧 98 次模型前向。

## 精确来源与完整阅读

仓库 TrillionniumFoundation/hepta-private-ci；固定目录 research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/feature_extractor_v4/。

逐字全文读过 extract_features.py 688 行、test_extract_hardening.py 234 行、admit_extract.py 220 行、verify_admission.py 170 行；完整读过 DEPENDENCY_BASELINE.json 284 行、PLAN_REQUIREMENTS.json 55 行、MANIFEST.json 69 行、README_ZH.md 63 行、HARDENING_CHECK_RESULTS.json 279 行、VALIDATION_SUMMARY.json 79 行和 PUBLIC_FILES.txt 12 行。

ARTIFACT_BUDGET.json 的完整字节、JSON 和顶层预算声明已核对；没有把已有 680 行 shape 预算重新作独立数值推导。不是把目录列举算成全文语义审阅。全部文件的 Git blob、SHA-256、bytes、固定 URL 和实际阅读范围见 SOURCE_IDENTITIES_V1.json。

本地比较件 root prepared_r2/extract_features.py 原字节：35,476 B、557 行、SHA a71e425c7db438b4e1dca0b0f8409ee38dc152626b2d63663dc9696ea8231563，全文已读。ROOT_R2_TO_GIT_V4.diff 是两份固定文本的差分；本代理没有把 R2 写入旧仓库路径。

## R1：一次终态与有界日志回退

V4 Receipt 初始化 _terminal_attempted=False、_terminal_persisted=False。第一次 terminal 在所有资源采样、序列化和文件写入前置 attempted=True；成功后 persisted=True；重复调用直接返回已有 persisted 值。首次成功不会因第二次 xb 冲突被翻成失败；首次失败不重复写部分文件。

首次失败后内存状态为 FAILED_TERMINAL_PERSISTENCE，日志回退后返回 False，main 因而退出非零。回退保留 requested_terminal_status、原始 error、terminal_error、六个已观察计数、最后阶段、成本及 artifact 数。即使原请求是完成态，scientific_success_claimed 仍为 False。

日志带 PFT_TERMINAL_FALLBACK 前缀。单条最多 8 KiB；stderr 后 stdout，每描述符最多八次、每次最多 4096 B 非阻塞写，共用一秒截止，并恢复 blocking 标志；单描述符最多 8 KiB，累计最多 16 KiB。部分 stderr 片段后可能出现完整 stdout 记录，收集器必须按前缀和完整 JSON 区分。这个边界是 Python 层 best-effort；SIGKILL/OOM、两个 fd 不可用或任意内核停顿，仍须外层监督保留事实和未知字段。

a71 R2 采用 failure/fallback flags，末尾最多 64 阶段、64 KiB stderr TextIO 写；V4 改为更短的末阶段与非阻塞有界写。它们的 schema、状态名和计数容器不同，消费者应分别解析旧记录与 V4，不可把 V4 日志强当旧 R2 结构。

既有 V4 记录包含两个隔离故障子进程：已有输出验证异常、请求完成态。两例均实际写入 64 B 后注入 ENOSPC；只一次文件尝试，部分文件不变，895/877 B 日志保留计数和原异常或原请求。回调返回字符串，所有 fixture 明确不是模型。本代理没有重跑。

## R2：尝试、返回、验证的真实接线

V4 checked_call 顺序为 attempted 加一，operation 返回，returned 加一，validate 返回，validated 加一。collect_panel 的 operation 是真实 cell(**batch)，validate 包括 shape/dtype/finite、action 一致性和 record 构造；execute_baseline 的 operation 是原 load_verified_laya，validate 包括 base identity、所有参数 CPU/F32 和固定 Laya 代码。

函数抛错只证明已尝试，不表示内部无计算。返回后验证失败是 [1,1,0]；validated 不证明 adapter 恢复或 NPZ 落盘。hook 内异常尚未使完整 cell 调用返回，因此只计尝试。V4 README 已明确这些限制。

R2 在两条入口内直接增加同类计数，V4 集中为 helper，未提前增加 validated。V4 末尾要求 returned/validated 分别为 2 loaders 和 98 forwards；当前控制流没有吞异常后重试的科学路径，所以正常完成时 attempts 也相等。R2 把 attempts 再写进末尾等式属于冗余加强，不构成本轮 V4 阻断。

既有 V4 两类 callback 各保存验证拒绝 [1,1,0]、接受后 [2,2,1]、操作抛错后 [3,2,1]。这些检查与 R2 108 断言有不同源 SHA，不能迁移或合并成一套模型资格。

## R3：完整依赖门与新计划要求

V4 比 a71 R2 的六包门更完整。源码固定 39 项必要版本；AST 字面量逐值等于 DEPENDENCY_BASELINE.required_versions，且等于该文件 39 个 wheel 名称/版本的投影。

execution 必须声明全部 installed distributions 的精确 map、Python major.minor.patch 和两者 canonical JSON 的 SHA。基线 39 项不得省略，额外 pip/bootstrap 也逐项声明。实际完整观察拒绝缺项、多项、规范化重名、版本或 Python patch 不符，最多 256 项；数值导入前和末尾都检查。

wheel SHA 是既有 lock 的来源元数据，本次没有下载 wheel 或验证已安装二进制字节。metadata equality 不等于二进制 provenance。合成 pip==25.1 只用于 mock，不能抄为真实版本。DEPENDENCY_BASELINE 明示不是新观察的目标 inventory。

--validate-only 检查声明、digest 和输入元数据，不能为目标 runtime 背书。PLAN_REQUIREMENTS 明示 not_a_runnable_plan=true、actual_v4_runtime_inventory_available=false，与源一致。旧六项计划不能移用，必须由真实目标完整 metadata 冻结新 map/Python/digest 和 V4 源 SHA，再走原 external admission。

V4 的版本 mismatch 局部 observed map 不挂入 receipt，异常消息较 R2 的部分 observed 记录简短；这是可选诊断细节差异，不影响 fail-closed 的完整版本门。本次不因此改源或新增资格。

## Admission、资源和原科学身份

两份 admission 源已全文读过。未来任务仍需同 PID exec、冻结 plan/source/wrapper/verifier SHA、实际 cgroup 8 GiB/一核 quota、nice 15、继承 task flock 和 monotonic deadline。源码和本报告不是 admission。

wrapper/verifier 接受新增 execution 版本字段，且仍验证新 extractor SHA，无需为统一入口修改它们。source/data/parent/base 七组常量与 a71 R2 的 AST 字面量逐项相同。两父、32 training +16 protection +1 development、98 次前向、900 秒科学 wall 和 960 秒外层监督边界保持定义；这是本提取器的合同，不能混作 Pythia 的 600 秒 Colab profile。

## 既有记录核对与交接决定

MANIFEST 中 11 个列出文件全部与固定 Git 字节一致；既有 HARDENING_CHECK_RESULTS 的 extractor/test/dependency 三个 SHA 与源一致。其原记录为 3 tests、0 errors/failures；wall 1.3214999920019181 秒、parent CPU 0.059498194000000004 秒、两子进程 CPU 合计 1.287208 秒。实际模型/forward、NumPy/Torch import、云调用为零。这是阅读既有记录，不是本代理新增执行或独立重放。

可做的协调是文档和未来计划模板指向固定 V4；a71 R2 源/资格独立保留；旧 V3 输入、输出和源码不动。未来确有新科学任务时才准备新的完整 inventory 和 admission，不因版本统一重放旧已完成模型或 UNKNOWN 请求。

静态结论：R1/R2/R3 无必须回移补丁项。该结论不扩大为 V4 实际运行合格、旧未知作业已闭合，或任意终态丢失场景可恢复。

