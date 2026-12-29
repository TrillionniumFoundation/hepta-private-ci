# ck04d：输入信任更新、独立读回、Colab 条件界与 FULL94/dataV2

本检查点保存四条已发生的实际工作及一条明确失败的后续元数据链。“小包”是选中原件的完整副本，不冒充完整科学归档。各成员字节数、SHA256、CRC32 和 EOF 核验记录见 [MEMBER_INDEX.json](MEMBER_INDEX.json)；原科学归档的位置和完整 pin 见 [REMOTE_ARCHIVE_REFERENCES.json](REMOTE_ARCHIVE_REFERENCES.json)。

本次整理只读取既存原件、核字节及 JSON 关系、构造确定性 ZIP。没有 H 调用、模型/数值/reader 重执行、Git tree/commit/ref 写入。最后发布和实际执行由 root 负责。

## 1. 当前结论及范围

| 范围 | 已保存的实际结论 | 仍不能推出的结论 |
| --- | --- | --- |
| e668 两候选输入信任更新 | 同一 current W 和一次 fresh Jbar 生成两个固定候选，选择 1/512，接受一个本地 W 更新 | 四 H 全部上升、foundation tower 训练、外部 owner 已采用、全实数效用或全局最优 |
| 11826 独立保存读回 | e668 的 40,864 成员完整 SHA/CRC/EOF、三 scope typed 图、两候选及唯一选择关系通过 | 全部历史归档已重新审完、hard/model 梯度重执行、完整实数 NDU 改善证明 |
| b370 真 Colab 条件界 | CPU 科学任务、取回及 owned runtime 释放有真实回执；机器界仍 `BOUND_INCONCLUSIVE` | 无条件 Stop 最优、四槽支持不够、基础算术误差合同已全域独立资格 |
| FULL94/dataV2 | 完整 72 lanes、26 native commands、16 contexts、一提案，生产者 `ACCEPT_LOCAL` | 独立 reader 已通过、部署采样、encoder W 更新、与 e668 异目标值直接横比 |

FULL94 独立 reader 的终态准入没有纳入本检查点，仍保留 pending。生产者 PASS 不替代该门。原 RESULT 的 pending 字段保持原字；后续闭合范围由单独实际回执说明。

## 2. e668：一次有限候选更新

源 MF `e6681947706baf33d650bde61357c0e124d5943ef7d73b4d54c7491f32ed81a5`。实际 job `1a2bffc1790-49c7-11024`，normal 1,656 B / `4b166506c9465f4c8c23334aaa66ab9a167bc231ee4533ee1d8d6a125f40cfa3`。实际使用 CPU23 的原 508 B wrapper；它与较短生成模板不是同一请求字节，不能互换来源。

步长固定 1/512 和 1/8192，先从同一 current W 和本轮 fresh Jbar 生成，再分别取得实际 projection 和 N2 端点。每候选逐 6,144 个 unit 坐标核漂移不超过 1/1024；两候选均通过。实际计数为 3 N2、24 Linear、24 pool、1 shared J VJP、2 proposals、38 native commands、24 contexts，0 new foundation calls。

最终选择 choice 0，即 1/512。原 W pin `4418e8d455b108077c6b60a1da05ab8fe8573012f4e45176ab1df0b4e4fb3433`，选中 W 为 1,572,864 B / `73bf74aededdc1bd88b05837dbbefd93272947af23208ead0e9ab9a0a3b97b20`。接受计数 1，`external_adoption=false`。

| 保存的实际值 | current | selected |
| --- | ---: | ---: |
| J | 0.7458153603670373 | 0.74581683561642 |
| H_T | 0.7096738399591629 | 0.7096738399591629 |
| H_I | 0.9890257374324366 | 0.989025738511934 |
| H_A | 0.9993918360078837 | 0.9993917653501179 |
| H_V | 0.9801648814721027 | 0.9801644009352206 |

保存的 J 字值差为 `3321966285 / 2251799813685248`。四 H 非下降诊断 `[true,true,false,false]`：音频和视频 H 下降。本 profile 按有限准入集合的实际完整 J 选择，`four_H_floors_required=false`，不能写成四模态全部改善。

固定 η=4、state-dependent ψ 和费用合同保留。这里只有共享最终 W 的更新，梯度限于原条件 hard table；不声称量化/IEEE 全链精确导数、true hard generator 或 foundation tower 梯度。

原件见 [e668/SELECTED_ORIGINALS.zip](e668/SELECTED_ORIGINALS.zip)，摘要见 [e668/SUMMARY.json](e668/SUMMARY.json)。原 RESULT 的独立读回 pending 字段未改；下一节记录其后独立发生的准入。

## 3. 11826：独立保存原件准入

reader 源 MF `11826f1bec0a91b35bf912582d3058bf46ef3a4976e23323770ab8f05c0ce0b0`。实际 job `1a2c03cc9aa-49c7-11d76`，normal 966 B / `c1773a2add886031c9fc2196908136405edcca20e89b0ad0b2c7f9913b22808a`。

远端完整读取 e668 的 40,864 成员，逐项核 SHA/CRC/EOF；展开成员合计 273,477,222 B，ZIP 自身 284,068,652 B，两者统计量不同。三 scope 图、149 native callbacks、12,288 候选输入坐标、两落点、共享 bar、唯一 selection 与 owner 关系已核，共 139 报告批次、8,854 行。

实际 RESULT 25,081 B / `576aa090766336c9e5cfc5c5096a0033f5db27c2d29977fbe87dca3edd604da5`；root 实际准入 2,473 B / `dc5d73e017a9068f040568fdfa5d36bb1e07f4db46aff1ecab1515a6b3cf33a3`。SOURCE_BEFORE/AFTER 均同一 175 B 原字文件。

新科学调用 0，未重做 exp/log/cubic/codec/native/Torch/目标载入。`old_prior_archives_reaudited_here=false`、`whole_real_NDU_improvement_certified=false` 保留。本次只发布小原件及完整自身归档报告；26,193,228 B 自有归档和 284 MB producer 归档均未为 ck04d 重下载。

原件见 [reader11826/SELECTED_ORIGINALS.zip](reader11826/SELECTED_ORIGINALS.zip)，摘要见 [reader11826/SUMMARY.json](reader11826/SUMMARY.json)。

## 4. b370：真 Colab 计算完成，但机器界未知

源 MF `b3703d28454515119a95ce6750e4d10797340e7613114602f0001d50f96cb5b9`。实际 Colab 科学 job `b5a7f5d9-a5b8-4bdb-9a73-32679ef10a89`；正式 execute `1a2c043e50a-49c7-11eca`、collect `1a2c0480be2-49c7-11fac` normal 均完整成功。

实际账号 tomas、CPU、Python 3.13.18。科学子进程采用 private CPU 600 s / AS 16 GiB、CPU soft/hard 550/560 s、单 CPU affinity、nofile 64、单文件 4 MiB；没有声称 cgroup 或整 kernel 汇总资源强制配额。完整私有输入在计算前后均全字读取。

COLLECT 原响应 `state=COLLECTED`、`compute_succeeded=true`、provider terminal `succeeded`。release effect 为 confirmed；正式 release receipt 为 `phase=released`、`owned_runtime=true`、`owned_kernel=true`、一次 release submission。这里是本任务资源的真实收尾，不是当前其他资源可用性的保证。

实际有限计算产生 722 个 DP cells、16 个 finite-word operations、2 个新 DP 表、128 次 real-root bisections；另有 61,910 字符比较、42 项 exact Taylor、128 个 physical envelope steps。0 原 model/native/codec/target-loader 调用不等于“没有新计算”。

| 原保存界 | original gain box | range only |
| --- | ---: | ---: |
| ASCII superset sizes | `[94,3,1,1]` | `[94,94,1,1]` |
| text quality upper | 0.6842105263157895 | 0.6842105263157895 |
| ideal active upper | 0.7190446404946639 | 0.7190446404946639 |
| Stop exact | 0.7191079909160465 | 0.7191079909160465 |
| machine active upper | 0.7308427142491668 | 0.7308427142491668 |
| machine conclusion | `BOUND_INCONCLUSIVE` | `BOUND_INCONCLUSIVE` |

理想界比 Stop 低约 `6.3350421e-5`，机器上界仍高约 `0.0117347233`。原算术/16 项 dot 包络条件及 gain-box 的 expm1 条件仍须成立；`primitive_contracts_independently_qualified=false`。没有证明无条件 Stop 排除、四槽支持无能、支持扩张必需或实际分配改善。原 af26 HOLD 和较宽界 inconclusive 没有被成功进程改写。

完整五件科学产物、stdout/stderr、router receipt、输入正文及正式执行原件见 [colab_b370/SELECTED_ORIGINALS.zip](colab_b370/SELECTED_ORIGINALS.zip)。execute/collect 日志各由 LOGS01/LOGS02 按原 offset 拼接，原封套保留；没有把追加换行的 JSON 副本冒充原 stdout 字节。摘要见 [colab_b370/SUMMARY.json](colab_b370/SUMMARY.json)。

## 5. FULL94/dataV2：生产者完整，独立读回待终态

源 MF `08675c0b22d291b090d45d5462c54caf0945a8ecfe86652aed7352edd66c4cda`。实际 job `1a2c0341fc9-49c7-11bb1`，normal 1,192 B / `373aec5ff438eb7ac741f954e491bf28399d537a150b7e0b4e31a641dc85b257`；binding 8,650 B / `38be45d868b73a0d9b823d1349d4ffdbce4e08ff3e3998ffaf6b591a0012f759`。

完成 36 generate + 36 score lanes、26 native commands、16 contexts、2 N2 forwards、一 bias proposal，得到 `ACCEPT_LOCAL`。J 为 `0.7333402536923707 → 0.7333402579266374`；H_T 为 `0.6937013803616605 → 0.6937013878423267`；另三 H 原字不变。精确差为 J `9534721/2251799813685248`、H_T `67379851/9007199254740992`。

共享 projection W 前后原字相同，optimizer steps 为 0，encoder updates 为 0。这里改变新 FULL94 output-law 的有限 bias 参数；效用定义不同于 e668，两个 J 数值不能当成同一目标的跨实验排名。它仍是离线完整枚举，`deployment_sampling_implemented=false`。

实际 RESULT 290,811 B / `46efeb8f26e9000465f4a479366faf9a9c597f0ec47e6fb22c07e31836d9694b`。原 ZIP 334,383,622 B / 124,110 成员 / `540a5e092aff6c38b0f785cf7422b7513fda714485950385ec6efb64e808a0bb`；25,394,433 B 的 ARCHIVE_REPORT 仅保存 file_info pin，正文未为本检查点下载。独立 reader 必须实际完整读取后再追加其准入，目前不写已通过。

选中的 `terminal_actual_decoded/INDEX.json` 是 153 个 performance samples 的索引，不是 retention INDEX。原两次 /home 失败小件和本次 normal/result/process/receipt 见 [full94_dataV2/SELECTED_ORIGINALS.zip](full94_dataV2/SELECTED_ORIGINALS.zip)，摘要见 [full94_dataV2/SUMMARY.json](full94_dataV2/SUMMARY.json)。

## 6. 时间与资源按实际采样阶段陈述

| 实际任务 | work / scientific wall (s) | whole wall (s) | self CPU user + system (s) | max RSS (KiB) |
| --- | ---: | ---: | ---: | ---: |
| e668 producer | 2930.779576 | 2975.827505 | 1364.228731 + 33.799603 | 689120 |
| 11826 saved reader | 180.987181 | 184.802573 | 173.500997 + 1.215997 | 361848 |
| b370 Colab scientific child | 6.628229 | 同一 scientific child 窗口 | 合计 6.509471 | 113688 |
| FULL94/dataV2 producer | 1451.663320 | 1558.899418 | work 1087.537178 + 41.974633 | work 403848 |

FULL94 closing 为 107.236099 s。归档后快照 max RSS 为 579336 KiB，位置不同于表中 work 记录，完整原值在 receipt。CPU 范围不能与 child 或整个 normal 混同。没有将 wall−CPU 当成 I/O 时长，也没有据不同源/存储/负载的运行宣称排他因果或速度倍数。

## 7. 必须保留的未闭合链

三 scope 源安装 `1a2c0545c65-49c7-12251` 的服务终态为 `effect_unknown` / 125。它有 child exit 0、installer body 232 文件/129 AST/约 1.677 s 的通过记录；但 stdout drain 截止使 `output_complete=false`、`output_durable=false`，并有 cleanup reader 未停止的原记录。不能据 body PASS 把原 normal 重标 succeeded，也不猜测其底层根因。

其后 metadata `1a2c05af6f8-49c7-123c2` 独立完整 succeeded0。再后的三 scope extractor `1a2c05e407b-49c7-12467` 已真实 failed1，5.626505 s，0 新科学调用，错误 `Original exact rational is canonical and reduced`。原封套和完整失败 stdout 见 [pending_runtime_boundary/SELECTED_ORIGINALS.zip](pending_runtime_boundary/SELECTED_ORIGINALS.zip)；[SUMMARY.json](pending_runtime_boundary/SUMMARY.json) 保留三种不同状态。未来修订不属于这里的已运行成果，也不改变已通过的 11826。

accepted-owner continuation 是另项 source-only 工作，不是 e668 的已执行续轮。原 a5d5 reader 的 AC-B01 输入 cap 阻断保留；新 aa2e V1R1 只是单处 cap 和新 reader namespace 修订，独立源审已完成，实际仍 null，不能预填未来 PASS。精确交付与独立 peer 的不可变引用见 [SOURCE_ONLY_FOLLOWUPS.json](SOURCE_ONLY_FOLLOWUPS.json)。

## 8. 包结构与发布边界

五份 `SELECTED_ORIGINALS.zip` 合计 91 个成员。固定时间、mode、排序和 ZIP_STORED，两次生成得到同一完整字节。内置 MEMBER_MANIFEST 为避免循环不包含自身；自身 pin 由外部 MEMBER_INDEX 覆盖。全部成员原字核大小/SHA/CRC/EOF。

四个已执行范围的完整源由 [SOURCE_REFERENCES.json](SOURCE_REFERENCES.json) 的不可变 Git blob 和 whole ZIP pin 引用，不重复制大闭包；源字节本身不等于执行证据。[FILE_MANIFEST.json](FILE_MANIFEST.json) 列出所有其余发布文件；[PUBLICATION_STAGES.json](PUBLICATION_STAGES.json) 只建议新增路径分组，每 stage 新增文本行数不超过 489。

不重复下载/上传远端大型科学归档，不改旧失败/源码/结果，不代填未来 normal/flags。HIA 后续完整 ledger 由 root 另行保全，未并入本检查点四个科学范围。
