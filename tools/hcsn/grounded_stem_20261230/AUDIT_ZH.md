# GitHub 的 HCSN 研究覆盖与证据强度

2026-12-30，纽约时间。清单固定本轮开发前的对象。研究意见见 [架构与既有实验比较](architecture.md)、[Hepta 接口](interfaces.md)、[直接赋权研究](literature.md)。下面的数量按 Git 对象和路径区分，不能作为模型个数。

## 已查范围

| 范围 | 做过的检查 | 不能据此认定 |
|---|---|---|
| 连接可见的 41 个仓库 | 37 个组织仓与 4 个个人仓，逐仓查询默认分支代码和含 HCSN 的分支名称。仅列出 [14 个公开仓的结果](repositories.json) | 搜索最多返回 100 项，索引遗漏、字面偶合均有可能。未公开各私有仓的清单、文件或身份 |
| [hepta-private-ci 主线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d055b89b582a6d303f315ab3dfe557a8c530f313) | 递归清点 33,066 个文件路径，[2,901 个路径](path_groups.tsv)含 hcsn。核对 [374 份 Markdown](documents.tsv) 和 [720 个代码路径](code.tsv) 的文件内容与 Git 对象。合计 1,021 个不同对象 | JSON、模型二进制、图表和原始资料未逐项复算。没有 HCSN 路径关键词的依赖按需要另查 |
| [264 个具名分支](hcsn_heads.tsv) | 固定不同的 264 个头提交。[对主线的差异](branch_diffs.tsv)有 245 份达到 300 文件上限或有截断风险，故进一步枚举树 | 差异文件不是完整分支。版本不是相互独立的 264 种方法 |
| [跨分支子树](subtrees.tsv) | 检查 research、tools、docs、experiments 直属名称命中 hcsn 的项目，对 tools/hcsn 按下一层逐个取完整后代。共 6,942 次出现，828 个示例路径，892 个不同根对象，去重后 30,186 个文件对象 | 只覆盖上述入口的递归后代。新建分支、已删除版本、其他名称下的架构及全部历史提交没有穷尽 |
| [分支文本索引](audit) | 逐一读取 3,601 个不同 Markdown 和 7,983 个不同代码对象。代码共 56,781,784 字节，按示例扩展名有 Python 7,422、Rust 438、HEPTA 117、HIA 6。合并主线额外对象后共 3,638 个文档和 8,039 个代码对象 | 读取、核对对象、自动提取统计与重点人工审查分开计量。没有逐行解释或执行全部源码。结论只针对有原件或本轮实测支持的部分 |

[branch_objects.tsv](branch_objects.tsv) 以本批次唯一的十位前缀连接根对象。每个对象选一个分支和路径作样本，样本分支数量不表示覆盖分支总量。主线使用路径口径，跨分支使用对象口径。Markdown 记录 UTF-16 长度和标题数。代码用对象 SHA 核对身份，在树给出字节数时还核对解码长度，记录声明行数。源码标记自左向右依次为 theta 或 θ、参数场或 PFT、renewal 或 boundary、Q24/Q48/HIA/HEPTA、编辑、自动求导或拟合、重置撤销或回滚。对应命中数 563、95、1,742、1,536、723、468、987。标记含注释和测试，只作复查导航，不能作为依赖、训练或能力证明。

## 其他仓的实质相关性

[跨仓原件表](audit/cross.tsv)逐项列出 110 份文件和对应提交。最后一列只统计短行中特定字面型式。

- [Hepta 的投影分支](https://github.com/TrillionniumFoundation/Hepta/tree/da1756d9ee9a7b60e6418c8b63ab43edc07a093d)含 35 个 HCSN 路径。V11 有投影、有限非线性、相位缓存和 FULL166 序列。投影子集接收 166 个系数不代表全部运算已原生化。FULL166 文档明确旧输出布局在自持有缓冲处失败，新版本的执行证据必须单独计。网页控制的 V9 VM 和原生 Q24 插值也不能替代这项验收。
- [hepta-runtime 的 SmallHCSN](https://github.com/TrillionniumFoundation/hepta-runtime/tree/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e/qualification/weight_trace_runtime_20261128)的头提交有 10 个改动文件。另核对其默认分支 7 份命中。重点是 Rust 诊断、数值依赖、Bellman 重放、信赖域和笔迹岭回归。诊断工具与经过跨任务验证的基座分开。
- HeptaTorch 的 58 条默认分支命中包含编码归档、传输切片和证据包。至少一处是编码文本内部偶合。没有把这些命中直接认定为新架构。未解包所有历史归档，故也不能据此排除其内部有相关原件。

## 如何复查

在本目录运行 `python VERIFY_TREES.py`，可核对头提交、树引用、出现次数与两类文本清单。加 `--repo` 并给出含固定主线提交的本地仓库目录，可将主线文件映射与 Git 树直接比较。核验某条分支记录时，先从 [分支头表](hcsn_heads.tsv) 找到固定提交，再以 `git rev-parse "提交:文件路径"` 对照完整 git_blob。分支继续前进时也应按原提交复现。
