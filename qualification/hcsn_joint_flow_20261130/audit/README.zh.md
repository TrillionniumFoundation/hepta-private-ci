# Hepta 当前主树与全历史增量复核

2026 年 11 月 30 日纽约时间 05:22:49 固定 24,320 条 Git 引用，包括 8,332 个分支、7,633 个 PR head、5,887 个 PR merge、2,231 个标签、236 个剥离引用及 HEAD。相对 PR #7610 的上一份 24,248 行公告新增 72 行、移动 12 行，删除 0 行。新发现的 HCSN 研究头为 #7610 的 762d7682。默认分支为 d28e19fb。

|覆盖对象|本次范围及读验方式|
|---|---|
|默认分支|遍历 1,440 个子树和 11,162 条文件路径，实际读回并校验全部 11,024 份不同文件正文，共 118,122,510 字节。正文清单 SHA-256 为 b48e2d18591d3ff59851095fe7f411037849345ce14a5e61df509278f4b88214，与独立冷审相等。12 份正文命中原先冻结的 HCSN 标记。|
|全历史|按本轮公告枚举全部根与祖先。90,017 个提交、422,247 个树、236 个带注释标签，全部元数据按 Git SHA-1 和正文 SHA-256 重新核对。|
|历史正文|391,485 份不同正文、29,893,562,677 字节。其中 390,693 份继承同一内容地址的独立全量冷读，本轮实际读验 792 份新增正文，共 21,757,763 字节，无移除。增量对照直接采用冷审原始公告和原始元数据总账。|
|各引用末端|9,829 棵不同根树合并后有 240,135 份不同正文，共 21,187,655,858 字节。|
|研究主题|可达历史有 21,401 份正文命中同一 HCSN 标记。792 份增量正文中的 100 个命中均还原到具体提交及路径；命中可包括注释、文档、测试和中间修订。|

主分支的持续时间模块编排积分区间，任务流模块处理运行回执，学习产物模块以 TaskLossBackpropagation 为候选接收条件。金融定价图和真实任务对照在研究分支。对主题判断需核读对应数学实现、实验协议和独立对照。审计计数按 Git 内容去重。

## 核对材料

snapshot.json 汇总主树、引用和历史三组计数。advertisement.tsv.gz 是冻结的原始逐行公告。delta.zip 保存所有新旧差集、增减对象的大小及哈希、100 项主题路径、相对 #7610 的引用变化。重跑全历史可使用下列已固定的程序，其输入分别为可读历史元数据的 Git 镜像、旧/新公告、旧冷读回执和独立输出目录。该程序仅补取缺少的变化对象并核对全部元数据。

- [增量遍历和读验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/762d7682bd37d16d389f01220d606bf7d0b251e8/qualification/hcsn_boundary_precision_20261130/auditdelta/history.py)
- [主题正文定位](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/762d7682bd37d16d389f01220d606bf7d0b251e8/qualification/hcsn_boundary_precision_20261130/auditdelta/locate.py)
- [冷读原始回执与公告](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f400d2384831a3fb704fb0c2cff0e8a6175e00e4/qualification/hcsn_prospective_walls_20261130/audit/cold)
- [原生候选接收条件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d28e19fb275915ec6336ca8c0e2a4d87ad871975/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs#L122)
