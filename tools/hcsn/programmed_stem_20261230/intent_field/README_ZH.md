# 搜索作品的两列编辑跨批改善，但损伤旧类

**两列修改在另一批同来源语句上从 12,887 提高到 13,004 / 13,765，即 93.62% 到 94.47%。它在四个同改权版本中总分最高，但作品类少答对 11 条，未通过预定联合条件。**

[冻结协议及已知 700 句开发结果](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e64b3828a0f431214d105f79d35164240258bd84)先于新数据获取。随后只在[读取器](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f547a4de527827dc09d62e567ac6ce379efad081)处理了[一个代理对的解码](ENCODING.md)。完整预测[记录](RESULTS.json)包含所有 16 个版本，匹配[保存的读出权重](WEIGHTS.json)。

原分区 train_full 有 13,784 条。旧面板出现过 16 种词元序列，与它们相同的 19 条全部剔除。剩下 13,765 条含 13,517 种词元序列，保留重复。此次没有使用官方训练样本学习任何参数。为本次研究专门留出的这批数据不能当作官方测试结果，不能排除原作者、先前模型或他人早已使用过语料。

|读出|未编辑|仅订餐列|仅放映列|两列同时写入|双列改对 / 退步|
|---|---:|---:|---:|---:|---:|
|HCSN 与 HIA θ|12,887|12,910|12,981|13,004|128 / 11|
|原始证据同池化|12,965|12,962|12,978|12,975|16 / 6|
|求和|12,866|12,890|12,950|12,974|117 / 9|
|手写 Transformer|12,869|12,926|12,885|12,942|80 / 7|

- 主版本共 124,587 词，47,093,886 次 HIA 高位 θ 调用。两种新增坐标分别在 1,532 和 1,262 条具有正值。10,971 条的附加贡献为零。140 条选择不同，其中 128 个修正、11 个退步、1 个换成另一错误。单侧精确二项配对 p 约为 9.79×10⁻²⁷，按句假定独立。句型相关与重复使其不能用作用户层证据。
- 订餐 1,782 → 1,809，放映 1,706 → 1,807，作品 1,775 → 1,764。其他四类正确数不变。关闭这两列即可回到父版。六行未改分数无法保证第七行原有正确判决不变。选择跨场景的任务策略还需要领域外输入、独立任务结果和行动成本。
- 两列同时写入后，HCSN 比手写 Transformer 多对 62 条，比静态池化多对 29 条。后者在未编辑时反而多对 78 条。这种次序对读出耦合敏感。没有校准这 62 条差异的用户价值，也不把它外推到大规模预训练模型。

## 复核

数据来自 Alice Coucke 等，[Snips Voice Platform: an embedded Spoken Language Understanding system for private-by-design voice interfaces](https://arxiv.org/abs/1805.10190)，2018，Privacy in Machine Learning and Artificial Intelligence，ICML 2018 workshop。[上游目录](https://github.com/sonos/nlu-benchmark/tree/b86ac7f1577868c42158d0dec77db50956046696/2017-06-custom-intent-engines)，[CC0 1.0](https://github.com/sonos/nlu-benchmark/blob/b86ac7f1577868c42158d0dec77db50956046696/LICENSE)。用 Git 原始字节保存文件。VALID 和 FULL 分别放七个 validate 与七个 train_full 文件，原文件名不动。从本目录执行。最后两条为单句编辑和回退，均未触发外部动作。

~~~sh
set -eo pipefail
export OPENBLAS_NUM_THREADS=1
python -B field.py weights | cmp - WEIGHTS.json
python -B evaluate.py "$VALID" | cmp - DEVELOPMENT.json
python -B evaluate.py "$VALID" "$FULL" | cmp - RESULTS.json
python -B field.py 'Find a movie theater for a show tonight' both
python -B field.py 'Find a movie theater for a show tonight' base
~~~
