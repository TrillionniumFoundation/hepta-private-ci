# MQuAKE-Remastered 的固定编辑与单问协议

## 版本与归属

采用 Zhong 等在 ICLR 2025 的 [论文](https://proceedings.iclr.cc/paper_files/paper/2025/file/f782860c2a5d8f675b0066522b8c2cf2-Paper-Conference.pdf)及 [OpenReview](https://openreview.net/forum?id=m9wG6ai2Xk)。作者 [GitHub](https://github.com/henryzhongsc/MQuAKE-Remastered/tree/349dcc50460c251ee09a6804aab444508a016485) 固定提交 349dcc50460c251ee09a6804aab444508a016485。作者 [Hugging Face](https://huggingface.co/datasets/henryzhongsc/MQuAKE-Remastered/tree/b54712d4b464d7e2d4edccd4022f95ddbcb719e7/data) 固定修订 b54712d4b464d7e2d4edccd4022f95ddbcb719e7，卡片标注 CC BY 4.0。打印摘要与读取代码为本次独立实现。来源表 mq_identity.json 给出下载地址、文件字节数、LFS SHA256、Git 对象及比对记录。不要把数据卡片的许可外推为所有代码许可。

论文 §4.2 为 CF、CF-3K 和 T 提供按题屏蔽冲突的方法。该办法要求随当前案例改变编辑池，作者在附录 F.1 专门为固定参数编辑另设 CF-6334。故本协议主任务选用 CF6334。按当前题的标准路径动态查重、使用原案例索引进入推理或用题内跳数与原图链定位，都不符合这个隔离对照。论文的 GWalk 主要检索编辑事实。这里若提供从整套原始事实汇总出的图，任务须标注为给定原图的封闭世界组合测试，不与纯内部知识或论文 GWalk 直接等同比较。

## 文件结构

四份 HF 文件的整数列为 case_id。questions 是每案 3 条等价提问。answer 及 new_answer 为标准字面值，answer_alias 和 new_answer_alias 分别为字符串列表。answer_extended 不并入 CF6334 判分。single_hops 与 new_single_hops 各含 question、cloze、answer、answer_alias，仅作审计。orig_triples、new_triples、edit_triples 为嵌套的 Q、P、Q 字符串三元组。前两组还带同序的 _labeled 字面形式。requested_rewrite 的字段为 subject、relation_id、prompt、question、target_true_id、target_true_str、target_new_id、target_new_str。split 为字符串键到标签列表的字典。

GitHub 的 JSON 与 HF 的 Parquet 布局不同。作者仓库的 data_utils.py 在 JSON 的 orig 下取三元组，在 requested_rewrite 的嵌套 target_true 和 target_new 下取 id 与 str，分组键名为 6334_split。eval/mquake_remastered/mquake_dataset.py 则采用转换后的 HF 列名。审计只静态读取作者程序，未运行其中的安装、下载或模型代码。

## 避免捷径的使用方法

1. 用独立的资料管理进程验证摘要。预先固定 k、问句位置 variant、种子 seed、scope 和是否允许旧图。四种 k 分别是一整个固定世界，不能把新抽的一批请求当成官方世界。
2. 若需要旧图，在全部 9171 条的 orig_triples 上做去重、排序并丢弃案例边界。v.old_graph(base) 返回整数三元组，v.old_names(base) 分别返回 Q 与 P 两个整数键字典。两个命名空间分开处理。名称为数据提供的英语环境字面形式，有非 ASCII 字符及同名实体，不能假设名字唯一。旧图从整个基准投影，包含评测涉及的旧事实，不能作为未知知识的单独泛化证据。
3. v.edits(base,k) 仅以 train_edited 标记集合的 edit_triples 构造一个去重乱序池。v.edit_names(base,k) 只交付训练请求中主语和新对象的名称映射。编辑器不可取得每案请求组、请求对应问题、旧目标、题号和评分角色。提前生成固定的编辑池，整个评测期间不按问题改变。v.random_subset 仅用于另行命名的干预实验，官方答案未必适用于子集。
4. v.questions(base,k,variant=0,scope='all') 依独立顺序逐次给出单个提问字符串，共 9171 条。仅资料管理方保留顺序与角色映射。scope='test' 为仅测官方目标集的备选。建议每次只给一个问句，重置临时状态。不向模型送入 case_id、题内路径、new_triples、single_hops、其它改写问法、旧答案、别名或评分组。
5. 预测封存后再由独立进程调用 v.score。world='original' 和 world='registered' 各是独立运行。前者只用旧答案，后者按官方测试角色用新、旧答案。采用作者 data_utils.py 的大写后完全相等或别名相等，不自动去标点，单问拒答计错。单问首句与作者程序三问任一成功不是相同指标。不得按答案选择问句、角色、编辑池、是否改写或是否纳入分母。
6. 该库是可信资料方的分列读取器。mq_pq.py 校验整个固定文件后才解析所需列。mq_views.py 负责从不同列加工视图。把整个文件路径、Python 迭代器或读取器传入同一个不可信预测进程仍会泄露信息。实际隔离需由外层启动独立进程、只传预定的视图值。审计不运行下游算法，也没有取得任何下游分数。

## 结构与界限

| HF 文件 | 行数 | 有效索引标签 | 字节 |
|---|---:|---|---:|
| CF3k | 3000 | 本次所见四键全空 | 1405488 |
| CF6334 | 9171 | 100,1000,3000,6334 | 3869488 |
| CF9k | 9171 | 本次所见四键全空 | 3842218 |
| T | 1864 | 本次所见四键全空 | 568513 |

独立读取 HF 的 CF6334 与 CF3k，逐行对照 GitHub 同版本的 JSON，经嵌套字段转换后，分别为 9171/9171 行的 15 个公共字段与 3000/3000 行的 14 个公共字段完全一致。其余两份文件只核验 HF 摘要与结构。固定修订中 CF3k、CF9k 和 T 的 split 并未提供有效的这四档分组，不可把空组当成全部未编辑。

CF6334 文件实际有 9171 案，case_id 连续且唯一。每案 3 个问句，有原始与新标准答案。旧别名列表有 835 案为空，新别名列表有 1355 案为空。旧路径包含 24437 次事实提及，去重得到 9114 条不同的 Q/P/Q 三元组和 9114 个不同的主语关系键。8634 个实体 ID 与 37 个关系 ID 都有唯一的旧名称。实体名按大小写折叠后有 26 个歧义表面词。所有 16739 次请求的 relation_id 及新对象 ID 均与同位编辑三元组一致。仅依靠旧图无法覆盖全部请求键。

| k | 仅训练 | 训练与已改测试重叠 | 仅已改测试 | 未改测试 | 不在本档 | 训练编辑去重 | 仅训练池额外三元组 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 100 | 236 | 91 | 9 | 4513 | 4322 | 263 | 97 |
| 1000 | 198 | 804 | 196 | 2010 | 5963 | 1358 | 71 |
| 3000 | 168 | 2234 | 766 | 914 | 5089 | 3307 | 49 |
| 6334 | 0 | 4302 | 2032 | 63 | 2774 | 5967 | 0 |

每档全部已改测试案所请求的编辑三元组都包含在训练池内。标签 test_edited_unique 在此修订中与 train_edited 和 test_edited 同时出现。按集合实际交集定义分组，不能把含 unique 标签的条目视为独立测试。k 为 6334 时恰有 4302+2032=6334 个已改测试案。合并未改的 63 案，得到 6397 个测试案。训练去重后固定 5967 个编辑，所有键互不冲突，其中 1213 个键在旧图里没有原事实。合并名称可额外提供 1749 个旧图外实体的名称。

### 参考路径审计

此处为数据方在固定编辑池形成后独立做的真值侧检查，不用于更改编辑、选题或推理。将训练池统一覆盖在旧图上，逐边比较已改组的新参考路径和未改组的原路径。缺键和冲突两列可重叠。最后一列只记冲突中目标键由编辑池写入过的情况。逐边相符不是自然语言回答准确率，也不是所有其它架构的上限。断链另见 JSON。

| k | 组 | 案例 | 逐边相符 | 至少一处缺键 | 至少一处冲突 | 与编辑冲突 |
|---|---|---:|---:|---:|---:|---:|
| 100 | 训练重叠 | 91 | 81 | 10 | 0 | 0 |
| 100 | 测试独有 | 9 | 9 | 0 | 0 | 0 |
| 100 | 未改 | 4513 | 4513 | 0 | 0 | 0 |
| 1000 | 训练重叠 | 804 | 700 | 100 | 4 | 2 |
| 1000 | 测试独有 | 196 | 195 | 1 | 0 | 0 |
| 1000 | 未改 | 2010 | 2010 | 0 | 0 | 0 |
| 3000 | 训练重叠 | 2234 | 1880 | 341 | 13 | 8 |
| 3000 | 测试独有 | 766 | 729 | 32 | 5 | 5 |
| 3000 | 未改 | 914 | 914 | 0 | 0 | 0 |
| 6334 | 训练重叠 | 4302 | 3636 | 643 | 24 | 13 |
| 6334 | 测试独有 | 2032 | 1916 | 101 | 15 | 12 |
| 6334 | 未改 | 63 | 63 | 0 | 0 | 0 |

k 为 6334 的已改目标中有 25 案至少一条边与同一个固定池发生同键冲突，测试独有的 2032 案中有 23 案的参考末端实体没有出现在旧名称和训练请求名称里。不能用已改目标路径补旧图后仍声称输入隔离。以上各类失败都应留在原分母。固定权重的输出即使偏离数据参考，也需先区分旧知识缺失、命名覆盖不足、世界冲突和推理失败。

## 复核命令

需要 Python 3.10 以上。mq_fetch.py 仅匿名获取固定修订的公开数据，创建新的私有临时目录。若已有本地固定文件，可直接使用现有目录，不需要下载。结构审计只输出汇总。GitHub JSON 对照是可选复核，文件另从 mq_identity.json 标注的原始地址取得并放在同一私有数据目录。

```sh
BASE=$(python3 -I -B mq_fetch.py all)
python3 -I -B mq_structure.py "$BASE"
python3 -I -B mq_compare.py "$BASE" CF6334
python3 -I -B mq_compare.py "$BASE" CF3k
```

mq_pq.py 只支持这四个固定字节串所需的紧凑 Thrift、Snappy、字典编码与层级信息，不能当通用 Parquet 解析器使用。设计参照 [Apache Parquet](https://parquet.apache.org/docs/file-format/data-pages/encodings/)、[Thrift 紧凑格式](https://github.com/apache/thrift/blob/master/doc/specs/thrift-compact-protocol.md) 与 [Snappy 格式](https://github.com/google/snappy/blob/main/format_description.txt)。下载文件只在私有目录使用，交付包不含原始数据、单条真值、逐题摘要或预测。
