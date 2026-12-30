# 计算前缀筛选：20 个精确 Fraction 资格例与唯一云端执行

本目录保存固定 20 例纯标准库资格的源码、唯一实际结果、运输版本历史和独立审阅。20 例全部通过：8 个正例、12 个拒绝例。该任务没有调用 Torch、模型、原生 ELF、非线性求根或训练，也没有运行真实 owner 路由；`actual_owner_route_qualified=false` 和 `authority=DENY_ALL` 保持原报告中的值。

## 已验证的范围

八个正例覆盖全损失为一的无收益情况、全零损失、配对对比保留全集、只保留前两个有利选择、最多21个支持原子、均匀原子重排、精确半值取整与单调性，以及全部10个同槽copy替代。十二个拒绝例分别检查错误律类型、重复capture、query出现在support、空support、support过多、向量形状、负损失、损失大于一、用float替代精确Fraction、改变image均值、改变槽费用、catalog不完整。

这些是固定输入上的精确代数与接口资格。它们没有重新读取真实 bank 或媒体，没有产生新的条件误差估计，也没有把筛选策略接入真实四成员 owner。这里不宣称模型质量改善、端到端净收益或完整运行路线已经通过。先前真实模型/完整setup的负结果不受本任务影响。

## 唯一实际生命周期

普通 qiqian Colab 请求为 `ndu-compute-prefix-fraction-ca8ebade3ce1-v1`。正式 plan 通过后执行一次、收取同一请求并释放自有资源；最终状态 COLLECTED，科学 submit 1 次、release 1 次，cloud execution stopped=true。

| 原记录 | 固定身份 |
|---|---|
| 科学执行 H | `1a2c77a3416-49c7-23c46`，succeeded / exit 0 |
| 正式 collect H | `1a2c77d1809-49c7-23ce7`，succeeded / exit 0 |
| QUALIFICATION.json | 145,727 B；SHA256 `4e4598da244c3bfedd1b6e67f8412355b4ffbc7473180cffd025151a384cc801` |
| RUN_RECEIPT.json | 2,938 B；SHA256 `966fa506fb7539378ae535034477b450248f2a2b4fab4fb6557c87eaa562e192` |
| 原科学 freeze | SHA256 `feaabbaee1beadd9547504aef82a776a82d83f297c0be660672d5bb90697d898` |
| 实际 RUN freeze | SHA256 `c88afa406daa8f3857976ec528114d69a6be9016eff3d4cb42ca94143905deca` |
| 实际 V4 上传源码 | 262,103 B；SHA256 `4900b8b80bf6864fe8a362715d50c13e6501fdfface47c86bd7f11133cedebeb` |

实际环境记录为 Python 3.13.18，单CPU affinity，逐进程 AS soft/hard 均128MiB，科学 FSIZE soft/hard 均2MiB。内部10秒、全科学树20秒、driver90秒、provider120秒的冻结界限没有变化。完整树清理取得 ECHILD；不声称已经建立额外的 aggregate cgroup 内存上限。

原记录的资格阶段耗时约0.3862秒，子进程约0.4672秒，监督约0.5616秒，driver归档前约0.7640秒。这些是各自定义阶段的实际观测，不等同于整个云生命周期，也没有被换算成模型计价或推广为性能基准。

## 运输历史与真实大小门

V1/V2准备史、V3被拒绝的顶层源码及各版精确差异和身份保留。唯一实际由V4还原并执行V3的control文本；不把这些control写成从未运行。V2/V3收紧异常/交付成功门，要求 `primary_error is None`；科学151个文件、20个案例、阈值和原计价没有改变。

第一次 V3 正式plan真实返回 `COLAB_SOURCE_LIMIT_EXCEEDED`、exit2：835,478 B超过该端到端门262,144 B。原失败发生在科学提交前，没有对应科学执行或lease。它与后来的唯一成功科学执行分开记账，不把准入失败写成科学失败。

V4采用无损去重和XZ表示，同一原PACKET的173个成员以及五个control文本均逐字还原。最终上传源码262,103 B，距既有门41 B；原RUN、151科学源和所有资源界限保持相同。该改变只修运输表示，没有改已装门、删除源或拆成多个科学任务。完整还原比对与路径映射随本包保留。原科学freeze的141个basis绝对路径仅在execution freeze中变为随包相对路径，文件内容没有变化。

## 实际容量与收取时序

| 容量对象 | 实测字节 | 冻结验收界限 |
|---|---:|---:|
| worker原件、ZIP、manifest全树 | 8,683,485 | 48 MiB |
| 返回用户产物 | 4,414,905 | 24 MiB |
| 平台 stdout / stderr | 456 / 0 | 平台原合同分别限制 |
| 最终collect含平台流 | 4,415,361 | 40 MiB |

两个ZIP共190个成员，逐成员CRC与SHA通过；173个packet成员及151个科学源与最初来源逐字相等。原 `RUN_RECEIPT.artifact_collection_complete=false` 是归档前快照，保持原字节。稍后的 delivery manifest 与正式 COLLECTED 回执证明后续收取完成，没有回写原回执。

只读原件收取保留其完整结果与脚本。ROOT又独立核382个原件、3,998项检查，覆盖190成员、173packet、151科学源、20/8/12计数、资源/清静、submit1/release1、所有容量与生命周期安全投影。ROOT门为 `ROOT_ACTUAL_GATE_V1.json`，SHA256 `72fb4fbba024588dcc28606e9a24b6e4dc039e6473edfdbac194611e3490053a`。独审没有重跑资格。

## 文件组织与复核

- `public_actual/` 是原公开收取目录的逐字快照，包含完整科学源码树、原Q/PARTIAL、运行和监督回执、source before/after、packet、实际上传源码、平台流及安全生命周期投影。
- `history/` 保留各版运输源、差异、路径改写、实际大小门拒绝和还原证据。
- `reviews/` 保留独立只读收取、ROOT源码/执行/实际门与结果摘要。
- `PUBLICATION_MANIFEST_V1.json` 将每项公开文件映射到实际原件路径、字节、SHA256与Git blob，并记录按小逻辑组的提交安排。

所有科学文件都保存在本目录的独立冻结快照，资格只绑定这一份组合。没有将旧依赖写回当前canonical路径或覆盖后续B01修复，不据此声称当前main任意依赖组合已经通过。完整来源和较大的ROOT机械检查原件继续保留在ROG；本包给出其身份索引。

原私有 provider lifecycle、session/endpoint/lease资料不进入Git。公开的是安全投影及原件身份；本任务本来没有私有模型输入。发布整理没有调用科学、训练、native或新的数学求解。
