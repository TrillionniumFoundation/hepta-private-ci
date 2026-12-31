# 状态投影：最新主线已完成结果的独立核验

固定来源为 `ec32807cbe5e5410f1e1dade0e5117c2612612c4`。先读 `FOLLOWTHROUGH_ZH.md` 和 `AUDIT_RESULT.json`。本次没有重复科学面板或提交新的云任务。

本目录只发布新增审阅、独立只读检查程序和来源清单。已在主线保存的 3.14 MB 原始科学 JSON、22.3 MB 原归档及其他上游源码不再重复提交。`FULL_EVIDENCE_PACKAGE_MANIFEST.json` 描述远端备份/Library 完整核验包的全部 27 文件，不是本目录文件清单；本目录完整性由研究包顶层 `ARTIFACT_MANIFEST.json` 覆盖。

完整核验包在本次交付的 Library 证据 ZIP 的 `state_projection_followthrough/` 内，也保留于 ROG 的 `/home/qian-qi/work/wsp-state-projection-bd719729-20261231`。其中 `upstream/` 保存按固定 Git blob 获取的输入；路径、原 URL、Git blob 与 SHA 在 `UPSTREAM_READS.json` 中。

复核时将 `audit_existing_results.py` 和完整 `upstream/` 复制到一个新空目录，再运行 `python audit_existing_results.py`。程序只读保存数据与源码，不导入科学模块、不生成样本；输出以 create-only 方式写入新的 `AUDIT_RESULT.json`，不得覆盖原记录。

36/36 个检查点均依赖已声明的总缺陷参考路线；保守分项路线单独通过 0/36。通过固定面板不等于廉价在线界、移动边界资格或真实 checkpoint 的任务提升。
