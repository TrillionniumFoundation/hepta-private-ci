# 唯一首次 bounded training 调用（发布、正常资源准入后）

源准备根：/home/qian-qi/work/ndu-natural400-joint-one-update-29c21622-20261226-v1
完整源码：该根/frozen_source；执行器：该根/frozen_source/execution。
本文件不授权自己开始训练。实际 Git commit 与 publication 回执必须由 root 在全部源发布后提供。

正常 h 任务固定 key 为 ndu-natural400-joint-one-update-first-29c21622-20261226-v1。
executable=/usr/bin/python3.14
args=["-I","-S","-B",
 "/home/qian-qi/work/ndu-natural400-joint-one-update-29c21622-20261226-v1/frozen_source/execution/supervise.py",
 "--commit", "<实际发布完整commit>",
 "--executor-manifest", "<本包EXECUTOR_MANIFEST实际SHA256>",
 "--publication", "<实际完整Git发表回执绝对路径>",
 "--output", "/home/qian-qi/work/ndu-natural400-joint-one-update-29c21622-20261226-v1/first_training_v1",
 "--bank-root", "<原47实际Bank目录，内容manifest固定>"]
cwd=/home/qian-qi/work/ndu-natural400-joint-one-update-29c21622-20261226-v1
timeout_seconds=1920，cpu_quota_percent=100，memory_max_bytes=4294967296，nice=15。
只启动一个显式 Python 进程，不使用 shell；不存在的 source/output 或任何拒绝原样保留。Unknown 只观察同 job/key，不换名重投。

outer 使用已审 checked_io/outer_support 与原 natural400_identity，核完整 science/executor/publication，拷贝原字独立快照，然后以 -I -B（不带 -S）启动实际 NumPy child。四线程环境变量=1、PYTHONDONTWRITEBYTECODE=1。既有 Python/NumPy 与原环境锁逐字核对，不安装/更改环境。

子进程：
run_first_training.py --source-manifest <实际MF> --published-commit <实际commit>
 --output <outer-root>/science --bank-root <原Bank目录>。
1200s cooperative work，CPU1470/1500，AS3GiB、FSIZE4GiB；child_wait1560s、outer1800s。
Store raw3GiB/单帧64MiB/最多65536 captures；science ZIP4GiB，outer ZIP8GiB；空闲磁盘至少20GiB。
所有预算先冻结；失败不提高预算、不自动重试。outer 的同步保全和操作系统调度并非实时性证明。

顺序：固定实际 fullchain只读审计/独立finalizer4小原件 → frozen runtime/source → 新6纯组 → 原47 C恢复/Bank train → 新初值N8/N2兼容 → 1提案+3完整试步 → train选择完整落盘 → 开发eval → counts/完整typed读回 → 独立finish/close → source/environment_after → science及outer完整原ZIP逐成员SHA/CRC。

B从原返回恢复，不由命令行输入数值。source内 FROZEN_C_BINDING.json 原字SHA5516586b…。
最初仅加载train五capture；完整原文件hash和公开RESULT摘要可能包含eval字节，不能称从未读eval字节。新eval typed展开/目标读取严格在choice之后，0重选。

六个NPZ是 initial_checkpoint、trial_checkpoint0/1/2、accepted_training_checkpoint、deployment_checkpoint。每个完整17块+kernel32；已保存bytes/sha及逐数组读回，无optimizer state。所有私有bank/目标/媒体和完整返回仅进原始受控存档。公共发布只由root审阅匿名结果/locator，不能把私有训练ZIP直接当公开payload。

发布前需另验共享capture-name六组纯资格；旧pilot首败原件保持FAILED。此joint不重跑该独立资格，也不复用pilot可能产生的新owner。
