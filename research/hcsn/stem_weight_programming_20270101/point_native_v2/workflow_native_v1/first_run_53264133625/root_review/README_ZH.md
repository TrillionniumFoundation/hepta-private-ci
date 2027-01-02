# 原件独立核对

主审从 Git 完整读取原生 Workflow ZIP 与七项计算预算归档，校验归档摘要后，仅解包并核对原件；没有重复模型前向或测试。

- 原生：34 个 ZIP 成员；31 个 ARTIFACTS 清单对象逐字节摘要相同；七组 BEFORE/AFTER 相同；冻结的 32 个仓库输入、23 个旧 Session 输入、22 个 Point 输入、11 个实际 runtime 源与原锁相同。46 条 TRACE 的九组起止差逐项相减，总和严格等于实际 37/36/1 Program、24/23/1 Point 记录。
- GitHub 原 run API 确认 source f4b0be763390e7db7b066b75e85a13afbf5b29df、attempt 1、success；artifact 18452471750 的字节数与 digest 与 Git 原 ZIP 相同。
- 计算预算：27 个归档成员；15 个输入的原 Git blob、SHA256、字节数全部相符，前后身份相同。七项通过、19 次 numeric.forward、5 次 Python 双轴读出、4 次注入、18 笔预约 35 额度均由原 RESULT 的实际条目重算确认。
- 35 是预约额度；没有把它记为 35 次真实模型调用。七项测试没有独立保留临时 SQLite 文件，不能把调用记录改称数据库事务日志。

ROOT_READBACK_REVIEW.json 是本次只读核对输出。review_originals.py 是实际执行的标准库审阅脚本；其本地路径对应本轮从两份已保全归档及 GitHub API 建立的临时只读目录。原归档、原 workflow source lock 和原 API 保全入口均由上层目录列出。

原生九项的源码还没有计算预算接线；计算预算七项使用 numeric 后端。二者独立通过不自动构成新组合的原生资格。后续新增组合验证必须使用自己的固定源码、调用数和首轮原件。
