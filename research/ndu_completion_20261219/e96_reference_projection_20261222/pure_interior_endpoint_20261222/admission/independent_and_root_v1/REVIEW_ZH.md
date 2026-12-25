# Pure-interior endpoint admission revision 02 独立限定审阅

## 结论与范围

两处原身份阻断在本次源码中已修正；已读范围未发现新的确定阻断。本结论只覆盖保存字值来源准入及相邻 prerequisite 分支，不表示新的物理端点可执行或通过，也不把原 C2 安装失败视为恢复完成。
审阅根：/home/qian-qi/.cache/ndu-e96-pure-interior-source-282018167c22-v1/endpoint_admission_review_v2。
SOURCE_MANIFEST.json 为 1465 B，SHA256 3af0b0bb913ddeeacccc8aadc26bc49317e1fc5eadc1a6e48975eef8cb0abd43。
完整读取本包 10 件 88974 B，另 13 件固定父源、消费者、producer 和清单 155962 B；合计 23 件 244936 B 首末全文、bytes、SHA256、版本相同。逐件记录见 READ_IDENTITIES.json。
本轮未重新读取全部 66 个字值结果正文或 7 个 checkpoint/role 原件，只核其完整保存 manifest 与新输入映射，并沿用此前实际字值限定审阅。没有 import、AST、形成字值、LP、模型、AD、NPZ、exp/log、H、安装或 Git 操作；未打开控制侧件。

## 一、两处最小修订的机械证据

REVISION_02.patch 为 9849 B / 24ee9eaa42c08dead782779ba08e23a87bc5ba1d8d4424e9543edafd5c0866b2。
从精确旧 e96_endpoint_inputs.py（21733 B / e3dd1341ffd3c02ecaabbd62587c73da63e1862ab8b9079452e7fccc481c8856）逐 hunk 重建，新文件 22315 B / 492bd9309b9d122cfdd6bf58c0a4c1e2e1dce42bb81cfa5096a305b39a870471 完全相同；7 hunks，17 增 / 11 删。
从原 frozen_v2/execution/e96_prerequisites.py（11231 B / 77add6ea6b8b5babd1870c6f4d3a8adfd728ad55292adeef42ca49199c033a6f）重建，新文件 11760 B / ff9e26070749540bc2247e3f1a655c4f30f2bb2098aa7564f9990fe0b0f33c66 完全相同；3 hunks，14 增 / 8 删。
总计 10 hunks，31 增 / 19 删；没有改旧冻结树。候选清单全部 payload 的本轮重算文本 SHA 与工具和清单一致，发布组实际为 340 / 298 行。

## 二、新 stdlib 实际字值来源

load_tables 明确固定新 stdlib 输出根、源清单 a369067f…、真实 AUTH schema/key 与 stdlib RESULT/MANIFEST schema；同时单列原业务入口 dbe6a4ab…、纯内点核 4183c5ed… 和 158 文件 stdlib profile 990268d3…。
源发布 5ce481e112538616f902918f9b67fbc2bdc95f70 与实际结果发布 0d5c595db30fe56c47ff292777046b4fe6baed00 分开。H 1a2a9ce605a-d253-20178 是固定来源的 Root 已核终态投影，本轮没有再次查询该 H。
对实际 MANIFEST.json（7513 B / 917f072ee9535c90b90438bdaf08c4abc7a3e3b9f6197eef37dc9ebf8abea0f7）做完整文本读取；65 个成员的路径、bytes、SHA 与新 ROBUST_WORD_INPUTS 全相等，清单自身的第 66 个 pin 也相等。
另 7 个 E96/原字来源与旧 frozen_v2 的 ROBUST_WORD_INPUTS（15595 B / 0bd4c334…）逐项路径和 pin 相同。WORD_STAGE_INPUTS 保持原 8917 B / c567899f…，19 输入身份和原数值 lineage 仍相接。
AUTH 的实际 source publication 与完整 source manifest 绑定；新版来源声明不声称旧 NumPy/Torch venv 身份，也不在这里准入物理模型运行库。

## 三、3 个见证、24 个槽及两端独立消费

固定完整集合为 66 个 word 文件加上述 7 个来源。3 个 alpha=0 独立检查必须 positive、完整 2048 行、一次扫描、96 点、原 interior proposal pin、无 primary proposal、无复制 mixed gap。
6 个 matrix prepare、24 form、24 independent check 加 3 个 interior check，共 57 API；每项必须 attempted/returned/saved、唯一 label、原文件 pin 与完整 observation 相同，不能用 compact 成功标记代替。
每槽仍消费显式 slot：原 96 个实际步和 rounded words、1536 hard + 512 root bounds、固定 512 个唯一 IDs、同 64+32 原 bias、方向等于该 seed 的新纯内点见证。qualified/rejected/unresolved 三态和实际合格数量检查保留。
原 STEP600 pin、21 roles、两段 bias role pin 仍相接。child 与 parent 分别完整 load_tables，并对去除实际 timing 的完整 observation 和 candidate packet 逐字段相等，不把两次费用合成一次。
源码仍先保存 primary，再独立记录末次读/close/checkpoint 的 cleanup 错误；原读失败或末次身份变化不能成为端点拒绝或成功。

## 四、旧资格与新 caller 范围

e96_prerequisites 的旧 word12 分支及旧 word_program_manifests 表保持；旧 12 例 / 19 API 只证明不变数学核。新 actual_word_program_manifests 单列 11 项，不把旧 actual schema 或旧 63 文件 / 54 API 当新结果。
新 RESULT.qualification 严格五字段与实际 stdlib producer qualification() 返回一致：result、H、source_manifest、限定 scope、new_caller_qualification_claimed=false。没有把新 caller 未经原 12 例覆盖的事实置为 true。
实际分支固定新 65 个 manifest 成员、66 全文件、57 API、3 个新 alpha=0 check；完整逐文件与逐槽消费仍由 child/parent 的新 load_tables 完成。
baseline115 复用表只移出 execution/recovered_runtime.py 与 execution/runtime_extra.py，64 项变 62 项；两件加入未覆盖表。旧 mixed20 数学表、word12 名称/manifest 表、三旧资格来源均相同。它们尚须新的显式运行库 epoch 与最终 gate，旧资格不会自动覆盖修改后的 runtime 文件。

## 五、原实际五门与调度边界

本轮补读旧固定 e96_backtrack_runtime/prototype/saved、e96_saved_outputs、e96_saved_reference、e96_staged_decision，身份均与原 SOURCE_FREEZE f9baab283… 一致；只核新来源的消费接口，不重审整棵旧科学实现或重跑旧资格。
candidate packet 的 fixed-robust-word schema、完整 source_bindings/model_bindings 和 k-major 排程保持。child 把全部 24 槽交原 Search，合格才启动；完整 trial、恢复与 evidence_closed 后才提交选择，首过停止及后续明确不运行由原未改 Search 负责。
e96_staged_decision 与 parent slope 仍各自解析完整真实 p（32768 位 reader），核 p>0 与精确 p/4；不是从纯内点正性直接推出实际 Armijo。
cheap 三门仍为质量非降、像素误差非升、实际路径 MAC 非升；cheap false 时 CE/Armijo 为 None/not_evaluated。接受仍需原完整 CE、root 严格增及 quarter Armijo 共五门全真。原全数组/两参数块恢复/父重新折叠等门没有在本修订中删除。
新的 source_bindings 描述 schema 由完整 packet 透传并父端同值比较，所读消费者不硬编码旧 pure-source 描述 schema；不触发此前 saved_outputs 的旧入口 schema 问题。

## 六、实际固定输入预算与未完成事项

73 份文档一遍为 16004773 B，最大单件 883879 B；两遍为 32009546 B。另两计划 17349 B 和 8917 B 各读两遍，成功路径共 150 次完整读取、32062078 B，低于原 256 次 / 42 MiB，未提高帽。
原件 gzip 只作固定字节身份读取，不解压；本准入不重新形成或独立求值字值、矩阵、LP、模型。失败路径同样保留已经发生的读取及首错。
本包仍不是完整物理 assembly。WORK_PLAN/contract 的 proposal/admission 配置、新运行库 profile/gate、最终 SOURCE_FREEZE、同 freeze 十状态资格和 prelaunch 必须由后继实际接线明确完成。
Root 后续已报告 C2 离线安装因 pip user_agent→distro→子进程触发既定写域拒绝而失败；该失败不由此源码审阅消除。本报告没有读取未来 C3、D 或新的物理端点结果，也不把 3 个正参考见证当实际 pixel/MAC 改进。
