# HCSN 0.1B 本机记忆与意图分类

这是解压后可直接使用的 CPU 研究包。需要 Python 3.12 与 NumPy，实测版本为 Python 3.12.16和 NumPy 2.3.5，SQLite 来自 Python 标准库。包内自带压缩权重和必要词表，不需要仓库、网络、原始数据、GPU 或 HIA 动态库。下列命令在解压后的 hcsn_carry_0p1B 目录运行。

## 先跑一次

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B carry.py --state example.sqlite init
python -B carry.py --state example.sqlite put 0 21 5 --expect 0
python -B carry.py --state example.sqlite get 21
python -B carry.py --state example.sqlite put 1 21 7 --expect 1
python -B carry.py --state example.sqlite undo 1 21 --expect 2
python -B carry.py --state example.sqlite intent "My contactless card stopped working."
python -B carry.py --state example.sqlite status
~~~

前三条命令创建状态、以来源 0 写入键 21 并查询，返回值为 5。来源 1 写入不同值后合并状态变成 conflict。撤销最后一次来源 1 的写入，合并值恢复为 5，版本是 3。每条命令都是独立进程，关闭后仍可读取上次保存的记忆。重复运行时使用新文件名或先用 status 确认现有版本，init 会拒绝覆盖文件。

- 来源编号为 0 到 2。每个来源有 80 个键，编号为 0 到 79。每格可以写 0 到 15 中的任意整数，空格单独表示。这个接口不能存放任意字符串。编号用于本机分区，不能认证身份。
- get 返回三份读数和合并状态。没有写入为 empty，非空来源取值一致为 found，出现分歧为 conflict。发生分歧时不挑选某个来源代答。
- put、delete、undo 都要求 --expect 等于当前全局 revision。版本不匹配时应先查当前值。每个来源仅保留自己最近一笔可撤销操作，其他来源的更新不会冲掉它。撤销时键也要一致。空删、重复赋值和无效输入会报错并保持原状态。
- intent 支持任意输入文本，分类规则只针对英文 77 类银行客服意图。一次可传 1 至 64 条文本，每条最多 4,096 个字符。输出前三名、分数、前两项差值和命中概念数。无命中、最高分或分差不超过 0.0001 时标注 abstain，其他为 candidate。分数未校准，可能高分误判，不执行任何金融或外部操作。记忆写入不会自动增加词汇或改变类别含义。

继续上例可删除来源 0 的条目，再撤销该删除。

~~~sh
python -B carry.py --state example.sqlite delete 0 21 --expect 3
python -B carry.py --state example.sqlite undo 0 21 --expect 4
~~~

## 备份与恢复

~~~sh
python -B carry.py --state example.sqlite backup snapshot.bin
~~~

保存该命令打印的 sha256。将下行的 HASH 替换为该值。恢复目标必须是尚不存在的数据库路径，原文件会保留。备份和恢复均包含 3 个来源的 Q40 状态、全局及分来源版本和撤销位置。

~~~sh
python -B carry.py --state recovered.sqlite restore snapshot.bin --sha256 HASH
python -B carry.py --state recovered.sqlite get 21
~~~

备份没有加密或签名。摘要只验证与指定字节相符。恢复旧备份会创建独立分支，不会合并后来发生的操作。请在可信本机上使用并妥善保管状态文件。SQLite 事务只覆盖单条更新。不要把同一连接交给多个线程使用。

## Python 调用

~~~python
from pathlib import Path
from carry import Cell, initialize

path = Path("second.sqlite")
initialize(path)
with Cell(path) as cell:
    current = cell.status()["revision"]
    print(cell.put(2, 11, 15, expected=current))
    print(cell.intent("Is there a fee to withdraw cash?"))

with Cell(path) as cell:
    print(cell.get(11))
    print(cell.undo(2, 11, expected=1))
~~~

## 上机校验

~~~sh
python -B carry.py --state example.sqlite verify
python -B check.py
~~~

verify 用四个内置合成事件运行完整模型，按顺序重建并检验 208 个张量，输出父代、内层版、当前活动版和七个读出的摘要。活动版摘要会随记忆变化。check.py 在临时目录检查写入、关闭重开、冲突、撤销、意外退出与备份恢复，并在内存中重放 968 个更新和 8 个权重检查点。它不访问你的现有会话。可用 sha256sum -c SHA256SUMS 复查文件完整性。

还可用 events 读取本机 JSON 列表。每个事件含四项 outcome、fee 和 legal。outcome 取 −1、0、1，fee 在 0 到 1 之间，legal 取 0 或 1。一次 1 到 128 步，从初始时序状态开始，最后一步输出七头读数。数据库只保存三来源记忆和撤销记录，不延续事件的神经状态。

~~~sh
python -B carry.py --state example.sqlite events events.json
~~~

下面是一份可保存为 events.json 的输入。

~~~json
[{"outcome":[1,-1,0,0],"fee":[0.1,0.2,0.5,0.3],"legal":[1,1,1,0]}]
~~~

## 计算边界与来源

逐张量还原 0.1B 首层词组版，叠加 12 个内层写入，随后在首层 48 行物化可变记忆。查询从实际物理行读值。整数更新等价于已核验的 HIA Q40 外积。语义分类从概念向量开始穿过全部 24 层，仅读取末端投影。这里的调用按任务分开，不依赖混合传输。改写没有通过标签拟合或 GPU 训练。

ASSETS.json 列出固定的 22 份资产。categories.json 是 Casanueva 等人和 PolyAI 的 [BANKING77 类别表](https://github.com/PolyAI-LDN/task-specific-datasets/blob/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data/categories.json)，依 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 原样附带。概念词表和 733 词组来自 HCSN 的手写规则。未附测试文本、标签、训练集或已有会话。REFERENCE.json 仅含人工示例和离线数值对照。不同计算库的浮点舍入可能影响摘要和近似平局。
