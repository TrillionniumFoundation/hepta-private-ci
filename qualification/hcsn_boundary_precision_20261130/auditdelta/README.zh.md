# HCSN 全仓刷新与实际运行入口

冻结时刻为纽约时间 2026 年 11 月 30 日 03:09:35。原始远端公告包含 24,248 行，主分支指向 `d28e19fb275915ec6336ca8c0e2a4d87ad871975`，HCSN 综合研究 PR #7536 当时指向 `f400d2384831a3fb704fb0c2cff0e8a6175e00e4`。GitHub 逐页独立枚举得到 8,308 个不同分支，其中 934 个分支名称包含 HCSN。冻结公告另有 7,609 个 PR head、5,863 个模拟合并、2,231 个标签、236 个剥离对象和 HEAD。相对于 01:55:11 的独立冷读，新增 90 行、更新 9 行。冻结公告原文 SHA-256 为 `0156e958376ef490dff1ac53ab6bedf6f74041254cb27156ec898e9384438865`。[冻结公告](advertisement.tsv.gz) · [逐项引用差异](ref_changes.json) · [上一完整冷读](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f400d2384831a3fb704fb0c2cff0e8a6175e00e4/qualification/hcsn_prospective_walls_20261130/audit/cold/REPORT.zh.md)

| 对象范围 | 当前数量 | 去重正文字节 | 复核方式 |
|---|---:|---:|---|
| 主分支 | 11,162 个文件路径，11,024 份不同正文 | 118,122,510 | 本轮另建浅仓，从头读取每一份原始字节、校验 Git 对象头及 SHA-1，重算各自 SHA-256 与排序汇总 |
| 所有末端树 | 9,804 棵不同的根树，239,795 份不同正文 | 21,180,338,540 | 枚举本次与上次的完整树集合，实读 393 个新增、10 个退出末端集合的对象 |
| 所有末端及其全部可达历史 | 391,108 份不同正文 | 29,885,995,326 | 实读全部 415 份新正文，共 14,190,412 字节。390,693 份原有正文沿用上一独立冷读，旧正文全部仍可达 |
| 历史元数据 | 89,945 提交、422,006 树、236 带注释标签 | — | 本轮实读全部 512,187 个元数据对象，校验类型、长度、Git SHA-1 及 SHA-256，另核三份已脱离历史的旧对象 |

主分支按旧账同样的行格式重新聚合，结果 `b48e2d18591d3ff59851095fe7f411037849345ce14a5e61df509278f4b88214` 与两台既往主机相同。全历史元数据汇总为 `815ead3ba47e6112b928a73fcef3782f8f32cc8186aa3e6fb34953cda9a6027f`。当期历史正文 ID 排序文件摘要为 `c1ea82471c3db85047aa0ae7c25117c9981e429bea58c872b9307bec0e4fa5a7`。关键词算法在完整可达正文历史中累计命中 21,362 份。新增命中的 61 份全部重新按字节读取，并逐件定位到含其原对象的提交与路径，其中 39 份可直接从当时的 #7536 读取。[主分支 12 条命中文件及重读收据](refresh.json) · [可达图结果](history-refresh.json) · [61 个原件位置](new-marker-paths.json)

## 主分支与研究实现

主分支中 `hepta-neuron` 包括时间区间及批的计划、记账、编码和恢复。`hepta-automation` 与 `hepta-learning-artifacts` 提供作业、TaskFlow 和候选入口。`HcsnLearningRuleV1::TaskLossBackpropagation` 与相应的梯度计数、优化步和摘要检查约束了现有研究候选如何进入服务。研究分支的两层有限体积网络及其再放电、金融通道选择和权重收据可以单独审验。[时间与状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d28e19fb275915ec6336ca8c0e2a4d87ad871975/codex-rs/hepta-neuron/src/continuous_time.rs) · [候选准入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d28e19fb275915ec6336ca8c0e2a4d87ad871975/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs) · [语音试验中的原生发布和冷读](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f400d2384831a3fb704fb0c2cff0e8a6175e00e4/qualification/hcsn_reachable_rate_20261130/service/REPORT.zh.md)

`FinancialChannelFVNetwork` 的定义位于 `qualification/hcsn_literal_put_20261129/literal_fv.py` 第 38 行。默认风险通道是 `credit_loss`。需要额外约定的共壁美式看跌时应显式给出 `risk_channel="american_put"`。父类有限体积输运保留原网络的递归状态和层间对数壁。研究报告两处给出的相同相对链接不能在当时提交的 Git 树内解析。补丁将它们指向该提交中实际存在的共壁、双价、BP 和状态验真说明。[实际网络入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f400d2384831a3fb704fb0c2cff0e8a6175e00e4/qualification/hcsn_literal_put_20261129/literal_fv.py#L38) · [共壁报价、网络检查及结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f400d2384831a3fb704fb0c2cff0e8a6175e00e4/qualification/hcsn_literal_put_20261129/README.md) · [两个引用的修正](reference-links.patch)

## 复算

`refresh.py` 接受主分支 Git 仓、上一 gzip 公告、未压缩新公告及输出目录。它直接从 Git 对象读取主分支。脚本同时核对完整引用名和对应对象。运行 `history.py` 时依次传入 Git 元数据镜像（允许 `blob:none`）、上一压缩公告、本次压缩公告、上一 `COMPLETE.json` 和输出目录。镜像需能从同一 Git 仓的 origin 按对象 SHA 获取缺少的正文。脚本枚举两份冻结公告的全部可达对象，校验已知旧计数与公告摘要，再读取全部现有元数据和正文差异。最后以镜像及输出目录运行 `locate.py`，可重建所有新增关键词命中的提交和路径。三个程序均仅在本地生成文件。[主分支重读](refresh.py) · [可达元数据与正文增量](history.py) · [新增文件定位](locate.py) · [上一原公告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f400d2384831a3fb704fb0c2cff0e8a6175e00e4/qualification/hcsn_prospective_walls_20261130/audit/cold/advertisement.tsv.gz) · [上一完整收据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f400d2384831a3fb704fb0c2cff0e8a6175e00e4/qualification/hcsn_prospective_walls_20261130/audit/cold/COMPLETE.json)

## 原持续研究的独立终态核验

这里的注册目标是原研究所有者累计完成 72,900 秒的已验收推导及实验轮次。计时使用各轮原进程的单调时钟，实际训练运行、Git 审计和外部验证器分别记账。纽约时间 03:30:35 对原时钟重新读取全部已验收证据时，已完成 21 轮、20,172.032 秒，24 条原始索引记录包含最初 3 次未验收尝试。逐件重读的范围为 21 篇结论与 1,050 条已登记证据，共 102,655,441 个证据字节。跨轮复用的文件按各自索引记录计数。原记账程序收录工作目录中不大于 8,000,000 字节的常规文件，并忽略 Python 缓存。当时第 25 轮正在执行。[现场重读](original-owner-observation.json) · [与原进程绑定的挂接回执](original-verifier-attachment.json)

原研究进程逐轮将结论与证据清单追加到日志并执行 fsync。原有两个观察器只报告进度。新核验器绑定原进程身份，使用 macOS 文件追加、进程退出的内核通知，每次有新记录时校验已验收工作。同一进程达到门槛或真正停止时，它重新读取整份索引，检查轮次连续性、已验收秒数、各篇结论的 SHA-256 与全部登记文件的 SHA-256。单轮编目和履历哈希说明记录与文件一致。对于证明正确性和训练质量，需要阅读该轮报告及独立试验本身。[每件证据的核对代码](owner_verify.py) · [事件驱动核验](final_watch.py) · [Mac 上目标达成与提前退出两个合成对照](owner-events-smoke.json)

另一个事件订阅程序只识别上述原核验器发出的终态。收到终态后，它再独立读验一次原件，仅在固定分支 `research/hcsn-boundary-edit-precision-37b767` 的 `qualification/hcsn_boundary_precision_20261130/auditdelta/final-research.json` 创建一份包含终态、覆盖、时长与摘要的小文件，并回读 Git blob SHA。内容不同的既有同名文件会使发布停止，任何后续训练均由原研究进程执行。外部文件出现前，本目录的挂接和初始回执只说明已通过的轮次及正在等待的状态。[条件发布规则](final_publish.py) · [空闲、伪造、提前退出、幂等及异文冲突的离线复核](publication-smoke.json)
