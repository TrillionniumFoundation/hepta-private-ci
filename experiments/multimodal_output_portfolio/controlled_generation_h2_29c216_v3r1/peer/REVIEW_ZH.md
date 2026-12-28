# H2 V3R1 独立增量审阅

## 结论

**ADMIT_SOURCE_ONLY。** 对固定 manifest `63655600cbde49eb77501c241a1fb0d355ff549d0c9678634b17171001ee23dc`，原 H2-PIPE-01 / SUPER-01 已在所审源码路径闭合，未发现新增确定阻断。此结论允许根继续源码安装、现场输入/资源准入与其唯一实际资格流程；不是五个 N2 forward、完整 reverse、FD、硬质量或资源实测已经通过的结论。

原 V3 manifest `e788b9c846ae69808a8b42668d1eaa2cd98842ad2e25a81e20903c2e760daeab` 及其 HOLD、ZIP、同行报告保持原字。V3R1 没有回写旧成功或失败状态。

本次完整读取新的 supervisor、修订说明和全部变更文本，重核完整 source/ZIP/AST/来源差分。V3 未变模块的语义覆盖继承 `repo_audit_h2_outer_v3_peer_v1` 的明确范围；不把此次 187 依赖原字检查写成又一次逐行语义审阅。九核保持 V3 的原八件和 B01 `.get('output_gradient')` 修正，未作第二套数学实现。

## 精确身份与实核范围

| 原件 | 字节 | SHA-256 |
|---|---:|---|
| 新 SOURCE_MANIFEST.json | 45,517 | `63655600cbde49eb77501c241a1fb0d355ff549d0c9678634b17171001ee23dc` |
| 新 HANDOFF.json | 20,756 | `5ba9c213ef618bb74755dcac6074d8350c6663c2a7f4711d4bb5217e94f55ebe` |
| 新 SOURCE_ONLY.zip | 987,470 | `bbca8d464f5c3da51a1b8670ae917ac3dab68da32277259fd736e0a29afa415c` |
| 新 h2_supervisor.py | 8,154 | `3715213cd800a5872694180108fcddf6c82a28827e6bdc1cae71d2cf625957b7` |
| 原 h2_supervisor.py | 3,789 | `0831665fa95ad63b7d600ea2fbf3c52509318037243f96546a4dfd01dd18b2ac` |

独立 stdlib 检查完整读取旧 247 件和新 257 件 payload，核两版精确 namespace、新 258 ZIP 成员与每件 SHA/CRC/EOF。117 个 Python 文件只 AST/compile，不 import 或调用任何候选。实际差分是 233 件旧 payload 原字、14 件变化、10 件新增；没有删除旧 payload。23 个当前执行模块中 21 个原字，另两个是 supervisor 和仅换 KEY 的 qualification contract。当前执行模块 2,732 行。九核、paired 原 187 件均原字。

逐项独立核 `PROTOCOL.json` 的 profile、cases、expected_success_counts、finite_difference、resources 与 V3 相等。五个模板除 `-v3r1` / `_v3r1` 版本路径和 key 外逐字还原为 V3，全部 timeout、memory、CPU、nice 等原值不变。原 author diff 未含两份生成 metadata；本包 `metadata_v2/ALL_14_FILE_DIFF.patch` 补齐了 14 件的完整 diff，未改作者原 patch。

## 14 件变化的完整分类

| 文件 | 实际改动与判断 |
|---|---|
| `source/h2_supervisor.py` | 唯一执行控制逻辑修正：owned pgid、无 leader poll 门、有限 drain/join、实际 EOF/同步/读回合取、独立首错与保全错误。详见下一节。 |
| `source/h2_qualification_contract.py` | 仅 KEY 的 v3→v3r1；PROFILE、五 case、步长、FD 绝对/相对/非零门、科学与资源数字不变。 |
| `PROTOCOL.json` | 增加新 normal key、旧 MF、修订名与 supervisor cleanup 说明；原五类科学/资源字段精确相等。 |
| `PROTOCOL_ZH.md` | 追加执行壳修订、真实 EOF 门及旧 cap 不变的说明。 |
| `README_ZH.md` | 标题与首段声明 V3 HOLD、V3R1 唯一修复及独立目的路径。 |
| `RESOURCE_AND_RETENTION_ZH.md` | 追加原组清理和至多两个 5 秒等待，明确不预保证任意磁盘故障封口。 |
| `metadata/seal_source_only.py` | 只用于源封装：核旧 MF/所有旧件、限定14差分、核原科学/资源字段、生成新来源与补丁；未由同行运行。 |
| `metadata/SOURCE_LAYOUT.json` | 两个执行文件的身份、supervisor 行数、schema 及总行数更新；23 个模块名和 imports 由 AST 独立核同。 |
| `STATIC_CHECK.json` | 新修订/旧 HOLD/0 fixture 声明，及 sealer、contract、supervisor 三项 AST 元数据更新；117项逐个核实际源。 |
| `templates/EXPECTED_OUTPUTS.json` | 只换预期目的根。 |
| `templates/NORMAL_PREFLIGHT.template.json` | 只换 source/root/output/key 的版本身份。 |
| `templates/NORMAL_REQUEST.template.json` | 只换 source、binding、output、cwd、key。 |
| `templates/ROOT_RUN_BINDING.template.json` | 只换 key/output/root_review 路径；真实 commit/MF/review 仍为空且不能冒充准入。 |
| `templates/SOURCE_INSTALL_REQUEST.template.json` | 只换 incoming/source/report/key；source-only安装限额不变。 |

10 件新增是修订说明和身份、完整 delta，以及旧 V3 MF/STATIC/supervisor/两个同行收据/作者 diff 的 provenance。逐字核其中旧 MF、STATIC、supervisor、旧全审 HANDOFF/REVIEW 和 runtime 窄审原件与保存来源一致。

## 原阻断怎样闭合

`Popen(start_new_session=True)` 以后记下本次 `pgid=pid`。pipes 未关闭时不 `poll` / reap leader，因此不会把 leader 返回当成整个组已经退出，也不提前释放该 PID。timeout、log cap 或 supervisor 异常第一次触发 `stop_group` 时，按这个已拥有的 pgid 尝试 SIGKILL，不再受 `proc.poll() is None` 限制。

`ProcessLookupError` 被记录为原组已经不存在；其它 kill 错误进入 `preservation_errors`。不会搜索其它进程，也未声称能控制主动脱离该进程组的任意 daemon。

停止时同时设定 `drain_deadline` 和 `join_deadline` 为当前时刻加 5 秒。每轮排空重新算剩余时间；耗尽就记录未 EOF 流并返回。finally 的强制 close 不设置 EOF。正常 pipes EOF 后 leader 未退出，先最多 wait 5 秒，超时才停止原组并进入共同 5 秒期限。由此关闭等待有界；原 math/reader/native/outer/normal 限额没有扩大。磁盘 fsync 或操作系统严重故障不被包装成可保证的总耗时证明。

`receive` 只有在实际 `os.read` 返回空字节时标记 `eof=True`。流完整门同时要求实际 EOF、fsync 成功、无截断、seen=stored=完整读回长度；流关闭、目录同步或原件读回失败各自保留。最终成功还要求 exit0、无 termination_reason、无 primary error、无 secondary preservation errors、两流齐全且都 complete。已经读取的前缀仍使用 create-only 原始流文件，异常不转成通过。`PROCESS` 新增字段不破坏原 caller 的 `passed` 消费。

主异常独立保存在 `error`；清理、排空、回收、同步等次异常加入另一列表。若 root 的最终 PROCESS 文件本身写不出，函数可以继续抛出，外层不得因无 PROCESS 而通过；本修订没有伪称存储失效仍能保证最终封口。

## 与根的本地 I/O 回归区分

只读了根保存的 `root_h2_v3r1_supervisor_regression/RESULT.corrected_assertion.json` 和对应原始流/PROCESS。根三案是纯基础设施 fixture：旧 V3 在 wall=0.2 秒后已经标 `passed=false` / `wall_limit`，但实际到同组后代自然退出的 2.032174486 秒才返回；修订版约 0.237741117 秒终止原组，保留两流实际 EOF，且仍正确保持 timeout 失败；正常输出案约 0.026917441 秒成功。

根原 harness 错误要求旧案 `passed=true` 而 exit1；其保存返回和原流未删，后续只改保存输出的断言，没有重跑三案。此旁证支持本次关闭路径，不等于 H2 科学资格、跨平台资源验证或任意进程/存储错误覆盖。本同行未运行这些 fixture，也未运行 supervisor。

## 继承的科学与资格适用范围

固定五个完整 N2 forward、一次中心完整 reverse、360 LINEARIZE、72 VJP、434 native 命令、18,644 命名 request/return、两固定方向 FD、584 个中心硬 payload 的原计数与定义不变。调用层计数推导、raw carry/readout/ψ/event 两路、normalized CE 双返回、逐层费用与硬/诊断终端区别仍以 V3 全审和原九核审阅为准。

FD 仍是两个预先固定方向的经验局部核对。`h=2^-12`、`atol=2^-20`、`rtol=2^-10`、signal `2^-36` 未改。非零 signal 下限远小于绝对容差，因此不能仅由 PASS 推出高相对精度、全 Jacobian 证明或所有参数方向正确。完整端点、梯度原字、分母和误差门必须由未来实际读回保留；不得以本次源码准入代替。

数学子进程原 CPU 5200/5300、AS 8 GiB；reader 1700/1750、AS 2 GiB；父进程在子进程创建期间保留足够 hard limit，之后才降为原父限额。normal 7500 秒/9 GiB/1 CPU/nice15、最少 28 GiB 磁盘门以及 raw/CAS/ZIP/file caps 均原值。作者没有测定压缩率或全任务实际耗时；根必须核真实 host、输入24原文件、source安装和资源，再填真实 publication/binding。这里没有授权同行启动。

## 独立元数据检查的真实历史

第一次同行 stdlib 检查在已经完成两版 source、14差分、117 AST、依赖/九核/协议核对后，因为 checker 把正式 normal 模板字段 `args` 写成 `argv` 而 KeyError。退出1、407字节 stderr、完整 checker 和已生成 diff 保留在本包根目录。它不是作者源码或 H2 失败，也未执行候选。

`metadata_v2/verify_metadata.py` 只修这一字段查找，另目录保存结果；原检查器/失败原件不覆盖。第二次只读元数据检查实际 exit0，约1.271701247秒，stdout1163字节、stderr0；完整 ZIP/namespace/SHA/CRC/EOF、source差分和 AST 已通过。`metadata_v2/CHECKER_ONLY_FIX.patch` 给出精确单行差异。

本同行总计：0候选导入、0候选函数/数值求值、0模型/codec/目标/native调用、0 fixture执行、0 H/Git。源码与实际科学准入保持分离。
