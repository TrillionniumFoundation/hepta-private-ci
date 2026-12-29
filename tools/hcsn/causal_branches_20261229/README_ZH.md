# 253 个 HCSN 分支的专题树审计

**225 个固定分支含有 `tools/hcsn`，28 个没有该目录。** 这 225 个分支只对应 28 棵不同的专题树。最常见的一棵仅含 27 个文件，却被 172 个分支共享。比较次数不能代表独立架构数。

针对当前设计，本次最有价值的历史比较是把 0.1B 的地址页由跨阶段复制改成跨跳复用。同样的公开结构化请求上，小模型的循环布局追平 1B 单次布局。对于要保留时间与连续状态的 Hepta Neuron 和 Hepta Cell，建议把该机制限定在独立的事实查询端口，保留原有的时间更新与身份约束。

## 逐树覆盖

固定 [公开仓库](https://github.com/TrillionniumFoundation/hepta-private-ci) 的 253 个历史提交。此前相对 [旧主线](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/caa241095262e045e09579f432bddcd15f311e22) 的 compare 有 239 条恰好返回 300 行。本次用[归档根树清单](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_evidence_20261228/all_tips)匹配 252 个提交，另一个提交即归档自身，经 GitHub git/commits 取得根树。逐个读取 253 棵不同根树，再读取按 SHA 去重的 33 棵 tools 树和 28 棵 tools/hcsn 递归树。所有树请求均完整且未截断。根目录与 tools 一级目录仅取树项，递归计数仅含文件 blob。

| 统计范围 | 结果 |
|---|---:|
| 按分支累加的文件记录 | 57,588 |
| 其中未见于对应旧 compare 路径清单 | 54,669 |
| 按不同专题树累加的文件记录 | 49,259 |
| 不同相对路径 | 11,219 |
| 不同路径与 blob 组合 | 11,282 |
| 独立 blob 数 | 10,714 |
| 独立 blob 的声明字节合计 | 773,039,230 |
| 有多个 blob 版本的路径 | 52 |
| 按代码扩展名筛选的独立 blob | 3,164 |
| 按记录扩展名筛选的独立 blob | 4,791 |

比对[主线快照](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cd7b07de328be75f9cf33b5c9ad877f31026e529)的同一专题目录，历史面板中有 9,942 个路径和 9,506 个 blob 未见于该快照的对应目录。224 个一级子目录名中有 148 个未在该处出现。不同路径可能有相同内容，其他目录仍可能保留同一对象。对比清单省略不变文件，54,669 条未出现的记录不能解释成漏掉了同等数量的变更。字节合计来自树元数据，本次没有下载全部内容。

- [branches.tsv](branches.tsv) 关联分支、固定提交、根树和专题树，短横表示缺少该目录。[coverage.json](coverage.json) 给出各树计数、规范化摘要、扩展名口径及六图复算结果。
- [directories.tsv](directories.tsv) 列一级专题统计，点号表示根级文件。[variants.tsv](variants.tsv) 完整列出 52 个多版本路径的 115 个版本，包括 R22 参数、值通道、owner、QVI、成对更新和 R12 统一单元。
- [research.json](research.json) 覆盖 20 棵不同 research 树的一级目录，匹配名称含 HCSN 的 100 个目录名，102 个子树 SHA。仅对选定的 11 个专题继续下钻。[evidence.json](evidence.json) 固定正文核查所用的 20 份说明与 1 份数值表。
- qualification 下存在 167 棵不同目录树，本次只保留其身份。其他源码目录、未命名为 HCSN 的分支、删除历史和封装归档没有在本轮递归核查。这里的完整性限于所列 253 个提交下的 tools/hcsn 目录。

## 改变架构选择的数字

从[六图原始评分文件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_sixgraphs_20261229/SCORES.json)逐个汇总六张图，逐一核对十种布局的正确、错误、未答和跨图数。对每张图检查正确、错误与未答之和等于题数。全套共 14,599 条请求，去重后有 9,313 个程序。下表只列与模型选择直接相关的五项。

| 布局 | 正确 | 错误 | 未答 |
|---|---:|---:|---:|
| 0.1B 单次 | 661 | 0 | 13,938 |
| 0.5B 单次 | 3,855 | 0 | 10,744 |
| 1B 单次 | 10,645 | 1 | 3,953 |
| 0.1B 复用 | 10,645 | 1 | 3,953 |
| 同信息字典 | 10,645 | 1 | 3,953 |

[原始布局试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_sixgraphs_20261229/README_ZH.md)中，四阶段复制键时，0.1B 只容纳 6,144 个键。改用单跳共享后，全部 21,967 个键放在同一组权重里，需执行 23,243 次单跳。每次从冷状态开始，把计算得到的 32 维实体段传入下一跳。六图中每一图的五项计数均与 1B 和字典一致。去掉图号后有 2,395 条跨图读出、1,673 条错答。建议把来源和角色命名空间纳入键本身。此次重算针对评分原件，没有重跑模型。图、关系和事实预先给定，结果只支持结构化查询。

[可撤销编辑版本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_looptool_20261229/README.md)每页减去一行作为负参考，24 页总容量降到 24,552 键。替换目标需联动该键及参考列共 64 个位置，随后重建索引并事务提交。循环模型和字典均能在同一处缺边停止，10,646 条走完全程的请求中仍有一条答错。[时钟试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_clockrobust_20261229/README.md)将偏置推入 F32 饱和区后抵消了所测漂移，牺牲时间分辨率，不能直接移到连续记忆通道。[三档稀疏执行试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_mqfast_20261229/README.md)恢复了 18 个原密集摘要，但专用字典在相同信息下仍快 13.1 至 21.6 倍。

## 权重与宿主的限制

- [R22 有效维数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b35dc241271a111c27b1a5fea72ad0112b43cd1a/tools/hcsn/full_parameters_r22_20261102/EFFECTIVE_DIMENSION.md)指出九个物理坐标先压成边界、漂移和扩散三项，固定重置插值区间内 2,001 维构造的 Jacobian 秩至多为 3。九个非零偏导不能证明九个独立编辑方向。[风险通道分析](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b35dc241271a111c27b1a5fea72ad0112b43cd1a/tools/hcsn/native_value_channels_r22_20261102/NONREDUNDANCY.md)给出增加可区分性的局部论证，仍需同预算任务对照。
- [双层 H–X 边界试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b84f21e21990e93a1a8194f4db84ead0b89b218/tools/hcsn/hx_two_layer_boundary_r16_20261101/RESULTS.md)测得纯金融条件通路的梯度范数为全梯度范数的 0.8634%。这是局部范数比，不能用作因果贡献率。[隐式相位逆写入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/55cbc64fe18be113759c03a875c8c4f9d48c2348/tools/hcsn/fixed_upper_phase_edit_20261222/README.md)依赖已给定目标与旧状态。[五个检查点的 Bellman 蒸馏](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/900593756a336bc6b5151733f9f4f660f910d3a6/tools/hcsn/wsp_oracle_distill_20261122/README.md)在分布外的平均效用由原版 0.117413 降至直接写入后 0.066343。编辑器应以原任务收益和未受保护输入做验收。
- [HIA 角色读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_rolehia_20261229/README_ZH.md)完成三档各十项角色数值化，通信链仍由主机复算，尚无失败后成功重试的可核实回执。[三档恢复记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_owner_wideplus_20261228/README.md)合计 48 次前向，三次进程终止后均恢复了断点，只有 0.1B 验证跨版本切换。[并发交付记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1545bbdd521bfd538a914b56ce8f5ee64a4fd856/research/hcsn_perf130_20261229/README.md)尚未完成 16 路、4 秒的正式批次。这些限定均来自所引提交，当前部署状态需另行确认。

## 复算

本次以 GitHub 连接器返回内容运行 [audit.py](audit.py)，二次重算逐文件一致。运行 `python audit.py --github --write-version-list versions.tsv` 可通过 GitHub CLI 重新读取 28 棵专题树、主线目录及评分表，核对三份统计并重建 11,282 行版本表。包括标题行的 UTF-8、LF 格式 SHA-256 为 `3701910f66eea254b130b18ff9c17da8f81c6163e1efc06175a32071a37101c2`。树摘要按路径、对象号与字节数排序，用制表符分列，逐行以 LF 结束。

持有全部 Git 对象时可改用 `python audit.py --git REPO`，额外核验各提交与根树、tools、research、qualification 的关联。此环境使用连接器完成首次取数与本地缓存复算，未另跑命令行网络读取或完整克隆核验。旧 compare 差额与分支名属于历史快照记录。
