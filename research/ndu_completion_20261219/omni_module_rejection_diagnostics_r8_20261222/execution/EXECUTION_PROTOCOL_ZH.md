# R8 独立诊断回归执行合同 / SOURCE ONLY

本组只定义后继身份准备与一次有限回归，不分配Colab、不导入模型、不重跑R7，也不把新诊断假设追认为旧失败原因。
固定四个消费文件为loaded_closure.py、worker.py、official_wheels.py、torch_overlay.py；checker执行候选LoadedClosure/helper，对worker只做AST顺序检查。
固定12顶层case、14 observe、2接受/10顶层拒绝或故障，沿已审Stage B V2，不增加科学case。

## 源和发布
后继stage恰runtime_gate.NAMES所列13普通文件，准备后增加SOURCE_FREEZE.json；source子目录恰四文件。目录/文件不得链接，文件nlink=1，没有工具控制旁文件。
13件为根协议、四source、checker及回归协议、四execution Python及本协议、原Owner；Owner固定7343B/a242cbb4。执行入口自身也在冻结中。
metadata准备仅在根预发布并核对后调用prepare_identity；输入固定13源SOURCE_PLAN及SHA，新owned output/cache，-I -S -B -X新空cache。只读身份首末相同，唯一创建freeze，不导入checker/四candidate/Owner。
freeze绑定13源、R7父发布44204128、12/14计数、60/5/5/120限制及实际runtime。失败保留，不生成替代任务冒充通过。
正式receipt schema为hepta.omni.r8.diagnostics.publication.v1，repository固定TrillionniumFoundation/hepta-private-ci，publication为根真实发布SHA，actual_ls_remote必须exit0且同SHA。
receipt files恰13源+freeze，核bytes/SHA256/Git blob以及content_equal/git_blob_equal；不能用40字字符串代替实际发布回读。

## Runtime
固定ROG解释器/home/qian-qi/.cache/hepta-ndu-joint-282018167c22/venv/bin/python，7477160B/52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41，实际CPython3.14.4；旧Torch metadata不证明当前科学库完整。
runtime_gate仅预载明确stdlib依赖；扫描/usr/lib/python3.14普通文件，排除site-packages与__pycache__，原4096文件/256MiB上限；绑定pyvenv.cfg、可选stdlib zip、当前mapped系统库的实际字节。
复用已读critic V2三链接合同：_sysconfigdata别名、sitecustomize、config目录libpython入口，固定readlink链/最终目标，唯一libpython.so.1中间节点；其他链接、目录链接、未知目标、非普通文件拒绝。
该例外不扩展到stage/Owner。sitecustomize身份读取不等于执行；-S始终开启，site/sitecustomize/usercustomize不得导入。
实际sys.path与freeze相同，原不存在路径仍不存在，LD_PRELOAD/LD_LIBRARY_PATH/LD_AUDIT不得设置。实际模块与mapped文件必须属于冻结runtime或源码；未知映射拒绝。
metadata、parent、child各用新空pycache，初末为空，禁止-O。metadata首末、正式parent首末和child首末都核runtime字节，开销计入真实进程区间。
Python/stdlib先启动才能自检；这是固定入口下的字节/加载闭包核对，不宣称抵御恶意解释器自证，也不证明OS服务、内核、未加载库或Torch/CUDA ABI。

## 所有权和期限
H创建fresh collector，supervisor120s；仅一个Owner child，wait60s、leader reap5s、adopted ECHILD drain5s。文件I/O并非可抢占系统调用，绝对停止由外120s监督器承担。
run_child在首次candidate import前再次核13源/freeze/runtime，按固定argv执行checker，返回后再核闭包并保存CHILD_RUNTIME.json；异常/非整数exit失败。
collector先核freeze、13源、真实receipt，之后才载入runtime_gate与固定Owner。准备/日志失败也进入同一Owner finally收尾，不建替代child。
emit先存内存；write/flush/fsync错误永久锁存且不向Owner传播。实际WNOWAIT、Popen.wait核码、ECHILD、observed=[]为通过必要条件。
launch前核剩余时钟并预留cleanup；首失败停止，不重试。保留error、timeout、partial、实际H status/read及双EOF，计划exit不替代OS退出。
输出保留checker全部/部分文件、child runtime、Owner事件、actual wait、首末身份及不自包含manifest。stdout/stderr 1MiB是wait后检查，不称实时硬流限制。
通过须child/collector实际0、完整12/14与2/10、首末身份相同、日志无错且所有权闭合；H控制命令0与candidate通过分列。
本阶段只有源码/AST，metadata与资格各待根核具体发布及固定请求后唯一执行；无新Colab。
