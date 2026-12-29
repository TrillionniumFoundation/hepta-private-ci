# 唯一首次资格的实际执行

源物化根固定为 /home/qian-qi/work/ndu-direct-head-edit-29c21622-20261225-v1/source。execution 是该根的子目录。静态AST不会导入任何候选模块、NumPy或head/codec，不得当成数值资格。

根审阅全部source、实际执行器与静态原件并发布真实commit后，以正常ROG /usr/bin/python3.14 -I -S -B 启动 source/execution/execute_once.py。参数是 --role qualify、--commit 实际40位发布commit、--executor-manifest 实际EXECUTOR_MANIFEST的SHA256、--output PLAN_FIXED.json内唯一固定first_qualification_v1。禁止把占位commit用于实际请求。

正常h请求固定120秒、100% CPU、2GiB、nice15，四个线程环境变量 OMP_NUM_THREADS / OPENBLAS_NUM_THREADS / MKL_NUM_THREADS / NUMEXPR_NUM_THREADS 均为1，PYTHONDONTWRITEBYTECODE=1。保留正常注入的HEPTA_RUNTIME_JOB_ID；其它HEPTA覆盖均拒绝，不改owner/profile。正常稳定idempotency key: natural400-direct-head-edit-29c21622-qualification-v1。

监督器先逐字验证source/executor、建新目录、保存全源码快照和请求，再启动唯一新进程组child（-I -B）。Popen紧前重算入场/等待剩余时间。固定60秒child与90秒外层记账；父I/O没有硬实时承诺，正常h另有120秒外层资源门。任何失败原样保存，没有换output重试。

内层必须有同source/commit/env的ADMISSION、RESULT、PROCESS、JOURNAL_CLOSE、完整FILE_MANIFEST和437-event实际ledger。预期144正常返回+20拒绝，37组；37组中的原heads forward只有2次，其余不是full400计算。完整close/manifest/actual native limits及返回原字的SHA均核，不能只看passed RESULT。

外层独立保全stdout/stderr、EXECUTION、完整FILE_MANIFEST、全部原件ZIP与旁置RECEIPT。任一finalization错误使实际进程exit1。成功前根必须直接核正常h原job exit0/durable complete，以及receipt无错、全ZIP SHA/CRC/成员；verify_outer提供只读原件核验但不代替h终态。失败不能删除或重新贴成功标签。

此入口只有qualify，没有数据参数/训练/自然部署命令。后续真实fixed-feature输入和完整C0/CE接受须另行发布。
