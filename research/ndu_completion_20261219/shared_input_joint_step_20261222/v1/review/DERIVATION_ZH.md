# 既有受管封套的共享批次接线

原 envelope 绑定 joint qualification science 66f6d3b1f8a3b35c37bd25a89ba196a27d255790 / execution c34d2b247666432c844cb37c47e9e1bf181d83da，真实 H1a2a4017f5e-d253-14ac2 退出 0。此处不重新执行原 17/193。

本候选只替换来源集合、目标入口和保存结果合同。gate.py 保留原 stdlib/NumPy、来源加载、cache、publication 检查；增加 shared SOURCE_NAMES、6 refs、两文稿、唯一旧 fixture 及按实际 n/t 的计数核。execute_batch.py 继承 bootstrap / SIGALRM / 首末来源 / I/O 收口，调用 run_batch.run 一次；不调用旧 primitive_checks/envelope_checks/step_case。

Owner 原 a242… 完整字节不变。collect_once.py 保留 30/120/175/180 秒窗口及真正 wait / ECHILD，仅改 schema/execute_batch 目标，并核完整 child manifest、45 上界 artifact ledger、同一保存 BATCH_RESULT 的结构/计数。完整数学通过与 0 次接受是两个独立字段。

确定 stage 根：
/home/qian-qi/.cache/ndu-shared-input-joint-step-282018167c22-v1/frozen_v1
其 source_v1/ 对 Git source/，fixtures_v1/ 对 Git fixtures/，docs_v1/ 对 Git docs/；同级 references_v1/ 的六源从 66f6d3b1 固定原路径逐字复制；runtime_v1/ 复用同一原 4 文档。禁止工具锁进入封闭树。

preparation_v1/prepare_freezes.py 的 source 阶段仅读当前固定文件，生成指向上述 stage 的 SOURCE_FREEZE。execution 阶段必须消费真实 science publication，再生成 EXECUTION_FREEZE 和仅两项待实际填写的 REQUEST.template。执行发布回执完成前不可运行科学。

本目录是独立 envelope_candidate_v1；revision_v2 与最初 V1 字节均不变。AST 是语法检查，不是 shared batch / 默认回归实际通过。无需重复数值资格；正式三输入三步在冻结发布后单次执行。
