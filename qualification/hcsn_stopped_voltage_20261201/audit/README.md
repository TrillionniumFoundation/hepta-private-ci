# 全仓快照和连续研究归档复核

美东 2026 年 11 月 30 日 20:23:07 冻结 GitHub 实际公告，主线 `b738c187016371a60165fdf82ca2a57112f5082a`。公告有 24,670 行，包含 8,455 个分支、7,747 个 PR head、6,000 个 PR 合并引用、2,231 个标签、236 个标签解引用和 HEAD。与 08:57:42 的上一次完整冷读相比，新增 273 个引用、移除 6 个、更新 37 个。不同文件可命中多个主题。文件名采用 `git rev-list --objects` 为对象给出的一个代表路径。

| 范围 | 实际核验 |
|---|---:|
| 当前主线 | 11,162 个路径，11,024 个不同正文，118,123,996 字节逐份重算 Git SHA-1 与 SHA-256 |
| 当前全历史元数据 | 90,876 个提交、425,898 棵目录树、236 个附注标签，逐个重算两种散列并核对 Git 身份 |
| 当前全历史正文 | 395,832 份，30,346,782,362 字节。上次冷读覆盖 392,708 份，本次重新计算两次可达对象集合的差集，逐份读取新增 3,124 份、387,273,137 字节。旧正文退出可达集合数为零 |
| 新正文关键词扫描 | HCSN 142 份、自由边界 8 份、生理动力学 86 份、权重编辑 28 份、序列模型 66 份。沿用历史英文匹配式，对中文、不含标记的程序和压缩包另结合路径及实验报告解读 |
| Git 复现实验包 | PR #7635 指定提交第 36–87 轮共 52 轮。独立校验每个分片、完整 ZIP、逐成员长度、CRC、SHA-256 和结论摘要。累计 4,876 个公开成员实例，解压 368,373,947 字节，953 个仅列于原机清单的成员独立计数 |

`refs-delta.json` 可从前次公告逐字节重建本次公告；两次公告均以 SHA-256 绑定。`snapshot.json` 给出确定性排序的主线、增量正文及全量元数据账本摘要。`new-blobs.tsv.gz` 与三个 `main-blobs-*.tsv.gz` 分别存逐对象行，按数字顺序解压并拼接主线三段。`new-topic-paths.json.gz` 只含新增正文的命中记录；不同对象历史上可以共用同一文件路径。研究归档的成员是公开复现包实际纳入的材料；源数据、设备与原机专用成员的复验有单独范围。文件本身验真与数学论断成立、实验证实推广是独立的问题。

## 主线与研究实现

与上次主线相比，Git 只显示 `codex-rs/hepta-control-plane/src/module_runtime.rs` 与其保留测试两份正文改变。`codex-rs/hepta-neuron/src/continuous_time.rs` 维护左端输入采样、真实物理时间间隔及重置/不应期时间窗的接口。`codex-rs/hepta-automation/src/hcsn_taskflow.rs` 与 `hcsn_job.rs` 负责签名训练任务与持久作业状态。`codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs` 核对训练请求与候选身份。论文定价、PyTorch 实现和跨模态测量集中在研究分支。

- [#7660 的共同壁模型、开放问题与实测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/978549db24bf0a352466b4b0bd95b0e50ec051f8/qualification/hcsn_indexed_ports_20261130/README.zh.md) 覆盖双原证券、共同壁 put、独立供者生理预测、语言、运动、图像及语音对照。其八层生成树与后缀条件概率表预测等价，BP-free 的计数拟合与深层通用权重学习应分别计量。
- [#7635 原研究账本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a7ad6810712de35bcfd9519b1f2fd9e0fd90af35/qualification/hcsn_joint_flow_20261130/continuation/final-research-t5.json) 的第 81 轮已越过原始 72,900 秒阈值，共 75 个有效轮次、73,392.290 秒。第 87 轮归档累计 78,600.910 秒；相对第 46 轮严格锚点的 38,506.667 秒为新增 40,094.243 秒。多个不同锚点用各自目标计时。
- [第 82 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a7ad6810712de35bcfd9519b1f2fd9e0fd90af35/qualification/hcsn_joint_flow_20261130/continuation/rounds/0082/conclusion.md) 的同时刻释放与反馈采样顺序能让累计放电的导数反号，两种分支都守恒。[第 87 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a7ad6810712de35bcfd9519b1f2fd9e0fd90af35/qualification/hcsn_joint_flow_20261130/continuation/rounds/0087/conclusion.md) 的双层解析前向语音任务为 82.92% 准确率、0.4131 NLL，同图 BP 为 85.83%、0.3464，原始岭回归为 85.00%、0.3475。仅拟合用时不能推出同质量优势。
- [#7702 的开发集消融](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7702) 在已有 192 个训练样本、64 个开发样本上改变了跨层特征组合。41 维加性头的 XOR 为 32/64，固定乘性交互为 55/64。该实验未打开最终测试集。

## 复核

在装有 Git 与 Python 3.10+ 的机器上，于此目录运行下列命令。首次执行会拉取固定根的元数据、增量正文及主线正文。`--graph` 指向本研究使用的无浅克隆边界的 Git 对象库；不存在时脚本会新建。原始 Git 远端须仍可按固定 SHA 提供历史对象。

```sh
python verify.py --graph /tmp/hcsn-snapshot.git --out /tmp/hcsn-check --fetch
python verify_rounds.py --graph /tmp/hcsn-snapshot.git --out /tmp/hcsn-check/rounds.json --fetch
cmp snapshot.json /tmp/hcsn-check/snapshot.json
cmp rounds.json /tmp/hcsn-check/rounds.json
```
