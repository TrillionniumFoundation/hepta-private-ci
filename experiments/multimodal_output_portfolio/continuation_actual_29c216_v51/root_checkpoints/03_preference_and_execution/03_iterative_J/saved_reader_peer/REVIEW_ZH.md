# Iterative J saved reader V1R1：独立 CPU23 ABI 差分审阅

## 结论

**ADMIT_CONDITIONAL_SOURCE_ONLY。** 对冻结 V1R1 的新增 CPU23 包装、两行完整 stdout、控制身份和源继承，未发现所审范围内必须修改的执行阻断。不请求修改冻结源。此结论允许 root 继续核对真实生产者 normal、完整归档与六项审阅输入；不表示安装、生产者或 reader 已运行成功。

本审阅没有导入或调用候选模块，没有运行 wrapper、安装器、builder、reader、模型、native、codec、目标评分或区间核；H 调用和 Git ref 写入均为 0。实际 reader 结果保持 null。

## 1. 输入身份与审阅边界

所有路径以 `/workspace/library-files/hepta_private_ci_29c21622_work/` 为根。

| 对象 | 字节数 | SHA256 |
|---|---:|---|
| `ndu_theory/ndu_iterative_J_saved_reader_v1r1/SOURCE_MANIFEST.json` | 14326 | `7fee4124ee5f06a442522cd622e5b3a4d30409fa674b4fc795dbc7228f07c182` |
| 同名 delivery 的 `SOURCE_ORIGINALS.zip` | 594104 | `da59350b45dacc38bedab677b0e470a113f90b496ed57683be51d5f82a889c3f` |
| 同名 delivery 的 `HANDOFF.json` | 3755 | `248f97eb502e99f41c5f543916d194059fe287e40b1ba3d72b71461f3419abbf` |
| 父版 V1 manifest | 11137 | `1999b24f5730010cf1693a76c2b6b10102217a44f6f29a0bcbf289c9a1f4ed89` |
| 固定 pre-exec wrapper | 508 | `c7f9bbf4a84bb1eab6c2dd856b5eb3457a4c639696cb0549a7af4dc15f7e9c67` |
| 新 `source/preexec_placement.py` | 2886 | `b98484d2ea90fa1c90ac210a5f9a750f34b561a8afcca08f6113cbc0751de719` |
| 新 `source/normal.py` | 5378 | `52c9df984c306b65ef2e3a90ac557a991d4770e408bf2bfede3fa88db2fe2ef9` |

本轮全文阅读新 `preexec_placement.py`、完整修改后的 `normal.py`、`iwr_contract.py`、两个 controls、完整差分、PROTOCOL、REVISION、RESOURCE_BOUNDS、ROOT_SEQUENCE，并核对 producer `run_once.py` 的实际 receipt/print/退出尾部。父版 23 个活跃 Python 与两个 controls 的完整独立审阅，沿用 `repo_audit/iterative_J_saved_reader_peer_v1`，并重新核实父版及本版的全部字节关系；没有将本轮差分审阅说成重新逐行审读所有旧模块。

旧 V1 的完整 ZIP、MF、HANDOFF、被改文件及原独立 peer 均原字保留在 V1R1 provenance。历史 CPU22 的 lazy normal 只证明 508 字节 wrapper 的来源，不证明本次 iterative 生产者启动、CPU23 放置或成功。

## 2. 差分和原数学范围

92 个 payload 加 MF 共 93 个 ZIP 成员。相对父版 72 个 payload：64 件原字不变、8 件修改、20 件新增，父版没有删除项。八个修改路径为两个正文、两个 controls、`iwr_contract.py`、`normal.py` 和两个模板。

controls 与模板只有 reader 的 V1R1 namespace 变化；contract 只有 KEY 与 PROFILE 变化。新增功能全部位于 `preexec_placement.py`，并由 `normal.py` 显式调用。原生产者依然固定 data 源 `20e1432b7cacb63d38556d765a499e060029b5055ff590e0df0f79a86cf69775`；旧 F `08d556…`、R `3e7cd4…` 的独立身份没有合并。其余 `iwr_*` 图、原件、分页、owner、J/H、费用、proposal、计数和接受关系原字继承。

因此本版没有新增候选方向、改变固定步长、放宽四 H 的既定报告范围、改变 actual J 接受条件，或把保存词检查升级为实数梯度/目标重算。父版的作用范围与限制继续成立。

## 3. 固定 normal 包装的真实语义

`normal.expected_request` 先构造父版的完整 direct request，再仅替换 executable 与 args。外层固定为 `/usr/bin/python3 -I -B -S -c <原 508 字符串> 23 <原 venv Python> <原 args>`。host、cwd、生产者 key、16 GiB、20100 秒、CPU100、nice15 和所有 inner 路径/输入/source/output 均保持原值。

wrapper 先确认 CPU23 在进程实际允许集合中，设置亲和性，再要求实际集合恰为 `{23}`，之后输出一个 placement JSON 行并 `execv` 原解释器。设置或 exec 失败不会满足后续成功 normal 门。它没有导入候选、替换 producer、改变 producer 的参数或向其环境加入字段。

完整 request 与 canonical START `job.id`、实际 executable/args/cwd/key、空 `env_keys`、成功 launch 和终态日志仍逐项相接。新版本只接这一固定包装，既不泛接任意 `-c` 代码，也不自动接受其他 CPU 或原 direct request。root 必须提交真实运行采用的四份原 normal；这份源码本身不生成成功 normal。

placement 的 `pid` 和 `available_count` 是正整数的原观察值。当前 START ABI没有可比较的 pid 字段，返回明确将相应比较标为 false；本审阅不把它升级成进程 PID 来源验证、独占 CPU 保证或性能归因。

## 4. stdout、receipt 与失败保全

新门要求完整 stdout 恰为两个非空行，每行以换行终止且没有额外尾字节。第一行只有 schema/cpu/pid/available_count 四键，cpu 必须是非 bool 的整数 23。该行重新序列化后必须与原字节完全一致，不能靠只抽取几个字段通过。

第二行同时核完整语义等于真实 receipt，以及逐字等于 `json.dumps(receipt, sort_keys=True, allow_nan=False)`。已对照冻结生产者 `run_once.py`：其最终 print 确实使用这套序列化与 `flush=True`。生产者磁盘 receipt 的排版不被误当 stdout 排版；读取后的完整值是两者的连接点。

两行的原字节和整个 stdout 都单独记录 pin。没有过滤进度文本、丢弃包装行、修剪空白、忽略附加输出或将失败 receipt 改为成功的分支。stderr 沿父版完整范围/EOF/耐久性规则保存，没有新增“必须为空”条件。

原 request/start/status/logs 封套和 stdout/stderr 字节先保存，再进行新两行检查。后续任何失败仍由原 outer 和同一绝对 deadline 收束；运行时超过硬期限只保证此前已耐久的前缀，不能保证补齐完整归档。

## 5. 控制入口与资源

独立 reader 仍为 work10800s、close900s、absolute11700s、normal12000s，CPU10800/11700s、AS6 GiB，输出2 GiB与现场5 GiB门不变。`run_saved.py` 和 `reader_io.py` 原字不变；本差分没有重置计时、延长预算或放宽归档边界。资源是实际拒绝上限，不是耗时或内存成功保证。

source-only installer 全文读过；同旧版仅换 root，仍 create-only、每文件 fsync/完整读回、最终全 namespace/AST，240+60 秒、AS256 MiB、normal330 秒。正式请求用 `stdin`，其 792497 字节精确等于 source packet；解封后精确等于冻结 594104 字节 ZIP。正式 `-c` 完整字符串等于 installer 原件，未混入另一份安装代码。

BUILD_REQUEST 只产生 metadata，不能启动 reader。六项 root flags 仍默认 false，global-first 为 null，新科学授权为 false。它绑定实际源 MF 与输入 identity，并拒绝已有固定输出目录；本轮没有替 root 填这些判断。

## 6. 独立元数据结果与限制

本轮执行的只有标准库 metadata 检查脚本，结果为 708 个明确断言通过：92 payload 的 SHA、93 成员 ZIP 的完整 EOF/CRC/原字匹配、父版 73 成员原 ZIP 的完整核对、64/8/20 继承、controls/template 最小变化、wrapper AST 常量/原件/历史请求原字、producer print AST、正式 stdin/资源和 review 默认值。60 份 payload Python 加 wrapper 字符串仅 AST/compile，0 warning；未执行生成的 code object。

完整读取清单、每项路径与 SHA 在 `METADATA_CHECK.json`。首次 reviewer metadata 检查因把 producer print 的空格写成紧凑 substring 而失败，已保存 `METADATA_CHECK_FIRST_FAILURE.txt`；后改为完整 AST 比较后通过。它是本审阅器的文本匹配错误，不是 producer/reader 实际失败，也没有导致候选源修改。

本报告未核任何新 iterative actual normal、生产者完整实际归档或 reader 实际结果。后续真实源码、四 normal、receipt、全档与 root 审查必须共同满足既定门，才可以报告实际读回成功。这里没有模型训练收益、hard codec 导数、实数改善、泛化、外部采用或资源性能的新增结论。
