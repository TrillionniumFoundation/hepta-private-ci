# 固定快照的对象、分支和原始证据核对

时间为 2026 年 12 月 29 日纽约时间。基准是 [hepta-private-ci @ b5b4cf1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b5b4cf1fe2305c1c620dc2a8c77754936e439fae)。使用独立的[增量记录](DELTA_ZH.md)复核之后 98 次主线提交中的重点文档和实验。增量复核不改变本页的计数基线。

## 取回和核验

从 29,028 条非目录路径中按不区分大小写的 HCSN 子串筛出 2,625 条，共 2,295 个不同 Git 对象。此前的[源码和文档清点](coverage.json)已校验其中 925 个。新增 1,370 个，累计逐对象核对全部 2,295 个的原始字节数与 Git 标识。按路径累计 133,947,280 字节，按对象去重 131,046,623 字节。103 个对象出现在多个路径。没有执行归档中的代码。

| 范围 | 核验结果 | 如何解读 |
|---|---|---|
| ZIP | 47 份全部可读，共 3,478 个文件成员 | 逐成员流式读至结束，无提取。最大的原始结果包 21,510,946 字节，经分段 Base64 拼接，Git 标识和已发布 SHA-256 均一致 |
| GZIP | 51 份均完成解压流校验 | 压缩包内若再有容器，不自动声称内部科学数据都通过 |
| NPZ | 64 个不同对象中 61 份可读，3 份失败 | 出错对象位于专门的坏补丁或坏快照样例，隔离七个引用路径，未计为有效参数 |
| JSON 和 JSONL | 982 个不同对象均与 Git 一致，980 个可严格解析 | 两份语法错误与仓库字节一致。文件传输完整不能保证内容有效 |
| 路径名不含 HCSN 的交叉检查 | 从较早的主题清单追加核对 114 条路径，共 111 个新对象 | 112 条路径的 Git 标识未变。当前直接命中 HCSN 字符串的有 68 条。该清单没有覆盖所有可能的别名 |

[字节检查程序](artifact_census.py) · [分后缀统计](results/artifact_census.json) · [历史索引对齐](historical_indices.py) · [交叉记录](results/historical_indices.json)

## 影响架构和使用的三项结论

1. **参数量需区分读出和主体。** [数值数组复核](array_review_ZH.md)校验 202 条 NPY 与 NPZ 路径的 105 个不同对象，隔离异常归档。旧版的三份远程编辑证据均只替换一个输出行和一个偏置，仿射差严格为秩一。合计 5,635 个不同位置，不能据此证明十亿个独立权重被赋予任务知识。与本分支三档[实际构造](forge.py)和后续末层改动分开。
2. **对账通过与数值通过存在差别。** [记录复核](receipt_review_ZH.md)独立重算后续 156 项有限差分，仍有 1 项失败。误差约为允许值的 908 倍。只留较小差分步长会抹去该例。1,145 处同路径 JSON 引用中有 71 处与当前 SHA-256 不同，涉及 50 个路径。旧版本或来源上下文也会产生差异，不能直接定为破损。
3. **证据要计入编辑总成本。** 既有 r19 在该批次相对基线节约 23.6601 CPU 秒，但比 r18 多 3.5845 秒。即使只扣历史投入，仍差 117.4381 秒。这些是既有运行记录重算，不能外推任何真实设备的能耗或现金成本。

[数组程序](array_review.py) · [数值结果](array_review.json) · [独立测试](array_review_test.py) · [记录程序](receipt_review.py) · [汇总](receipt_review.json)

## 分支口径

[清单](branch_heads.json)中有 258 个不同的 HCSN 命名分支提交，其中 190 个属 research。逐个用固定主线作为 base 进行 GitHub 比较，全部返回 diverged，共 31 个不同的共同基点。每个分支及固定主线都有另一侧不可到达的提交。这只说明提交图不同，合并压缩、变基或相同代码重新提交都可能使内容已经出现在主线。不要将这 258 个分支计为 258 项未整合的独立研究。

其中 242 次返回了至少 300 条文件统计，保守标为可能截断。比较接口返回的可见差异按共同基点计算，与直接对照两个最终文件树具有不同语义。12 月 27 日与 28 日的历史头记录分别含 247、253 个命名分支，其中仍与本次提交号完全相同的为 247 与 252。

[比较结果](results/branch_compare.json) · [检查程序](branch_relationships.py) · [按研究分支分列](results/branch_relationships.json)

## 离线重放

在本目录中执行。ROOT 是含基线历史对象的检出，OUT 是空的工作目录。脚本默认从已准备的缓存核对，本例传入 --checkout 以便由 Git 对象重新生成缓存。只生成一次高层清单。复核结果写到检出目录之外。

~~~bash
python artifact_census.py "$OUT/paths.json" "$OUT/cache" "$OUT/artifacts.json" --checkout "$ROOT"
python historical_indices.py "$OUT/cache" "$OUT/paths.json" "$OUT/extra.json" "$OUT/history.json" --checkout "$ROOT"
python array_review.py --cache "$OUT/cache" --out "$OUT/arrays.json"
python receipt_review.py "$OUT/paths.json" "$OUT/cache" "$OUT/records.json"
python branch_relationships.py results/branch_compare.json "$OUT/relations.json"
~~~

如已持有相应 258 个历史提交，可给最后一条命令追加 --git-checkout 与检出目录复算左右可达提交数和共同基点。默认模式只复核冻结的 GitHub 比较数据。路径覆盖、身份校验、数值重算和生产采纳分别记录。没有逐行阅读所有历史文件，也没有将历史设备回执标为本次重新运行。

## 补足 300 文件比较上限

按 258 个精确提交重新取得[根树标识](results/branch_roots.json)。其中 239 个提交和根树同时匹配 [12 月 21 日已有的树对照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_audit_20261221/evidence)。核对压缩索引 SHA-256，逐条重算旧索引中 261 个提交的 3,946,638 份主题路径归属计数，均与原树统计相符。只纳入本次提交和根树都能对齐的部分。旧索引复核属于对已存元数据的再计算，未重新下载这 239 棵树的全部文件。

另外 [19 棵树](results/branch_direct_trees.json)直接读取未截断的根与子树。与基线目录树号相同的子树复用基线清单，其余逐个展开。分别使用提交号和已查实的树号重读顶层目录，对照名称、类型、模式和对象标识。比较目标是每个分支尖端相对当前基线的路径与原始 Git 对象。该口径只统计分支仍有的路径，删除项不混入。

| 来源 | 精确分支头 | 分支上 HCSN 命名路径次数 | 同路径对象不同或主线缺失 |
|---|---:|---:|---:|
| 对齐历史树索引 | 239 | 2,279,179 | 2,273,499 |
| 直接读树 | 19 | 41,838 | 12,354 |
| 合计，跨分支重复计 | 258 | 2,321,017 | 2,285,853 |

差异合并后有 47,913 个不同的路径与对象组合，涉及 47,572 条路径和 44,947 个不同对象。**44,762 个对象不在基线任一路径下**。这是名称筛选的内容清单，其中可能有日志、输出、旧快照及已替换的实现。不能把它计为独立算法数、遗漏功能数或 44,762 份已经做过内容验证的文件。基线全对象字节核对与这里的分支树统计有不同分母。

[复核程序](tip_audit.py) · [逐提交结果及去重标识](results/tip_audit.json)。若本地 Git 拥有基线和 19 个直接读树的历史提交，在上一节缓存基础上运行以下命令。它将重新取得这些树的路径与对象，校验直接统计，以保存的精确提交对齐其余 239 项。分支头之后的移动和已删除的私有历史均未自动补入。

~~~bash
python tip_audit.py "$OUT/cache" results/branch_direct_trees.json "$OUT/tips.json" --checkout "$ROOT"
~~~

[系统源码与 HIA 构建复核](SYSTEM_SOURCES_ZH.md)进一步验证了这批历史差异中的 695 个对象，并保留了初始构建失败及其处理条件。
