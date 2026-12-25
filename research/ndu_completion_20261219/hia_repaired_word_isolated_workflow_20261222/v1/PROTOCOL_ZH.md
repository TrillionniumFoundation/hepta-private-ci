# 修复后隔离 worker 的实际 12+4 回归（SOURCE ONLY）
## 1. 当前状态与不可混同的结果
1. 本组仅源码/请求冻结；没有运行 probe、worker、Core、Native、SMT 或新 HIA。原 x230 negative_u64 的 completed/incorrect 及 VM faulted、Native 未到达记录不改。
2. 父仓库固定 Hepta 17a779bd834e64f50acdef296e2813e9d23daea1；完整父树 4,452 文件 / 131,718,105 B，修复后 4,453 文件 / 131,730,647 B，由根代理实际 V3 materializer 取得。不得以 Git HEAD 代替全树。
3. 父 materializer RESULT 为 6412 B / 764b7787e4c6b358bffef9af6fc87bab4feb9b07ce2260205c02360087509263；PATCHED_TREE_MANIFEST 为 974810 B / 27aaddb0eb3e8f147cb9ebb56546e000cc7507a1d832f69a100625157e28be93。本代理只读两份小 RESULT，未重跑父程序。
4. 根代理原 H1a2a68b14d1-d253-188f4 已 0、完整持久确认及双 EOF；31 方法 / 0 failure / 0 error / 0 skip、完整树首末相等。RESULT 7636 B / 2009421b584653672ca4839fc9ad6d1ade72d600bd33aaf288e164e919601537。此结果仅 Fake Popen/killpg 与真实临时 AgentStore 字节资格，不能替代本组 Native。
## 2. 实际接口与隔离
5. 使用同一修复树的 hepta.hia_agent_worker 普通 stdin 单请求入口；不安装、切换或重配置 x230 MCP 服务。全新 /home/qian-qi/.cache/ndu-hia-repaired-word-isolated-workflow-282018167c22-v1/run_v1/state 由正常 service 建立。
6. 本地 LOCAL_PROFILE 的 SHA 只作这个隔离 stdio envelope 的关联值；并非伪称已注册 MCP profile 或新增权限。现有 H 过程 owner 与根代理派发提供本次执行边界。
7. worker_entry 仅允许 manifest/request 两种普通模式，无 native-helper/selfhost/producer/execution/report owner 选择器；给 worker 子进程的环境仅 PATH=/usr/bin:/bin、LC_ALL=C.UTF-8、独立 TMPDIR。
8. 外层与 worker_entry 使用 /usr/bin/python3.14 -I -S -B；树和经核实的 Z3 site 显式入 sys.path。原 runner 子进程的 -B -E -s -m 与固定树 cwd 保持原源码，不能声称它使用 -S 或整个宿主启动闭包已证明。
9. 复用 V3 原 byte_inputs.py 与 owned_command.py，不复制/改 Owner。旧完整树/20 输入与新源在真正调用前后逐字核对；严格 symlink 最终解析/缺目标/环门沿父 V3。
## 3. 两个阶段与真实依赖缺口
10. 第一步是一次 60 s stdlib dependency probe，H 90 s / 512 MiB / CPU100；只读取 sysconfig 的两个标准 site 根及根代理明确填写的至多一个已知 extra site，不遍历缓存、不导入 Z3/HIA、不安装。
11. 必须唯一发现 z3-solver 4.15.4.0；固定包目录与 dist-info 内全部普通文件、含已有 pyc、唯一 libz3.so、实际 /usr/bin/ld 解析结果及 Python 都按完整字节冻结。上限 4096 包文件 / 256 MiB、单件 128 MiB。
12. 这仅为实际既有安装的身份，不等于官方 wheel 来源认证。源码现要求的 solver native version 是 4.15.4，真正 proof 时还须核该版本及 Python binding/native-library SHA；metadata 阶段不冒称 native version/ABI 已通过。
13. 当前本代理没有这台 ROG 的已确认 Z3 site/lib/ld 身份，槽位保持待实测；找不到/重复/版本错就失败保存，不能自动安装、换 Python、换 provider 或跳过 SMT。根代理可先审查并派发此明确 metadata 请求。
14. 第二步读取根代理绑定的实际 dependency RESULT 与原 H0/完整持久确认/双 EOF，并读取真实父 materializer+31资格；任何空槽/不匹配不得开始 worker。
15. 新完整 workflow 总界限 600 s，H 660 s / 1 GiB / CPU200，起始可用空间至少 1 GiB；worker 每次最多 min(剩余总时限,180 s)，原 Owner 清理 5 s。结果写入和最终 stdout flush 后仍检查原总时限。
16. 输出总额 256 MiB 为原 Owner 每秒及每个步骤/最终的实际字节采样门，不称硬盘原子配额；每个 worker stdout 2 MiB、stderr 1 MiB，超过即终止并保留前缀/首错，不宣称完整流。
## 4. 原 12+4 输入与真实工作
17. 五份 workload UTF-8 整段字符串与父固定 fixture 逐字相同；未经 JS 数值重编码 u64。程序也是原 v8 const/compare/select 的纯 word proposal，无新 opcode。
18. 35 个原语步骤：9 artifact、5 context、5 candidate、6 verify、5 emit、5 evaluate；所有 request_key 使用新独立前缀。另有一次 installation manifest、一次 describe 和有界 artifact read。
19. 先从实际 manifest 读取新 compiler/target/backend/artifact/lowering/validation profiles。禁止沿用旧 x230 的 worker/backend/profile SHA 或任何旧 context、artifact、receipt、operation ID。
20. 正例是一个含 12 行的 workload；同一已构建 image 同时作 baseline/candidate。必须 core_admission、encoding_check、supplied-native lowering_refinement 三个精确 claim 真正 proved。
21. 5 个 shared emit 加 encoding_check 的 1 次完整重构合计 6 个 build；普通 GNU ld 路径预期 12 条实际命令（每 build 的 --version 和 link）。linker 实际路径/完整 SHA/gnu-ld 模式须等于 metadata。
22. supplied-native proof 是原 Safe Core 的 5 个实际 SMT obligations；原对象/最终 ELF/源与所有 query 原文必须绑定。unknown/unsupported/refuted 或缺 query 都停止，不以字节相等代替独立证明。
23. 正例 evaluate 实际包含 baseline/candidate 各 1 reference batch 和 1 native batch：共 24 VM case observations、24 native measured calls，0 warmup、1 repetition、无计划 trap。这仍是 12 个逻辑用例。
24. 原 integer u64 输出必须逐个完全相等，包括 ±0 的不同字值、subnormal、最大有限值以及拒绝时返回 exponent sentinel；没有在 HIA 中计算浮点 continuation，也不是硬件 CAS 或跨 64 word 原子更新。
25. 四反例是 negative_u64、above_u64_max、floating_number、boolean_as_integer；各用独立 context 并先取得其实际 build，随后必须精确 rejected/E_HIA_ARGUMENTS/admission/原 message。
26. 这些反例预期在 service 中对 baseline/candidate validate_cases 后、任何 reference/native 启动前拒绝。更早的 schema/context 失败和 completed/incorrect 都失败；不会借原旧错误结果通过。
## 5. 完整输出、费用和停止
27. 正例要求四个原 runner 返回0、report complete、实际 process-group absence、四份过程输出 receipt 与八份 stdout/stderr 原字节全 SHA/长度相等；stderr 允许非空，但任何截断/EOF 未确认/保存失败均不能通过。
28. 原 repair 的 cumulative 2 MiB stdout / 65536 B stderr 是 retained-byte 上限，不是 communicate() 峰值内存硬界。旧未保存 child stderr 不回填。
29. artifact 阅读仅正常 hia_read，至多 256 refs / 2048 pages / 单件32 MiB / 总128 MiB，逐页关联并最后整件 SHA；超限是本新 run 真实失败。原 state store 全部保留且写完整库存。
30. 成功末尾只读已 checkpoint 的本次 state.sqlite3，保留全部 costs、requests、5 budgets；必须36个有key请求终态、5 context、0 slot/lease/version、四负例 used_native_ns=0。此 SQL 观察不执行 service 或重放 intent。
31. costs 的阶段墙钟和 native case call latency 不相加伪称独立总成本；外层总墙钟另记。Linear MAC 对这个 word fixture 不适用；模型调用0，但 full_search_cost_complete/net_optimization_benefit_proved 保持 false。
32. 第一处非预定错误、任一不完整/UNKNOWN、预算/身份/输出失败立即停止后续35步。已有 running/unknown intent 保持；不自动换 key、释放 lease、adopt、rollback、重试或继续旧 flow17+。
33. 外层 only waits its actual worker；inner runner 的 group 确认靠四份实际 receipt。若 worker 在 service 后失去终态，不从外层 group absent 推断所有后继完成。
34. RESULT 的 elapsed/output bytes 是写 RESULT 前的快照；OUTPUT_MANIFEST 包括完整 RESULT 并排除自身，最终 H0/完整 EOF 与最终 bytes/deadline 必须由根代理一起采纳。晚写入失败不能被先前 passed 字段遮蔽。
## 6. 发布与执行责任
35. 本组不改修复树或现装 runtime；原 V1/V2/V3 源和 negative_u64 历史均保留。所有新 Python 源无 future import。
36. 根代理逐组审阅/发布，绑定真实依赖及 admission 后独占 H 派发；本代理没有派发任何 metadata、Core、Native、SMT 或 HIA。真实结果可证明该固定普通 worker 的 12+4，不能推出部署已完成、四模态 evaluator 或全局 NDU。
