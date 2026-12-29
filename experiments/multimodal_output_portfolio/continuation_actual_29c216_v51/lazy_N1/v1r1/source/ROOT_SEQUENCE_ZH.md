# Root 的最短实际顺序

1. 审阅 source manifest、N1→R1差分、ld_identity和本包真实失败来源。使用 delivery 的 `NORMAL_INSTALL_REQUEST.json` 一次安装到新 `.../ndu-lazy-selected-branch-29c21622-v1r1/source_package`。此请求只源码/AST，不调用模型。
2. root 选择一个真实完成的F。08d来源可使用既有F02实际原件；544来源须等待该新F实际成功并保存完整normal/ticket/原档。模板不能自动制造这些槽。原oldF admission与futurefreshF各用自己的原source root。
3. root 完整填写 `BINDING.ORIGINAL_V5.template.json` 或 `BINDING.FRESH_FORWARD.template.json`，授权新R1 key/output。环境/checkpoint/forward完整原件仍由runtime重读；不把旧N1失败输出当新值。metadata `BUILD_BINDING.py` 用原实际venv Python或已审stdllib Python运行均不执行模型，参数结构保持旧N1：`--source-root …/source_package --source-sha <本包MF> --actual-inputs <真实JSON> --python <实际V4 shared venv/bin/python> --metadata-output <新目录> --run-output <新目录>`。
4. root 审阅其生成的完整 NORMAL_REQUEST，按明确新资格执行一次；可沿原独立CPU placement外层，但须保存实际wrapper/request，不能冒称与模板字节同一。失败时不自动重试、不改源、不覆盖旧key。
5. 首批结果为output下 `RECEIPT.json`、`ARCHIVE_REPORT.json`、`ORIGINALS.zip`；ZIP内run相对 `RESULT.json`（仅工作成功才存在）、`PROCESS.json`、`FAILED_PREFIX.json`（若失败）、`SOURCE_BEFORE/AFTER.json`、`RETENTION_CLOSE.json`、`SAMPLER_INDEX.json` 和完整evidence。完整外层终态/归档关系仍必要，不能只用math_passed。

该R1单步修复优先；独立max2未冻结草稿不在本包中，也不参与本次执行。
