# HIA 新项目的公开元数据筛查

**两个独立项目的门槛尚未满足。** 按 [既定规则](../causal_hialex_online_20261229/FUTURE_ZH.md) 需要每个未用项目至少 12 个符合条件且不重复的常规文件。所查快照只有 HeptaTorch 存在潜在候选，其全树仍不完整。没有从同一项目拆组、选择排名、冻结新试验、获取候选正文或评分。

[目录清单](METADATA.json) 记录公开 GitHub 元数据。组织公开仓查询返回 14 个。排除既往使用的 Hepta、hepta-runtime、hepta-private-ci、HeptaKernel、Trillionnium-Chain、HeptaBao。剩余八个项目按固定主分支快照核查，七个阴性项目另查 2026 年 9、10、11 月末可达提交和名称匹配 hia 的分支，分支搜索无匹配。

| 项目 | 主线提交前缀 | 不同完整树数 | 观察到的 .hepta 文件数 |
|---|---|---:|---:|
| CEX | 8e685ec2e | 3 | 0 |
| Trillionnium-World | 0f6117a56 | 1 | 0 |
| TrillionniumGame | 7b8f8b5c0 | 2 | 0 |
| hepta-glasses | 719b4bdb3 | 2 | 0 |
| pipecat-rs | 5a6ca7187 | 2 | 0 |
| trillionnium-os | d784e3e12 | 3 | 0 |
| trillionnium-os-desktop | 16bc329f1 | 2 | 0 |
| [HeptaTorch](https://github.com/TrillionniumFoundation/HeptaTorch/tree/4c01eb76dde37dfaa984a4fdab8e916538f136cd) | 4c01eb76d | 0 | 局部 153 |

另用项目名称和介绍索引搜索相关公开仓，查询和计数附于清单。宽松的 Hepta 与 HIA 共同匹配产生 7 个外部同树项目，默认分支只有同一棵含 4 项的树，无 .hepta。仅记录提交、树和计数。不将无关的名称相似项目当作 HIA 语料。

HeptaTorch 的全树请求因响应过大未能完成，改核查 20 个子树，其中 12 个递归完整，另外 8 个仅一级。按常规文件模式和 12,320 至 524,288 字节筛选，153 条中保留 96 条，未发现历史同路径或同对象，仓内去掉 5 条重复，得到 91 个不同的潜在对象。部分路径来自同类算子，未知变体、改写副本及未索引对象不能据此排除。候选数只是已见范围的初筛计数。另一个独立项目仍然缺失，因此不为凑齐名单继续展开数千个不影响双仓缺口的目录。

[离线核查](audit.py) 读取旧取样清单、既有主题路径、主线 2,530 条路径与各分支可用索引。保守排除 5,117 个历史 SHA 标识和 2,766 种历史 .hepta 路径。标识包含提交和树，不能当作源码文件数。部分历史增量索引仅给目录路径，不能复原全部 blob。历史截止点为对应默认分支提交祖先中 UTC 月末 23 时 59 分 59 秒前的一条提交。按树 SHA 去重，只计完整未截断的递归结果。清单记录目录和文件名、大小、模式与不可变 SHA，未读取或保存候选文件内容。没有覆盖所有历史提交、分支和全球仓库。GitHub 默认搜索索引可能陈旧，所以不用其大小命中数替代固定提交的树计数。

离线重算需保留相邻仓库的公开历史清单。原始未裁剪树可按 `GET /repos/{owner}/{repo}/git/trees/{tree}?recursive=1` 复核。HeptaTorch 子树中 recursive 为 false 的记录去掉查询参数。

```bash
sha256sum -c SHA256SUMS
python -B audit.py | cmp REPORT.json -
```
