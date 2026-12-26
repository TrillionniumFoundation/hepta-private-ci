# all-nine 独立纯资格执行合同

原包 ac41adb67359ad7953a2bb9f98f547cc211cd8a1 的八个文件逐字保留于 source/，包括原 SOURCE_MANIFEST.json。此 execution/ 闭包只提供固定八例的运行、完整返回保全与实际成功门。原文中的 source-only 状态是保留的源元数据，不表示此次执行结果。

## 实际入口

根完成发布后，在正常 durable h_process_start 上启动 /usr/bin/python3.14，参数为：

```text
-I -S -B <root>/execution/supervise.py
--commit <actual-published-40-hex-commit>
--executor-manifest <exact-EXECUTOR_MANIFEST-SHA256>
--publication <root-supplied-actual-publication-receipt.json>
--output <root>/first_qualification_q1
```

cwd 是 <root>/execution。host=rog，timeout_seconds=60，cpu_quota_percent=100，memory_max_bytes=536870912，nice=15。OMP_NUM_THREADS、OPENBLAS_NUM_THREADS、MKL_NUM_THREADS、NUMEXPR_NUM_THREADS 与 PYTHONDONTWRITEBYTECODE 均为字符串 1。固定 key 为 ndu-natural400-all-nine-first-qualification-29c21622-20261226-v1。未知只追回相同原作业，不另开 key。此交接尚未执行该入口。

## 固定矩阵与计费

八次选择器请求、五次正常返回、三次预期拒绝。原 qualifier 产生 25 条完整记录，外层调用另有请求与返回两条，共 27 条。每条先完成写入、fsync、全部字节读回才确认完成。原始 Fraction、tuple、F64 words 用明确类型保存并读回；零模型、零银行、零 joint RESULT/eval 读取，零新指标求值。不会导入仅作来源依据的 reference_ntrain_menu.py。

12 秒为 child 内从进入脚本起的合作计算/记录门；CPU 15/18 秒、地址空间 256 MiB 与 8 MiB 单文件上限由实际 child 施加并读回。外层 Popen 后等待至多 25 秒，同时受其进入脚本后 40 秒启动/等待余额限制；正常 h 超时为 60 秒。子档 8 MiB、外档 16 MiB 是归档后 transport 门，不宣称预先保证一定可保存所有失败。PLAN_FIXED.json 给出完整固定值。

## 成功与失败

实际 child exit 0、八例完整返回、27 条记录无缺失、环境/源码/限制一致、PROCESS 无错误、完整清单 SHA 与 ZIP CRC/SHA、子档与外档保全都必须通过。元数据写失败不跳过随后独立归档。失败、超时、短写尾与已付请求前缀均保留；晚于 RESULT 的失败仍返回非零。最后还须根独立读取正常 h 终态、durable stdout/stderr，不能只信 RESULT 或内层 PROCESS。

没有真实九报告/owner/payload 准入器，也不接 eval。此资格只验证冻结有限选择规则的合成输入行为，不宣称任何已训练菜单收益或部署完成。
