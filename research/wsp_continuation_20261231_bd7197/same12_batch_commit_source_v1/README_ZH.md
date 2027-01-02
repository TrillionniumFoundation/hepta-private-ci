# Schur：确定性批次提交控制（未派发科学）

新执行身份：`wsp-bd719729-same12-matched-execution-v5-batch-commit-r1`。
固定新根：`/home/qian-qi/HeptaRuntimeTasks/wsp-same12-batch-commit-bd719729-r1`。
旧 record-flush R1 保留：DIRECT完成，BP56/128，不可比较。

本包给出可独立审查的完整34个运行Python源、来源绑定、最小差异、崩溃语义证明、
原实际性能公开投影及18项纯I/O测试原件。27个原运行模块逐字不变；
6个修改模块和1个新纯IO helper见 SOURCE_DELTA.json。
全部模板仍为false；新metadata、Root实际输入/解释器/外层绑定、独立源审及科学准入尚未发生。

## 阅读顺序

1. PERFORMANCE_REVIEW_ZH.md：旧实际支持的结论、嵌套时间及CPU/wall限制。
2. BATCH_COMMIT_PROOF_ZH.md：staged / data-fsynced / returned-commit及失败尾部。
3. source/durability_batch.py 与 evidence_codec.py：全部原值、编码和真实读回，依赖先于marker。
4. source/science.py：三处新barrier均在原a.due前；source/run_worker.py仅增加失败前缀保存。
5. PROTOCOL.json、COSTS_AND_BOUNDS.json、SOURCE_DELTA.patch及metadata/STATIC_SOURCE_RESULT.json。

## 执行与恢复边界

原12参数/379行、原目标、128次BP与每次64轮、原F32路径、全部KKT不变；
每臂240秒与总20MiB/480文件不增。新增checkpoint和额外读回也计费，
不保证预算内完成或提速。具名文件仍eager fsync；journal/token按明确批次提交。
失败poison，禁止继续写入或再次commit；全部staged/partial尾部保留。

一个marker文件存在不代表其自己的fsync成功，也不代表科学任务成功。
成功至少要求最后commit返回、complete==committed、原postcheck及真实外部exit0。
旧失败任务不可恢复计算或重用ID。新batch任务是新研究控制协议，不能覆盖旧记录。
全archive与Library最终回执仍必须单独取得，不凭本源码声明完成保管。

ROOT_REQUEST.template.json沿原正常timeout/entry接口，仅提供未准入模板；
实际Python/timeout、source freeze、metadata和private five-input描述符须由Root填入。
SOURCE_PACKAGE.zip仅是新source freeze及所有绑定叶的字节容器，不含原TRAIN数据。
原原始StageA.zip继续绑定748086字节 / SHA
`6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e`。
原32/64 exposed或新金融数据不在本任务输入中。

## 已做的有限验证

两次控制版本各18个合成字节I/O测试，最终版本18/18通过；
第二次补检查final-close失败的只读failure_state。真实优化器、Fraction、模型、
私有科学输入和H调用均0。tests仅加载IO/控制模块。
metadata静态核34运行源、27原字继承、RESOURCE AST一致、science仅三处barrier、
decoder仅文档变化、worker只读失败前缀；未导入科学模块。
原版本测试及结果作为history metadata保留，不将其升级成最终源测试。

测试目录的固定ASCII值只是控制fixture，不是新数学/任务样本；
这些测试不能证明ROG实际fsync速度或128更新完成性。

## 保管

旧7核心原件已入Library v0，完整身份见 PERFORMANCE_REVIEW.public.json。
原manifest报告153项，7件核心不冒充全集。
新源Git对象不更新任何ref；完整发布和实际运行由Root独占。
