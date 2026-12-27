# HIA v4：原始 ELF 第五义务的完整终端分解后继

## 结论与实际失败

此候选启用已经存在于同一 checker 中的 `terminal-cross-product.v1`，不修改任何 Hepta 模块、原始 Core、object 或 ELF。原 supplied-byte API 已允许 profile 4 使用此策略。它不是一次新的发射，也不执行目标机器码。

原始 artifact H 为 x230 / 1a2b79aea90-d253-3dc98。Root 已报告完整 H1、无 late error；本 agent 仅一次获准 read_multiple_files 取回三个原件，全部 EOF、bytes/SHA 与 Root 指针一致。完整 pin/版本见 ORIGINAL_FAILURE_CONTEXT.json。读取不是求解。

原始五义务的实际状态：
1. caller_contract_nonvacuous：SAT，约 0.004369 s。
2. machine_memory_access_bounds：UNSAT，约 0.000163 s。
3. sysv_stack_alignment_and_preservation：UNSAT，约 0.000973 s。
4. all_inputs_reach_a_terminal_model_outcome：UNSAT，约 1.863116 s。
5. core_to_final_image_return_abort_and_caller_bytes：UNKNOWN / timeout，58.067128 s，分配的剩余 timeout 57868 ms。

完整报告 elapsed_seconds 为 60.219017 s。不能把检查式 deadline 或 Z3 timeout 解释成严格的 60 秒物理中断。外层 H 仍 120 秒。

实际 outcome 数为 Core 6、machine 29，共 174 cells。原 partition 模块的上限是每侧 32、cross-product 256，故此次模型在现成策略的静态范围内。原第五 SMT 原件为 30831 B、656 行；文本包含 96 个 ite 和 86 个 bvmul 标记。它说明 merged formula 的结构，不能单凭该计数证明 timeout 的唯一算法原因，更不能预言分解一定在 60 秒内完成。

## 同一命题的分解

令 A 是原 caller / ABI assumptions；第 i 个 Core outcome 为 (C_i, k_i, v_i, m_i)，第 j 个机器 outcome 为 (M_j, l_j, w_j, n_j)。C_i、M_j 是 guard；k、l 为 return/abort；v、w 为返回 word；m、n 是完整 caller-memory array。

旧 merge 对返回值和 memory 使用后行优先 If。现成分解先证明以下三个完整结构义务：
- A 蕴含所有 C_i AND M_j 的并覆盖；
- A 下 Core 的不同终端 guards 不能同时成立；
- A 下机器的不同终端 guards 不能同时成立。

由覆盖和两侧互斥，在每个满足 A 的输入上恰好一对终端结果适用，旧 merge 的 priority 因而无关。随后对每个 i,j，在 A AND C_i AND M_j 下证明：
- abort / return 的 kind 一致；
- 若 Core 非 abort，返回 word 相等；
- caller-memory array 始终相等，包含 abort 路径。

这精确推出原 merged 第五义务的 abort equality、非 abort return equality、memory equality。互斥是该推导的必要前件；不能仅凭覆盖忽略它。空 cell 的 UNSAT 合法，但仍提交全部 cells，不用可达性探测或 SAT/UNKNOWN 剪枝。first4 的原公式、ELF binding、profile admission、自由 undefined flags、caller assumptions 和原未证明边界全部保留。

执行原 API 一次：first4 + 3 structural + 174 cells = 181 次查询。顶层仍是原五个义务，第五项包含全部 177 subobligations。没有新 solver wrapper、没有换 solver、没有改变单个 query 的逻辑，也没有将每个 cell 的时钟重置为 60 秒。原 _Theory 的一个 deadline 覆盖模型构造、first4、plan 构造、全部子查询、公式留存与最终 checker/solver identity 核验。

现有源级证明经 ep11_peer 缓存纯符号复核；这不是新实际验证通过。实际结果仍 null。若任何结构义务、cell、时间或保存门失败，候选必须失败并保留完整已完成前缀。

## 最小物料和真实源码身份

固定父根不变：
/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4

新建 source_partition_v1，写入且只写入：
- run_isolated_hia.py：新的真实入口；
- SOURCE_FREEZE.json：56 个 Python 身份，其中 55 个继承原 source_v1；
- MATERIALIZATION_RECEIPT.json：唯一材料化收据。

新科学输出为 artifact_partition_run_v1；材料化阶段保持该目录不存在。原 source_v1、transport_v1 的三原输入、targeted_run_v1、artifact_run_v1 及旧失败原件均不写入、不删除。

新 bootstrap 的 __file__ 必须真实等于 source_partition_v1/run_isolated_hia.py。其 snapshot 通过显式 source_path 仅把这一逻辑成员映射到新目录；其余 55 个成员仍读取 source_v1 的原字文件。新 freeze 明示这两个物理根，并绑定原 9472 B freeze / e167bb90f787efe88a9d762aab406f63c6357a704651191d7646e1735ef5d9ce。启动和结束均完整核原 freeze；55 个旧成员必须逐结构同原 freeze。原 checker 的 53 件源码身份清单没有删除、改写或 stub，整个 54 件 Hepta package 原字复用。

材料化器只做 JSON/UTF8/hash、固定父源和旧失败三原件两遍核对、一个新增 Python 的 builtin compile-only、create-only 两文件和收据。compile 不 import、不执行候选。新目录 0700，文件 0600，O_EXCL/O_NOFOLLOW，两次全字 readback，fsync 与 close 成功后才输出 passed。失败保留已写前缀；没有 cleanup/retry。它不复制 54 个旧模块，不复制原 ELF，不伪造 __file__，也不将旧 bootstrap 身份冒用于新代码。

原 40 targeted 查询已由 Root 在另一个 H 完整接受；本后继 parser 只接受 artifact mode，不重复该测试。旧 test 文件仍作为继承源身份观察，不执行。

## 请求、预算和输出完整性

MATERIALIZE_REQUEST.json 已含完整 script、MATERIAL.json 原字 stdin 和 SHA；只有 Root 执行。材料化 H60 / 256 MiB / CPU100 / nice10。输入恰 25958 B，帽 64 KiB。写两源合计 23862 B，收据不超过 128 KiB。显式定长读（不计解释器启动和普通 import）保守小于 2 MiB；每个 read 使用 expected-size+1，且前后 metadata/ns 和 whole SHA 相等。最多一个显式 fd 同时打开。

ARTIFACT_REQUEST.json 已含完整新路径、真实 freeze SHA 和唯一新 key。H120 / 512 MiB / CPU100 / nice10；API timeout_ms=60000。原 Python 3.12.3、Z3 4.15.4 / library pin 和三个原输入 pins 不变。真实执行的是原 native Z3 library，不执行 target ELF，不调用 compiler/emitter。

每个 SMT 在写前仍要求 <=16 MiB；启用原 partition 策略后，全部 SMT 在逐件写前还共享 <=64 MiB 累计帽。这些检查发生在公式已序列化到内存之后，不是公式生成内存上界。

成功所需文件：
- 181 份原 SMT；
- 181 份原 solver diagnostic JSON；
- ARTIFACT_RESULT.json；
- BOOTSTRAP_RESULT.json；
- 最后 OUTPUT_MANIFEST.json。

共 365 文件。新 bootstrap 精确核全部 181 个 query filename/SHA、其 diagnostic JSON 与 API 原 row 逐结构相等、最终 manifest 的完整集合，并拒绝任何子集成功。第 5 项必须 complete=true、177 个按原序 subqueries 全 UNSAT、174 cells、cells_pruned=0，且 model counts 恰 6/29。

原 92 MiB before-manifest 总帽保留；文件数帽由 12 精确改为 364。每个 output 读回前仍 <=16 MiB。两个结果文件各 <=4 MiB，最终 manifest <=4 MiB，均在其写前检查。成功诊断另要求每件 <=1 KiB。因此被接受的成功序列化总量：
- before manifest <=64 MiB + 181 KiB + 8 MiB = 75682816 B；
- 包含 manifest <=79877120 B。
两者均在原声明总帽内。

如实区分检查时机：原 checker 会先写 solver diagnostic 再检查 shared deadline；新 1 KiB 和继承 92 MiB/364-file 门属于最终 readback/接受检查，不是 OS 预留或 write quota。失败诊断若异常大，仍保留其前缀并拒绝成功；不冒称它被写前硬截。完整成功必须 H0、完整/持久终态、双 EOF、最终 stdout passed=true 且 late_errors=[]、完整 manifest 与全部原件核同。BOOTSTRAP_RESULT 在最后 manifest 前写出，不能单独代替这些晚期条件。

本次分析只改变证明分解和保全，不改变原科学模型、参数、输入 law、ABI、执行授权或信任范围。all-cell proof 若成功，只取得原 receipt 所声明的有限 Safe Core 模型内结论。
