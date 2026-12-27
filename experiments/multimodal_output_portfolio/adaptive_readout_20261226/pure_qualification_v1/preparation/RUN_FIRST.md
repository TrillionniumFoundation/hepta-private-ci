# 唯一首次 pure8

先使用 PREPARE_SOURCE.py 正常 create-only 物化并完成 AST/compile-only，candidate imports=fixture calls=model calls=0。根代理审阅并发布完整 source/executor 后，按 PUBLICATION.template 和 INPUT_BINDING.template 填真实 commit、publication_verified=true、execution_authorized=true。分别 create-only 写 ROOT_ACTUAL_PUBLICATION.json 与 ROOT_INPUT_BINDING.json，并全文读回核真实 SHA。

NORMAL_START_template 只替换 ACTUAL_PUBLISHED_COMMIT、ACTUAL_PUBLICATION_SHA256、ACTUAL_INPUT_SHA256 三个值。将完整实际请求写原目录 NORMAL_REQUEST.json 并读回，然后用原唯一 key 正常执行一次。保持180/240/300秒、normal1CPU/1GiB、child512MiB/60CPU、nice15、四线程1及全部存储界。原科学生成矩阵只有 fixed pure8，没有资格后自动训练或 Dense/Encoder 续跑。

未知启动响应只核原 key；失败保留整个新 producer，不自动重试。保存 START、正常 terminal 与完整两流原件在 owned 根，不能向已归档的 science/outer 添文件。

成功需 child/outer/normal 同时真实 exit0、日志 complete/durable、八例20/16/4、49完整typed读回、1075bit实际整数覆盖、同源前后验和两层归档全部通过。科学 ZIP128MiB、outer ZIP256MiB。最终 49 个 typed 返回位于 science/records/RETURNS.frames；GROUP_CLOSE、原 fingerprint index、typed readback、ACTUAL_COUNTS、RESULT、PROCESS 与两归档分别保留。操作方的 normal 成功原件仍是独立必须项。
