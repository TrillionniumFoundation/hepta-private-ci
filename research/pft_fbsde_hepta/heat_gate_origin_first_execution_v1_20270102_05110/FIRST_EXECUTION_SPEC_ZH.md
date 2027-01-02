# Gate-origin 专属首次执行规格 V1

## 状态与权限边界

本封装仅已准备源码、原件身份、AST 和冻结材料。
科学模块导入、fixture 构造、科学 API 调用、六组测试执行、云提交均为 0。
不改变已经提交的 post-gate 原 15 组请求，也不拿其结果替代本次六组。
Git ref 与 Colab 首次执行均由 root 单独管理。

run_id：pft-heat-origin-colab-20270102-05110-v1。
唯一产物名：pft_heat_origin_v1_05110_artifacts.zip。
执行目录名：pft_heat_origin_v1_05110_once。
准备目录中的 run_heat_origin_once.py 是已填入固定 bytes 的待执行脚本；
AST parse 不执行该脚本。run_heat_origin_once.template.py 是其可阅读模板。
只有 root 审阅并固定远端身份后，才可提交一次；这里没有先跑或 smoke test。

## 1. 原科学源与 unchanged fixture

原 ZIP 61,110 字节，SHA256：
64b7d0b20cabe232d562b4bafbeb9e4fd7441c7c3864ca8eafdb0995bd920291。
原 SOURCE_FREEZE SHA256：
e4b66a79e7473b9c3a7216545e394b172040f03c938554cd26e1b26cb7643e29。

从完整 ZIP 恢复十份共享依赖、七份 origin 源及原规格/准备记录；
原冻结清单内全部 21 文件，加清单本身共 22 个 archive members。
没有以不完整的 workspace 局部恢复目录代替原归档。
所有原 py 和 fixture bytes 保持一致，没有新增或删减任何科学用例。

沿原 origin_fixtures.TEST_ORDER 固定执行：

1. test_01_anchor_origin_and_ideal_gain
2. test_02_repeated_centers_real_grid_error
3. test_03_outer_scale_must_not_disappear
4. test_04_finite_exp_branches_and_refusals
5. test_05_original_bytes_and_plan_binding
6. test_06_zero_weight_rows_and_spent_refusal_budget

不使用 test discovery，不导入原 post-gate 的旧 tests，
不加入新的实际磁盘 candidate 读回用例，不调用训练/encoder/模型质量数据。
fixture 的 candidate/count/gate 原 bytes 均进入无损 capture；
原六组只处理内存 bytes，所以 candidate_disk_readback_case_executed=false。
源码/证据文件的写入属于观察 IO，不冒称候选科学消费或实际付款。

## 2. Observer 原件与两包加载

复用 heat_once_observer.py 原字节：
SHA256 43c479f8d3ac21c4af2a56c31b0414810127dd465c7eb1f5e3678806ac742a61。
未为本次六组修改 observer，也不重跑或改写此前原 15 组。

私有根包为 _pft_heat_origin_once_05110_v1；
其下分别建立 common_dyadic_heat_v1、heat_gate_origin_v1。
不在全局 sys.modules 注册同名 public package 别名。
源中的 absolute common_dyadic_heat_v1 导入由限定 import 函数映射到私有共同包；
relative import 仅允许当前私有包内已加载且已包装的前置模块。
标准库调用使用原 import；不允许临时引入未冻结的科学依赖。

每份源先注册私有 sys.modules identity，执行定义，然后立即安装选定包装，
最后才把它暴露给下游 from-import。
共享 dataclass、Fraction 和 OracleBudget 类身份不复制；
OracleBudget 类先注册到 observer 的识别表，再包装 __init__。
构造前 self 的空 vars 可捕获，不能为记录输入而提前调用 .record()。

完整 17 文件的加载顺序、26 个函数边界、1 个预算构造器，
均固定在 FIRST_EXECUTION_PLAN.json。
所选边界包括原 decoder/gate codec、旧 oracle/count/log/field，
新 exp/plan/_point/来源入口/ideal 接线和 fixture 字节构造。
不逐一包装 qadd/qmul/qcmp、每个预算方法或标量循环。

## 3. 静态次数与实际计数

以下由冻结 tests 的控制流手工推算，尚非运行事实；主要公开入口、fixture、exp 和预算构造次数已由两名代理分别核对，内部 helper 则按同一嵌套路径推算。
plan 绑定这些预期，首次结果必须同时保存实际 ledger 与对照。
额外声明的函数若本次未调用，仍在完整 boundary_counts 中保留 0 行；
不能把声明了函数理解成该函数已经被执行。

| 边界 | 尝试 | 原函数返回 | 原函数异常 |
|---|---:|---:|---:|
| fixture | 6 | 6 | 0 |
| origin_arguments | 13 | 13 | 0 |
| anchor_candidate | 2 | 2 | 0 |
| verify_gate_origin_bytes，含 ideal 内嵌调用 | 15 | 8 | 7 |
| _verify_parsed_origin | 11 | 8 | 3 |
| _point | 9 | 9 | 0 |
| decode_reader_plan | 11 | 8 | 3 |
| stable_exp_bounds，含直接拒绝用例 | 32 | 26 | 6 |
| verify_ideal_field_bytes | 2 | 1 | 1 |
| _verify_ideal | 2 | 1 | 1 |
| 旧 verify_field_bytes | 2 | 1 | 1 |
| OracleBudget.__init__ | 20 | 20 | 0 |

六组内 exp 尝试数依次为 2/9/4/9/4/4；
预算构造数依次为 1/3/1/9/2/4。
test05 前三个身份拒绝及 test06 全零 W 拒绝在默认 budget 创建前；
低工作预算、超长 plan、不足精度的拒绝发生在 budget 建立后。
原拒绝都是功能用例中的预期异常，不是成功学习、质量改善或有效经济工作。

observer 分离 attempts、实际 invocations、原返回/原异常、
delivered 返回/异常、pre-original 阻断、观察器替换返回与证据故障。
保留父子调用关系、真实完整 args/kwargs/返回/原异常、异常 attributes、
Fraction 的精确分子/分母和 bytes 的完整 base64。
预算对象以稳定 ID 和累计状态捕获；不能把嵌套快照求和。
边界 inclusive wall/CPU 亦不能相加作为整轮成本。

## 4. 身份冻结和一次性 claim

ROOT_ONCE_SOURCE_FREEZE.json 绑定四个准备输入：

- 完整原科学 ZIP。
- 不改字节的 observer。
- FIRST_EXECUTION_PLAN.json。
- 未填充的 runner template。

最终填充脚本是模板与上述固定原件、root freeze 的确定替换；
PREPARATION_IDENTITY.json 另记录其完整 bytes 与 SHA256。
这避免让脚本或 manifest 声称自己包含自己的完整 hash。
实际云请求中的 filled source 身份仍须由 root 的 provider 请求原件绑定；
报告里的 template_sha256 不是 filled source 的同义名称。

运行前验证所有嵌入输入的完整 SHA 与实际大小，
再创建 cwd 中独占的 *_STARTED.json（xb、flush、fsync 及目录 fsync）。
已有 artifact、已有 claim 或已有 work directory 均阻止复用同次运行。
该本地 claim 只覆盖该持久 cwd，不能冒称跨机器全局排重；
root 的唯一 provider request 是另一条必要身份。

全部源码先落盘并绑定源摘要，再按原顺序运行。
终态再次读取完整 27 个来源文件：原归档展开 22 项，加五个外层原件。
每项 bytes、SHA 不变才可通过来源门。
科学 source、observer、执行 plan、原 capsule、模板与 root freeze 都在此范围内。

## 5. 检查点、异常和中断

进入首个测试前生成 durable checkpoint；
每组 stopTest 以现 observer 保存完整调用账和新增 capture；
终态再次持久化。没有逐标量事件同步 fsync，也没有新观察器控制用例。

原科学异常由冻结 wrapper 记录后 bare raise；
若记录原异常时再次发生 evidence failure，仍送出原异常并保留资格失败。
原函数正常返回后发生 evidence failure，记录 delivered observer exception，
不将该边界误算作成功返回。
主外层 fatal 另尝试完整 capture；如果该 capture 自身失败，
保留原 fatal 类型/消息/traceback，明确标记 capture 不完整和 evidence failure。

completed 要求六组确实结束、完整 end_utc、无主 fatal。
正常测试断言失败也保留全部记录并使 qualification=false。
fatal、未完成、active/未 delivered 调用或 evidence failure
都会使 unknown_uncheckpointed_suffix=true；
原 ledger 的 active/quiescent 不能被简单的“没有 observer.failure”取代。

发生硬中断时，只有最后成功持久化的 checkpoint 前缀可确认。
缺失后缀是 unknown，不能补记 0 调用、0 成本或自动补跑。
若最后 RESULT/ZIP 生成失败，保留 work directory 的原件和已有 checkpoints，
外层 stdout 报错并非零退出，不重试科学步骤或冒称合格产物。

## 6. 有界记录与真实资源口径

继续使用冻结 observer 上限：单 capture 8 MiB、全部 capture 24 MiB、
ledger metadata 4 MiB、10,000 个逐调用记录、80,000 个事件。
cap 后已知未进入原函数的请求只保留有界汇总，且资格失败。
归档源 ZIP 限 1 MiB、每成员 128 KiB、原成员总展开量 2 MiB。
结果 ZIP 输入总字节含新 MANIFEST 限 30 MiB，最终 ZIP 限 32 MiB。
不会为通过大小门删掉已执行的拒绝或原异常。

这些 IO 上限不等于整个 Python 进程的内存硬限。
本 runner 不安装本地 CPU/RSS/wall 杀进程器；
要求 root 提交时独立设置 provider request 的 600 秒 wall 限额。
该要求写在 plan 中，并不声称本地代码已调用 provider 配置。
科学临时位数/工作预算仍来自原 fixture/task 和原 OracleBudget；
不扩大原科学预算，也不触碰旧 15 组的 provider 请求。

wall/CPU 从 run() 入口开始计：
包括 observer/source 加载、原科学用例、完整 capture、检查点、
原件后读、结果生成和归档相应阶段。
报告分别标记 through_terminal_checkpoint 与 through_archive_identity；
archive 字段额外给出 ZIP 组装和完整读回费用。
这些计时排除解释器启动、模板顶层标准库导入、provider 排队和输入传输，
后者必须另读 provider 的真实元数据，不能补称“完整冷启动已计入”。
Linux ru_maxrss 是该进程高水位，可能包含 provider 执行环境此前分配。

## 7. 合格条件与运行安排

qualified_functional_result 要求六组全部通过、source 前后相同、
观察器 quiescent、七条静止态计数关系有效、静态次数对照相符、
无 evidence failure、无未归属的 call-cap 汇总。
具体科学结果仍需从原 capture 独立复核；一个顶层 true 不是完整验证。

本次只检验冻结的合成输入功能，不验证真实 encoder 或模型质量，
不声称原生执行、实际服务消费、付款完成或 PoN 共识权；
economic_credit 固定为 0。

运行依赖为 Python 3.10 或更高版本及其标准库；本包不导入 NumPy/SciPy。
实际 interpreter/version/platform 会写入运行报告，不以准备环境版本替代云端事实。

root 审阅与发布后可在新的批准运行环境使用：
python3 run_heat_origin_once.py
这只是执行说明，本准备过程未运行该命令。
不要本地预跑，不自动重试，不改预算来获得通过。
