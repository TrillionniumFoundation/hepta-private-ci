# Exact finite belief28：GitHub Actions 运输 V2

状态：SOURCE_ONLY；尚未运行 metadata freezer、Python AST、28 例资格或 workflow。V1 原件及完整 blocked peer 保留，V2 仍待独立差分和 ROOT 最终 RUN 门。

## 1. 固定范围

本任务是首次独立 exact finite belief28 资格。28 个固定合成案例、8 个正例/合同结果、20 个拒绝例、28 次 core.update 和 8 个独立整数参考保持原科学源码。没有 Torch、权重、媒体、网络采集、native、数值根或训练。旧 metric UNKNOWN、其他未知作业和 M0 ACCESS_GAP 不受本任务改变。

运行器仅适用于 Linux、CPython 3.12.16、隔离 -I/-B。现有 SDK 作业曾观察此版本，不证明新 setup-python 或当前 runner 已可用。setup 或准入不满足时停止，不能换版本、request 或扩大预算重跑。

## 2. 不可变首次 push

先普通 FF 发表待执行的源码/运输/RUN，再取得父 commit B。最后 activation commit 只能 ADD 固定 workflow 与固定 admission 两件，单父为 B。workflow 内写 B、RUN SHA 和 guard SHA，admission 绑定 workflow 原字节及 B/RUN，不让三者形成自引用。

只允许 main push、run_attempt == 1、before == B、after == GITHUB_SHA、非 forced/create/delete。guard 另读实际 Git 单父与精确两项 ADD，并检查 B 不含 admission。无 schedule、workflow_dispatch、自动 retry、rerun 或其他会话操作。最终授权尚未写入模板；不可将模板直接激活。

## 3. 原 portable freezer 在同一 job 内执行一次

科学目录精确包含 43 原件：V2 manifest 列出的 41 件、原 manifest 自身及 ROOT V2 科学 delta peer。它们的 354947 B 和每件 SHA 由 RUN 预先冻结。旧未恢复的两份 metadata 继续仅作为 reference，不伪称原完整包恢复。

四个 metadata 输出开始时必须不存在。运输在实际 source hash 和边界核对后，单独子进程执行原 freeze_qualification.py，仅传原 draft SHA 和 ROOT peer SHA。此程序只做标准库 hash/AST/来源门，不导入候选、不构造案例、不调用 update 或参考。

四个原始输出固定为 SOURCE_FREEZE_V2.json、SOURCE_LOCATIONS_V2.json、AUTHOR_STATIC_REVIEW_V2.json、QUALIFICATION_CANDIDATE_V2.json。它们不在 43 项 source freeze 内。确认 metadata 子树 ECHILD 后，运输逐字复制四件到 results/metadata，并在 RUN_RECEIPT 记录实际 bytes/SHA、原路径及 before/after 关联；缺件、失败或 AST 门失败均为 0 次科学启动。

EXPECTED_SOURCE_FREEZE_BYTES_V2.json 是依据原 43 输入和已读 freezer 序列化规则预声明的预期字节，放在运输目录，绝不放入精确 43 件科学目录。它不是执行产生的 freeze，也不是 AUTHOR PASS。原 Python freezer 实际输出必须与该预期身份完全一致；不一致即停止，不重造或修改实际元数据。

作者 metadata 实际应报告 43 source、25 AST、1 个 update call site、0 candidate import/fixture/update/reference。运输再次执行自己的实际 AST/import 闭合门。当前这些计数是冻结验收条件，尚无真实 AST 结果。其余三件生成身份只能在实际生成后记录，不预造“已完成”报告。

## 4. 同一预算

专用 Python guard 设置并真实读回一个 CPU affinity、AS soft/hard 268435456、FSIZE soft/hard 2097152；CPU rlimit 110/115 秒。科学入口自己的 60 秒门保留。metadata 等待至多 10 秒，加既有至多 5 秒清理；metadata、两阶段间的 source/AST 门、科学等待及清理共享 90 秒树总账。

科学启动前必须还剩至少 72 秒 job 余量，且计算出的科学 supervisor wait 至少 65 秒。wait <= min(84, job_remaining-7, combined_tree_remaining-5)。不是先给 metadata 90 秒再另给科学 90 秒。完成后再次检查共享树实测时间。

workflow 首步骤记录 monotonic，专用 Python 使用该标记的 108 秒持久 expiry，最后 print flush 后和 disarm 后仍检查时钟。GitHub job timeout 2 分钟；setup/checkout/upload 计入 provider job 实际 wall，不能以 Python 时钟代替平台总时长。排队时间、provider hard kill、丢失 runner 和 artifact 缺口另记。

AS 是进程限制，不能称为 aggregate cgroup 内存证明。checkout/setup/upload 助手不受本 guard 的 rlimit。当前 aggregate memory 限制未验证。

## 5. 原监督器历史与 R2 修复

原 completion_supervisor.py，SHA 8ab67a16fe91aa72a7daf8d3fb18d79d593b729424dd67961f3f016d89e43bde，完整保存在 V1 历史。V1 的内部 close/诊断/finally 异常可能替换更早错误，因此旧无限定 first-error 承诺未建立；没有声称该故障实际发生。

V2 仅在同一 Linux subreaper 方案内增加 FirstError。内部先保存 primary 对象与原 traceback；后续关闭、诊断、signal-ignore 或 terminate_all 错误尽力记为 secondary。没有首错时清理错误才成为 primary。父子各自尝试所有已打开描述符的关闭。

子进程 stdio 或 close 出错后不 exec 科学入口，尽力写原首错然后 exit 127。父进程 close 出错后不进入正常 wait 路径，立即走原终止规则；已 fork 子进程是否曾运行按原 leader 和回执报告，不能写成 0。正常规则、PID/PPid 发现、waitpid ECHILD、最大清理时间和 0 retry 不变。

所有 mandatory cleanup 仍尝试。诊断不可写、runner 丢失或介质耗尽不能保证记录持久化；这类缺口必须明示。外层 Failure 保留收到的最初错误，不能用成功的后续收取替换原监督失败。

## 6. 精确科学输出接收

OUTPUT_PATH_CROSSWALK_V2.json 按冻结 CASE_IDS、manual plan 和实际 writer 字面 suffix 枚举，不以扩展名放行。正常科学输出 111 件：28×3 通用案例文件、8×2 正例 core records、P07 一件外部变异记录、10 个顶层文件。

允许失败 union 是 141 个名字，包含每案例 UNEXPECTED.json 及两份顶层失败记录；它不是同时产生 141 件，也不改变实际 128 件帽。失败原件按实际存在收取，不能删除证据以满足容量。

原科学 exit 0 后，必须精确匹配 111 件集合；检查原 QUALIFICATION/result 的 28/8/20、update 28/reference 8 及所有 0 model/native/root 条件。显式检查原 TERMINAL_GATE 的 V2 schema、passed、deadline_expired=false、primary=null，以及其 QUALIFICATION bytes/SHA。原 terminal 中“manifest 尚待完成”的时序字段不重写。

随后逐文件核原 ARTIFACT_MANIFEST 的完整集合、bytes/SHA 和 inclusive 自身大小。只有原 child exit 0、监督 passed、ECHILD、数值/terminal/manifest/source 全过及没有运输首错时，scientific_passed 才能为 true。

## 7. 保留与容量

正常 artifact 目录共 125 件：111 科学原件、8 运输文件（PREFLIGHT、SUPERVISOR_COMMAND、SUPERVISOR_RECEIPT、RUN_RECEIPT、UPLOAD_READY、DELIVERY_MANIFEST、science stdout/stderr）、4 metadata 原件和 metadata stdout/stderr。

每文件 <=2 MiB，全部实际 artifact 文件（含 manifest 自身）<=128 件且 <=32 MiB。失败增加的诊断也计入，实际超限要保留原件并拒绝成功，不扩大帽或裁剪内容。科学自身的 32 MiB 门不能证明加上运输后仍合格；最终 inclusive 目录必须独立量测。

43 个输入原文由 immutable Git objects/commit 保留，PREFLIGHT 和 metadata 给实际 before/after SHA；它们不再复制成 43 个输出文件。worker checkout、输入和 transport 源树与 artifact 输出集合是不同量。GitHub 平台日志/封装 ZIP 另列实测值，不能把本地输出字节当成 provider 全量存储上界。

只在本任务拥有的全部子树达到 ECHILD 后读输出、哈希和建立 UPLOAD_READY；无此证据不触发 artifact upload。上传原目录，平台封装 ZIP；无第二本地 ZIP。provider 丢失或硬超时可能没有 artifact，不能预先保证所有异常都有完整下载。

## 8. 终态与独立验收

RUN_RECEIPT、DELIVERY_MANIFEST 的 passed 均为明确的阶段快照；后续 flush/时钟/上传错误写独立记录并非零退出，不回写旧原件。必须同时核首次 job/step 终态、原 supervisor、数值 gate、完整 artifact 和平台时间，才能报告整体成功。

artifact file_uri 或 provider 声称上传成功，只证明保留/引用状态，不等于 ROOT 离线环境已经逐字读到 ZIP 全成员。后续科学验收分别列出已可读原件、CRC/SHA 核验以及仍不可读的部分，禁止从日志摘要重造 JSON 结果。

当前 active workflow、RUN admission、metadata execution、AST、科学案例和自然 belief 校准均为 0 或未执行。模型、自然条件律、physical cost 与 calibration coverage 继续未知。
