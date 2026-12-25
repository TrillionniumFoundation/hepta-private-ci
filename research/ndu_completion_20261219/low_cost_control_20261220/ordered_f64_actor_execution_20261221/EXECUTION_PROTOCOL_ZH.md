# 顺序 F64 actor 资格的实际 owned 外层（仅源码候选）

collect.py 与 owned_stage.py 尚未导入/执行。科学 A–E 源、原 kernel 三源、52 文件 compiler、原 profile/记录不改。本外层只编排预声明的单次 build 与单次 532-call worker，不自动重试，也不启动模型、路径生成或训练。

## 发布与准备门

正式执行以前，root 必须发布全部科学/外层/冻结文件并真实完成 Git content、blob 与 ls-remote 回读。execution SOURCE_FREEZE 将精确绑定 collect.py、owned_stage.py、本协议、科学 SOURCE_FREEZE 的 bytes/SHA，以及原 ownership.py 的 7,343 B / a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372。本候选没有修改或复制扩充 Owner。

明确传入 plan、science freeze SHA、execution freeze SHA、publication、publication receipt 路径/SHA及全新 output。publication receipt 的 schema 为 hepta.ordered-f64-actor.publication.v1，包含 publication、science_freeze、execution_freeze（各为实际 bytes/sha256）、remote_content_and_git_blobs_verified=true、actual_git_ls_remote_exit=0。它记录父代理的真实发布证据；本执行不另启 Git 子进程，也不能自行制造该证据。

在导入任何本候选模块之前，先验证外层目录完整闭包、科学目录完整闭包、两 freeze 与 Owner 字节。进一步验证实际 host/Python/C 工具、52 compiler、kernel 和全部旧资料身份。新 output 与这些源、旧资料、plan、receipt/Owner 路径均不得互相包含，且有实际 128 MiB 证据空间。目标主机的实际工具准备仍需完成；没有有效 host freeze 就不能开始。

## 真实顺序与退出证据

同一新的 collector 先建立一个 Owner，启动固定 build_actor.py（-I -B），等待其原 leader。只有 build 的真实 Popen.wait=0、相符 kernel terminal、完整 journal、原输入前后不变和全部后代 ECHILD/observed=[] 都确认，且内部完整清单通过后，才启动第二个全新 Owner 的固定 worker.py。worker 还会自行重新核验这个 build closure，不能靠传入任意 ELF 路径绕过。

每阶段记录 START、实际 stdout/stderr、所有 ownership 事件、RESULT、完整 MANIFEST。使用原 Owner 的同 PID namespace 自有 leader/group 规则：WNOWAIT 保留本 leader，按原 group 操作一次，真实 Popen.wait，然后只对已成为自身子进程的 waitid 返回值收尾；不读取 /proc 数字 PID children、不扫描或 signal 其他任务。journal I/O 异常只锁存，不向 Owner 回调抛出，因此不会阻断实际 cleanup；最终事件和 close 的错误同样禁止 passed。

成功 build 不等于 worker 成功；worker 内部532通过也不等于 collector/外部工具已退出。最终接受必须另有父代理取得的真实外部 exit0、完整 stdout/stderr、durable/terminal-confirmed 元数据。collector 自己无法观察自己的未来退出，因此结果明确保留 external_actual_exit_and_durable_terminal_required=true。

## 有界性与失败边界

两 leader wait 各 180 秒，合计最大 360 秒；每次终端观察/真实 wait/adopted drain 采用原 Owner 的独立 5 秒界。外部正式 job 计划 600 秒，失败/超时保留原件并停止，不以新 key 自动补跑。身份读取、日志、文件系统/动态加载 I/O 不被称为360秒的绝对总上限。

原 HIA linker 可能自行建立不同 session；本外层只在真实 ECHILD/空 observed 后确认正常闭合，不宣称能在任意 timeout 中杀死所有逃组后代。若仍有 live child 或无法确认，cleanup_incomplete/失败必须保留，不猜 PID、不弱化为通过。后一个阶段绝不能在前一阶段未闭合时开始。

最后一个 worker 的 ECHILD 后，只做保存原件读取、字节哈希与写收据，不再启动子进程。保存 worker 的全部 group/status/comparison_counts：新顺序 RNE 正确性与旧 BLAS/softmax 差异分开，合法旧语义差异不删除、不触发择优重跑。setup/ENOSPC 可使 RESULT/MANIFEST 尚未形成，原始工具退出和已存在 streams 是事实边界，不能补造成功。

