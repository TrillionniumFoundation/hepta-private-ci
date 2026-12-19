# Prefix verifier flat-source 窄增量复核

状态：PASS_STATIC_DELTA；不重复原31对象/306extent/10prefix的科学或大文件读取。
基准完整独审：0ef5f25cefd72973dd31cc6ee2cfabd63b94d90c，原source00c38d913aff9cf39e6936eda758a31853380fae。
最终source fab5d10da45bc458e50031f3ff1cdae2b91c3bee：269行/14150B，
SHA256 07ccb597c01a489e4e72a5563d0d46d37e6b302e620231c326bdcf3ce11031df。
最终PROCESS5c2fb31f2c7e03d454075aefbed40bae26780705；两替换原件e32399fbbd325b68deeafdfee688b62e0009392b。

独立从Git取三件，按两替换在已审完整267行逐项唯一重放，结果逐字等于269行，SHA/字节同。
源码只将自身路径改为既有HeptaRuntimeTasks父目录中的固定flat文件；
source SHA、stdin plan SHA及check_plan成功后，当前同一受控进程才mkdir TASK(exist_ok=True)。
建后再次核canonical真实目录，随后原resource_state和fresh verify_01.mkdir；已有verify_01仍拒绝，
CREATED只在本次OUT创建成功后置真，失败不写入已有OUT。旧payload/receipt仍只读。

PROCESS差异仅args中的文件位置/source SHA、cwd和新idempotency_key；
stdin210097B仍逐字为8e79b282d38ca272c06632b23b1fc5e020213cd4，plan SHA未改。
desktop/原Python3.12.3、-I -S -B -u、900秒/1GiB/100%CPU/nice5及env完全保留；
内部840秒、FSIZE/cgroup/free-space/旧文件hash/stat和metadata上限逐字未变。

本审查未核远端创建/旧mkdir job终态，保留其unknown，不把它当已取消/成功或本次验证执行。
旧mkdir仅目录操作的上游事实由ROOT保留；新source不复用旧科学输出、不自动发网络或后续stage。
未见此两处增量的新静态阻断。0 AST/import/候选执行/H/ref；原完整peer的限制继续适用。
