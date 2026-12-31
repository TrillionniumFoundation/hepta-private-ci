# root_local_process：有限 G+ 控制器的独立执行来源合同

状态 SOURCE_ONLY；producer、fresh saved reader、根准入均为 null，作者批准为 false。只改变运行来源和保全合同，不改变 NDU 目标、八图输入或数值判定。

## 1. 唯一父源与最小改动

父 manifest SHA256=c441e97763319a5f62a80599ae31aefdbd5f7e961c33b0f2498ec8a250accb7e，Git=c7c950b5d78e30f105298905f418642f23f9d12d。父完整 ZIP=194409 bytes/SHA256 611d0bc3a1cce2e95c37539198b352c93b4684ff8f0d4b37e3fa3ed8a16a9b92。PARENT_C441_SOURCE.zip.base64.json 与父 Git 11485f707461fcccbb62b150f837180e856ac726 逐字相同，包含全部21原件。

新 namespace=ndu-finite-gplus-control-local-29c21622-v1。producer/reader key 各追加 -producer/-reader。manifest、REQUEST、PROCESS、OUTPUT_MANIFEST、RECEIPT、ROOT_REVIEW 都使用独立 local schema。数学 RESULT/CASE/负例 schema 原字保持。

RUN_FINITE.py、四父算术核、G+ kernel/独立 verifier、case_input/finite_control/verify_control、INPUT/MUTATIONS、两份证明全部同字。仅 bounded_runtime.py 和 READ_SAVED.py 增加来源接线，新增 local_origin.py。LOCAL_PROFILE_DELTA.json 保存精确替换原文。原 SOURCE_READSET/SOURCE_DELTAS 只是父代历史，不冒认本后继已通过旧审计。

## 2. 两个独立进程和外部原件

Linux /proc、Python>=3.11、标准库。参数 -E -s -S -B -u，从 / 启动，入口/输出/review 绝对路径。source 是独占平面目录，严格等于全部 manifest 成员及 manifest 本身，不得放 review、日志、临时文件或 __pycache__。

producer=RUN_FINITE.py，reader=READ_SAVED.py。reader 末尾多 --producer <完整原目录>。16负例由 producer 完整生成并由 reader 独立重建/拒绝；没有额外未提供的 negative 入口。输出目录由 Runtime mkdir，文件 O_EXCL，已有输出目录必须拒绝。

固定 owner shell 为两行：
第一行 set -o pipefail
第二行 timeout --signal=TERM --kill-after=5s 210s python3 -E -s -S -B -u <entry_abs> --out <out_abs> --source-sha <mf> --review <review_abs> --review-sha <review_sha> 2> <stderr_abs> | tee <stdout_abs>

reader 在 --review-sha 后追加 --producer <producer_abs>。路径使用 shlex.quote；shell 串无额外尾换行。工具参数 shell=/bin/bash、login=false、workdir=/、tty=false。exec_command 及随后每次空 write_stdin 的结构化 request/response 全部按原字保存，不用聊天渲染文本重建。所有 stdout chunks 拼接须等于完整 tee stdout，独立 stderr 成功时为空。仅最后一个返回可有严格整数 exit_code=0；中间 session_id 是同一严格正整数。每进程最多24返回，超出不能删中间记录。

真实返回 wall_time_seconds 可为有限浮点元数据，数学 JSON 仍拒绝 float。reader 保留 EXECnn_REQUEST/RESPONSE 原件，完整校验每个字节 pin。未知 effect 不重复启动。

## 3. 自观测与外部绑定的界限

LOCAL_BEFORE/AFTER.original.json 保留完整 /proc/self/stat 和 boot_id 原字，以及 hostname、PID、pid namespace、start ticks、sys.argv、cwd、解释器、Python版本、flags、资源限额。stat 按最后一个右括号之后分列，tail[19] 对应字段22；pid/start 拒绝 bool。

它们是受审源的自观测，不是独立调度器认证。REQUEST/PROCESS pin 将两份观察绑定，再由原 stdout receipt 与根实际 exec/poll 返回建立来源。不得单以自填 PID 证明执行，也不把本机过程称作 GitHub Actions、H 或 Colab。

reader 核身份前后相同，raw字段对应，argv/cwd/解释器/版本/flags/资源观察稳定；完整 source/INPUT/root review/REQUEST 接回精确实际 shell。所有真实 PID/路径/pin 在实际后填入 review，冻结模板保持 null。根仍须独立核 reader 自己的外部退出/日志/receipt；reader passed 不能自证其外部生命周期。

## 4. 资源和关闭

每进程 work120s、close<=60s、绝对180s，CPU soft/hard90/120s，Python AS256MiB，一CPU，nice>=15，FSIZE4MiB，NOFILE64。单完整 artifact<=3MiB，总写<=80MiB，最多128文件，原算术 bit/call 帽未变。

实际 timeout shell 是210s且kill-after5s；不是声称工具恰在210s返回。没有工具级512MiB参数，本版不宣称已实施该限制。256MiB是 Python 自设且前后保存的 RLIMIT_AS，不是整个 shell/tee 的内存上限。

Clock 在工作异常之前发布完整 close tuple，安装 hard-close，再抛异常；普通失败也先进入 close 再写错误，绝对期限不延长。硬关闭可能没有最终 RESULT/PROCESS/manifest/receipt；仅已 fsync 前缀及外部日志可保留，缺完整关闭一律拒绝，不补写 PASS。新增 source 原件及最多48份 exec/poll JSON 全计入原帽。几个MiB的大小估计是静态量级，不是时间、内存或完成保证。

## 5. 原数学与实际范围

目标仍为 true G+ 的有限 h/fuel 控制，八图/41 states/60 action slots/81完整策略/89表原字保留。OPTIMAL.chosen_action 仅为 first-max-lower 展示标签，可行 lower 来自实际枚举的完整 selected_own 表。每个 own 表所有动作都用自己的 children，不能借 optimal children。

Stop/Flow pre/post/Reset不折扣/外部 setup/固定 request μ 的位置不变。非零 Stop/setup 输入、16完整非 no-op负例、zero nominal mapping、重复 child 不同post fee、tie-prefix/Q96平方证据全部保留。无质量改善的等待也可能因 γ<1 与负效用提高目标，保留原 no-op 诊断。

新实际仅可闭合本八图和本地来源。旧20例、c441 source peer、未来564-node计划不产生继承PASS。本版无训练、真实encoder/codec、shared actor或JVP/VJP资格。

## 6. 根准备顺序

先 stage 精确新source和manifest，root review与日志在source外。根可作AST验证；作者未执行AST/import/math。完整审阅和本地delta peer后，根填实际producer review，再启动一次。先完整保全 producer 的退出、原工具封套、stdout/stderr和全部artifact，才构造独立reader review。reader用新输出和独立同形shell；全读回后根签最终准入。冻结模板始终false/null。
