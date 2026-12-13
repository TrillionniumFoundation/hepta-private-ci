# 仓库全头清点与复算

本次快照来自 `git ls-remote --heads`。脚本按原有分支保护约定，对名称含 hia 的头只保留引用。以所有其余头的当前提交为根，不按关键词选分支。全树独立重新展开。签名清单以原始 Git 对象类型、长度、零字节和内容重新算 SHA-1，对六类文件另算 SHA-256。完整性范围分三层。

1. 全远端 6,882 个分支头，302 个保留，6,580 个纳入。共有 6,405 个提交，6,368 个根树，78,617 个目录树。将相同目录对象在相同前缀的出现次数先相加，再传给下层。根的次数为指向它的分支数，每次向子树传播就是按前缀和子树分组求和。归纳到叶子，得到逐分支展开相同的 91,826,215 个文件出现位置、256,400 项路径/模式/对象组合、211,908 条路径和 231,880 个不同文件对象。二进制和其他文件计入全树，19,250,044,798 字节由 R10 对象长度表和 569 个新对象的实际内容合并得到。只从普通头重建可不使用旧表。
2. 将 rs、py、md、toml、hia、hepta 后缀大小写归一，按内容去重，读取 91,772 个对象，1,513,801,723 字节，33,818,351 行。按扩展名分组时同一内容可以重复计入。第二遍固定字符串复核由 identifiers.py 进行，避免正则遗漏 CellFunctionalRoleV1。每行出现数不能代替可达调用。路径计数和角色进度交叉参见 [架构报告](../architecture.md)。总表中共同出现矩阵的行列按 keys 排列。
3. 架构判断依据有版本定位的源文件、类型契约、调用点、测试及实测，逐项注明边界。未逐行研读全部对象，未运行全部分支和平台。结果针对固定快照，之后的提交包括研究分支本身不在分母内。清点不含仅在历史中存在的对象、标签、LFS 后端、外部子系统以及托管平台全部工单。

## 复算步骤

以下使用 Git 和 Python 3.12，独立临时库。需要远端仍可获取快照中的提交。优先查看 current.tsv、data/heads.csv.gz、data/bindings.csv、data/summary.json、totals.json 和 identifiers.csv。大表可从固定输入重新生成，压缩文件摘要在 totals.json。首次运行请使用空目录，旧分块的断点续跑只检查对象号，复核时从空目录重建。

~~~bash
set -eu
D=$(mktemp -d)
cp *.py current.tsv "$D/"
cd "$D"
git init --bare -q mirror.git
git -C mirror.git remote add origin https://github.com/TrillionniumFoundation/hepta-private-ci.git
git -C mirror.git config remote.origin.promisor true
git -C mirror.git config remote.origin.partialclonefilter blob:none
awk 'tolower($0)!~/hia/{print $1}' current.tsv | sort -u | git -C mirror.git fetch --quiet --no-auto-maintenance --depth=1 --no-tags --no-write-fetch-head --refmap= --no-recurse-submodules --filter=blob:none origin --stdin
python3 -B audit_tree.py mirror.git current.tsv
python3 -B source9.py mirror.git chunks
python3 -B count.py .
python3 -B identifiers.py . mirror.git
~~~

audit_tree.py 的第三个可选参数为旧版对象长度表。无该表时只对六类源文件提取字节数，主清单中不额外生成总字节数和新对象数。source9.py 沿用旧分块的命名，读取本次快照，原有正则和独立固定词扫描分列。压缩摘要依赖 zlib 版本。相比摘要本身，逐个原始对象复核更有信息。
