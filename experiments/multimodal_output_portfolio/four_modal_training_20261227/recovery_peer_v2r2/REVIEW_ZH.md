# B v2r2 恢复版独立源码审阅

## 结论与范围

对这份冻结修订的完整增量和相关消费接口，**未发现确定的源码阻断**。这是一份源码审阅结论，不是新 B 恢复已运行、已完成或能在固定资源内完成的证明。原 B 作业 `1a2b70297f3-d253-3ccb1` 仍为 FAILED / exit 1。其失败源码、正常控制、两个归档和已经返回的监督描述符保持原身份。

本次完成 307 项文件与 metadata 检查，全部通过：当前 80 source + 6 executor 文件逐一核 bytes/SHA；与旧 76 + 6 闭包比较，77 个旧成员逐字相同，只有 3 个旧 source、2 个旧 executor 改变，新增 4 个 source 成员。11 个数学核心全部逐字相同。对新恢复模块、三个修改的旧 Python、外层执行器、PLAN、三个输入/授权/请求模板、恢复协议和完整 diff 做了全文阅读；对下游旧接口进行了额外接线阅读。详见 `READ_LIST.json`，不要把其余仅哈希比较的成员记成此轮重新语义审读。

本审未 import 候选、调用其函数、重复 AST/编译、访问远端、打开新目标或执行任何模型、codec、native、训练与科学资格。`verify_metadata.py` 只读本机源码、manifest、已保存的正常控制与原失败 metadata；它没有从 descriptor 或 payload 路径取数据。

## 1. 路径修复与目标门

旧错误把描述符内部的 `private/targets/{m}.raw` 拼到已经转运的 `files_root` 上。新恢复准入先通过原 `admit_target_release`，再从同一已接受的 operator ledger 取得每个 row/mode 唯一的 `destination_file`。它要求原 descriptor 名仍精确是 `private/targets/{m}.raw`，实际目的地精确是 `files_root/targets/{m}.raw`，且 bytes/SHA 与原承诺一致。TargetIO 再次核这三项，最后调用未变的 bounded `file_read`。没有创建兼容链接、搬移目标或把其他目录当备用入口。

原 A 的完整 192 payload 与 typed/ACK/两 ZIP/正常控制门仍在。新 `TargetIO` 使用同一 `baseline_generation` receipt，并核 generation seal 与实际独立 R 的 generation identity 相等；此前的 operator 读取和失败 B 的两个 descriptor 返回均被保留。新字段明确说本次恢复还没有 source release，不能据此声称项目历史上未读监督。

本次正常完成时，新的目标源调用仍为 2 descriptor + 8 payload + 8 decode。随后 shared 与 Direct 只复用不可变的已释放目标缓存，各自完整输出封口后才读取该缓存。原 A 的 192 是首次监督前的输出；shared 192 与 Direct 128 是监督后的 development 输出，不能称新盲测。

## 2. 跨版本准入没有重写原 A

`mm4_recovery` 保存并核对完整旧 source/executor manifest。原 A/R 的 `admit_stage_a`、`independent_readback`、`restore` 使用旧 MF 与旧文件列表；新 child、phase、SOURCE_AFTER 与新 publication 绑定新 MF。旧 proof 的 `source_manifest_sha256` 没有被替换成新值。

新 `consumer_source_bridge` 另行绑定旧 source/executor、当前 source、同一 generation identity、同一 handoff capture SHA、原失败 job 和精确 source delta。`require_saved_generation` 只在来源不同的情况下走该显式桥；原来关于正常成功、两完整归档、192 payload、完整 typed 图、同 observation/owner/kernel/critic 的条件仍继续执行。外层 `mm4_success.verify` 在六个新 B phase 上要求当前 MF，并在 `score_saved` 路径再次消费该桥，没有把旧 A relabel 为新 producer。

本审额外追踪了候选构造与 target cache。未改的 `modal_proposals.propose` 让新 actuator 的原来源字段沿用旧 owner 来源，另用 `proposal_source_sha256` 记新提案实现。因此 shared 输出、Direct 输出与旧 target binding 中的 source 字段仍一致；当前执行代码身份由 phase admission 单独记录。这不是遗漏更新来源字段。修改 TargetIO 的文件 SHA 只形成新的 reader metadata view，原 A 的模型、数组、输出、receipt 与身份不重构。

## 3. 原失败准入与真实次数

新合同的四份旧 normal 原件，以及 PROCESS、STUDY_FAILED_PREFIX、ACTUAL_PHASE_CONTROL、两个 receipt，逐一与已独立读取的实际失败原件吻合。原失败门要求真实 failed 1、完整 durable 两流、未超时/取消/重试、原 source/executor 未变，两个 FAILED 归档同时完整保存通过；完整归档不等于科学成功。

精确旧前沿是 8 次 named 尝试、6 次返回、2 次失败：targets 阶段 7 次，baseline_score 阶段 1 次。两个 descriptor 完整返回，第一份 payload 的打开失败，payload 返回与 decode 都是 0。训练、shared、Direct、summary 没有开始。

独立原件审计另外确认：旧 B 的 native 进程确实启动，完成一个 HELLO 请求/响应后因失败被 abort；0 LINEARIZE、0 VJP、0 QUIT。新恢复协议已区分此事实与 reserved/returned scientific work 全 0。不能把后者改写为没有 native 进程或协议 I/O。该更细事实位于独立只读失败审计包，旧结果不覆盖。

新 B 的原数学矩阵仍是 targets 22、baseline_score 463、training 59、shared 1491、Direct 749、summary 1，共 2785。成功链 A + 本次 B 为 1102 + 2785 = 3887；再加旧失败 8 次，累计为 3895 次尝试。成功时累计科学 descriptor 返回为 4、payload 返回为 8；此前失败 payload 打开尝试另列。新 B 16 次 LINEARIZE、0 VJP、320 个新 payload，未增加重做 A、encoder、compile、LP 或 FD。

## 4. 时间与执行边界

代码用旧 A 实际工作 `110.95357892313041` 秒与旧失败 B 的 PROCESS 工作 `79.78874542890117` 秒共同扣减 1200 秒。按这两个保存的 F64 词解释成精确实数，进入新 admission 之前剩余为 `4334728710145 / 4294967296` 秒，约 `1009.2576756479684` 秒。之后还要扣当前恢复准入时间；不能把这个数当新科学可用的完整净预算。

原 `A_plus_B_work_seconds` 字段继续表示成功 A + 本次 B；新 `A_plus_failed_B_plus_recovery_work_seconds` 才是含旧失败的总账。运行门实际按后者相应的 allowance 检查，没有靠旧字段隐去失败耗用。普通入口保持 1470 秒、child wait 1320 秒、CPU soft/hard 1250/1300、2 GiB 地址空间、1 CPU、nice 15；所有 raw/ZIP/磁盘门不变。native 子进程 CPU 限额仍独立，协议没有冒称这是进程树总 CPU 上界。

请求模板固定独立 `-v2r2` root、`first_training_recovery_q1` output 和唯一新 key。commit、publication SHA、input SHA 仍为明确待填值，publication 的 source readback 与恢复授权仍为 false。模板本身不授权 START。旧失败四份正常控制还必须按固定目的路径 create-only 安装并逐字核验；本审没有假定这些远端安装已经存在。

## 5. 成功门、保全和尚未证明的边界

已核外层 `mm4_success.verify` 的六 phase 计数、typed/ACK、192 + 192 + 128 payload、50 项完整菜单、保存词阈值及同信息静态/Direct 比较接口。继承的 `modal_proposals`、训练和费用源码逐字不变，本修订不提高数学阈值、不换候选、不删除负结果。退出成功仍要求 child、sourceafter、完整科学归档、外层归档和真实 normal 全部成功。

本恢复外层和 child 明确判断 `preserve()` 返回中的 `preservation_passed`、`within_fixed_cap` 和完整 CRC/SHA/EOF 标记，未复现另一个 prospective bridge V1 仅捕获异常、漏判返回失败的缺陷。后者是独立保留的问题，不由本修订静默覆盖。

资源方面保留一个非阻断的具体观察：child finally 把 `result`、`live` 置空，但局部 `bundle` 仍持有 `bundle['live']`，所以 `gc.collect()` 不能据此保证原恢复图已释放。当前记录明确不承诺 OS 峰值内存或归档按时完成，归档本身仍采用有界流式读写；本静审没有发现由此必然越界的证明，也没有把它记作已通过内存运行门。实际新作业若获授权，仍需遵守原资源与完整失败保全。

## 精确结论

当前冻结 source MF 为 `128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0`，executor MF 为 `fa9ac57a842b0edb9f2dc4c826aca580a6772da2d23effe48da2432312f1739b`。在上述增量与消费接口范围内，未要求修改该冻结候选。原 B 保持 FAILED；本报告只支持根继续独立发布/物化/实际授权流程，不替代任何尚未发生的新运行结果。
