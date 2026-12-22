# Native226：待主审的实际执行冻结

原源码已独立编译成功，模型尚未运行。首先阅读 COMPILATION_AND_RUNTIME_QUALIFICATION_20261221_ZH.md，然后阅读 run_once_v1.py、check_outputs_v1.py、runtime/RUNTIME_PINNED_V1.json 和 EXECUTION_FREEZE.json。

source/ 保留此前已经全文审阅的29个原字文件。其源码阶段“尚未编译”状态是历史记录，本包新增实际编译资格。build/ 包含唯一 compile-only job 的全部日志与二进制检查；bin/native226 是原字 ELF。

root 审阅并明确授权后，仅在已核定 ROG 独立本包目录执行：
/usr/bin/python3.14 -I -S -B -X pycache_prefix=/dev/null run_once_v1.py --execute-frozen-forward-once --expected-freeze-sha256 <root核定的完整SHA256>

外层 H：1 CPU、512 MiB、115 秒。执行前重新核资源、runtime 和所有文件。execution-v1 当前必须不存在，任何启动或准入失败后不自动重试。

这是新的226参数研究profile的固定前向比较，不是生产安装、SSE重解或CE后选参。总预算96前向，其中32原基线+32零扩展严格资格先完成，再32固定编辑；负结果照常保留。
