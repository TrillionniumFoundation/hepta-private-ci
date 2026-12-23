# 单进程执行与真实发布收据合同

本文件仍是 SOURCE ONLY；没有调用新资格、区间图或旧求解器。
沿用已核实的 Python 3.14.4 解释器及标准库元数据，实际执行首末重新核692个stdlib py/so、解释器/libpython/venv配置。
继承的 RUNTIME_EXTRA 有703项；其11个NumPy RNG项仅留原元数据，不消费、不导入、不声称全703运行时独审。

## 普通字节准备

candidate_v1 的 source/references/inputs/runtime/docs 只含闭合集合；不使用会生成锁文件的binary_write进入这些目录。
四依赖、三保存输入、两运行时文档按 SOURCE_BINDINGS 原SHA逐字复制；原目录和输出不变。
prepare_freeze.py 只读这些普通文件并输出新SOURCE_FREEZE；不import任何候选模块或遍历新科学数据。
先写 review/SOURCE_FREEZE_DRAFT.json 可供源审；正式freeze在根确认字节后只写一次到source/SOURCE_FREEZE.json。
Git源和freeze实际发布、逐文件内容/blob回读及真实ref退出后，根生成外部真实publication receipt。
receipt schema 为 hepta.uniform-input.publication.v1，必需：
source_freeze_sha256、commit、all_source_readbacks_equal=true、git_ref_exit_code=0、git_ref_matches_commit=true。
receipt本体SHA作为独立argv参数；绝不预填预计commit或把内部状态当Git回执。

## 唯一正式运行

REQUEST.template.json保留未填freeze/receipt字段。填入已实际产物并保存精确请求后，由root唯一调度。
原解释器 -I -S -B -X pycache_prefix=<freshcache> source/run_once.py；禁止-O。
正式目录 source/references/inputs/runtime/docs 不再写入；空cache在source之外；output必须不存在。
入口最先锚定monotonic180秒；170秒工作截止含完整前置、资格、各矩形序列化；末10秒供完整身份与封存。
外部H固定240秒、512MiB、CPU100、nice10，不创建子进程或新资源。SIGALRM/单元检查互补，最终以真实H终态为准。
保留start/status/read完整原件、stdout/stderr双EOF、timed_out/cancelled及partial目录；UNKNOWN仅观察原身份。
不得自动重跑、缩小域、少跑矩形、改精度、改已保存步长或挑有利输入。

## 结果口径

RESULT.protocol_complete只说明固定流程/身份/日志完成，不等于连续下界为正。
DIRECTION_RESULT单列all_cells_resolved、continuous_uniform_improvement以及每段负/零界。
无论数值是否有利都保留96逐步输入界、32累计界及384矩形全菜单。
局部数学域/区间拒绝标unresolved继续固定剩余工作；全域结论为null。超时、输入/来源、资格或I/O失败停止并保留。
早期bootstrap或最后fsync/manifest/print失败可能只有partial和真实H非0；不由已有RESULT布尔冒称成功。
总wall/CPU从入口计；main窗口含矩形写出；serialization窗口与main重叠，不相加。
没有Popen/ECHILD需求或声明，外部真实OS退出记录与单进程内部result独立。
