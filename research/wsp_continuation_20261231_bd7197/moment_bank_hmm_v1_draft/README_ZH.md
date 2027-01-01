# 完整策略矩态 bank：有限 HMM 精确代数与真实 F32 验证草稿

源码已写出，尚未 Python compile、source freeze、独审或科学执行。环境离线，不能把 Git 保存当成实际运行。

目标是固定二态 HMM、三步、四个初始联合 law 的 1446×4 精确矩/完整收益 law 对照，以及 1446×2×6 的实际 F32 文件读出。原始科学面板、Checkpoint、旧 360 秒预算和原失败终态均不参与。

## 执行顺序

1. 恢复本目录的全部原字源码；核 DRAFT_STATUS 中长度和 SHA。
2. 在恢复的根目录运行 `python -B source/prepare.py`。这是 metadata-only compile/散列/排他 SOURCE_FREEZE 写入，不导入实验函数。
3. 独立审阅全部源码、冻结配置与真实 metadata 终态，另写 schema 为 `hepta.moment-bank-hmm.independent-source-review.v1`、包含 `review_pass: true` 与真实 `source_freeze_sha256` 的 INDEPENDENT_SOURCE_REVIEW.json。
4. 根执行者核 review 原字 SHA，确认新 actual_once 不存在，唯一运行 `env PYTHONHASHSEED=0 /usr/bin/timeout --signal=TERM --kill-after=1s 64s python -B source/experiment.py --freeze-sha REAL_FREEZE_SHA --review-sha REAL_REVIEW_SHA`。
5. 取得真实外部 exit 后，再做只读独审。任何科学失败保持原样，不自动重复执行。

科学预算为 CPU 60 秒、外墙钟 65 秒、256 MiB 地址空间、单 CPU。源码内主工作绝对截止 58 秒、终态截止 63 秒；外部 timeout 的 TERM/KILL 负责最终墙钟边界。少于 33 MiB 空闲盘时须在科学 intent 前拒绝。

主协议 PROTOCOL_ZH.md 与独立可核推导 DERIVATION_ZH.md 定义树时序、矩阵方向、完整收益 law、精确根号区间、真实操作计数及结论范围。输出只是这一新六维解析编译路线的有限验证，不是实际 HeptaTrader 改进或与 BP 比较的证据。

## r2 静审修订

初始 law/六矩可见而 Z0/R0 的实现值不可见；完整性只针对这一定义的信息集。F32 消费读一次，另两次完整性读取单独计数，成功 worker 总读三次，终态给清单生成后的完整 IO 账。原 r1 草稿在 Git tree 1d59158b5eb96ce5cb2643469d004fab88b56e97 保留；r2 仍未 compile、freeze 或执行。
