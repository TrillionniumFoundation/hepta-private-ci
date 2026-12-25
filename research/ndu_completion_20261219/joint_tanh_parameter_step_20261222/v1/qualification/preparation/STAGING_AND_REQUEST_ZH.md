# 固定字节准备与唯一请求

本阶段仅普通文件复制、身份核验和JSON冻结，0科学import。公开规范前缀为 research/ndu_completion_20261219/joint_tanh_parameter_step_20261222/v1/qualification/。
代码源实际本地根为 /tmp/hepta-ndu-joint-step-qualification-282018167c22-v1；唯一远端根为 /home/qian-qi/.cache/ndu-joint-step-qualification-282018167c22-v1。
原runtime_metadata_v1已存在且含H146c2真实903成员元数据；不能覆盖该原件。后继仅新source_v1、execution_v1、runtime_v1、receipts_v1、outer_cache_v1，run_v1和child_cache_v1在科学之前必须absent。

1. 完整停写/审阅后执行 preparation/prepare_freezes.py source --root 本地根。该脚本仅JSON/字节，不导入资格；写source/SOURCE_FREEZE.json。
2. root发布9科学源、5原代码机械副本与source freeze；实际全文/blob/readback和git ref0后写SCIENCE_PUBLICATION.json。
3. 以该真实回执运行 prepare_freezes.py execution --root 本地根 --science-publication 实际路径。只生成execution/EXECUTION_FREEZE及REQUEST.template.json。
4. root发布3执行源及execution freeze，完整实际回读后写EXECUTION_PUBLICATION.json；未取得这项前不得运行资格。
5. create-only普通文件字节stage：source/九源+freeze及references五件映射source_v1；execution四件映射execution_v1；runtime四件映射runtime_v1；两原publication回执映射receipts_v1。
6. 所有stage文件逐SHA/长度回读；source/refs/execution目录按frozen集合精确封闭。禁止在这些目录用会创建.hepta-lock文件的binary_write。metadata/源码复制不调用科学函数。
7. 新建空outer_cache_v1；核run_v1、child_cache_v1不在，运行时实际目标/文件仍匹配。只填REQUEST.template的两个ACTUAL_EXECUTION_PUBLICATION字段为真实路径/SHA。
8. root记录完整请求、H start、原identity status/read终态与完整双EOF。唯一key保持；unknown只观察原job，失败保留，不自动重提。

science publication消费schema为hepta.joint-step.science-publication.v1，含source_freeze_sha256、all_source_readbacks_equal=true、git_ref_exit_code=0、git_ref_matches_commit=true。
execution publication消费schema为hepta.joint-step.execution-publication.v1，含execution_freeze_sha256及相同三实际事实字段。
回执字段由真实工具结果派生时必须注明派生，原私有回执保留。不得用预声明文字代替actual ref/readback。
NumPy消费回执是已真实root H146c2回执的明确派生；完整原件preparation/METADATA_ACTUAL.private.json保留。runtime RUNTIME_BASE只机械取原interpreter/libpython/venv/NumPy字段，未把Torch作为依赖。
请求为原venv Python、-I -S -B -X freshcache，180秒/CPU100/512MiB/nice10。collector科学120秒/剩余wait及5+5真实收尾按执行协议。

