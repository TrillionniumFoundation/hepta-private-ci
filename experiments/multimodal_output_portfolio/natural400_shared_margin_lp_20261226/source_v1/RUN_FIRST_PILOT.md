# 唯一次序：source-only 待实际发布

Owned root:
/home/qian-qi/work/ndu-natural400-shared-margin-lp-29c21622-20261226-v1

完整源在 frozen_source/，executor 在 frozen_source/execution/。
输出只能 first_margin_v1；存在即停止，不换名重试。
ROOT_ACTUAL_PUBLICATION.json 必须为 root 完整实际 Git 发布及逐字回读收据。

正常外层（仅填真实发布 COMMIT 与既有 EXECUTOR_SHA）：

/usr/bin/python3.14 -I -S -B ROOT/frozen_source/execution/supervise.py
  --commit COMMIT
  --executor-manifest EXECUTOR_SHA
  --publication ROOT/ROOT_ACTUAL_PUBLICATION.json
  --output ROOT/first_margin_v1
  --bank-root /home/qian-qi/work/ndu-risk-418b8fb2-20261225/natural_local_cpu600_v1/inputs/bank_v1

normal h稳定key ndu-natural400-shared-margin-lp-first-29c21622-20261226-v1；
timeout510、一核100%、MemoryMax4294967296、nice15。四线程变量和PYTHONDONTWRITEBYTECODE均1。
child使用-I -B及正常site；outer使用-I -S -B。
源物化/AST/compile-only不导入数值模块，不执行上述科学命令。

实际一次LP，至多两批static8；无旧资格重放，无eval/备用solver/clip/调参。
完整返回保存后再判断。child0、完整内外归档与normal完整日志是采用的必要门。
普通不改善可成功完成并保留原8b9c；执行失败不产生任何新owner采用授权。
旧shared质量成功不被新不采用/失败改写。
