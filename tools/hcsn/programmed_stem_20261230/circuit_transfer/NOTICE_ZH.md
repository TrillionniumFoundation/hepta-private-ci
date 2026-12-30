# 署名、许可与本地重建

公开清单只包含代码、说明、锁、聚合结果及审计抽样序号。MANIFEST.json 校验 19 个文件，自身另计。清单未包含语料、单词表、逐题预测、逐条标签、原始权重或可由字典猜回的词组摘要库。SAMPLES.json 的数字是已排序新增候选池的抽查次序号，不提供原文或文档标识。WEIGHT_INDEX.json 只有总计、配置与整表摘要。代码中含手写地点与语法触发词。

原数据由 Universal NER 团队及原树库作者提供，请引用 Stephen Mayhew 等，2024，[Universal NER: A Gold-Standard Multilingual Named Entity Recognition Benchmark](https://aclanthology.org/2024.naacl-long.243/)，NAACL。固定来源和各自的许可如下。

- [UNER Chinese-GSD](https://github.com/UniversalNER/UNER_Chinese-GSD/tree/2a0c196d7a54d41119fd069874e976a58f0d7dad) 和[许可](https://github.com/UniversalNER/UNER_Chinese-GSD/blob/2a0c196d7a54d41119fd069874e976a58f0d7dad/LICENSE.txt)。[原树库](https://github.com/UniversalDependencies/UD_Chinese-GSD/tree/7e49237502f3040da3d6097b8ba7c4d07ae8e3e1)。
- [UNER Portuguese-Bosque](https://github.com/UniversalNER/UNER_Portuguese-Bosque/tree/f2c2ad67aed900385fbe5d655af41f439c9b3333) 和[许可](https://github.com/UniversalNER/UNER_Portuguese-Bosque/blob/f2c2ad67aed900385fbe5d655af41f439c9b3333/LICENSE.txt)。[原树库](https://github.com/UniversalDependencies/UD_Portuguese-Bosque/tree/e916e156c75b0dfb049f4f8f3a49c36b6b7ed76a)。

两套源的许可均为 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。本研究将源词位投影、大小写去重、编成词项增益，按位置评分，再将结果汇总。RESULTS.json、DIAGNOSE.json、WEIGHT_INDEX.json、DECISIONS.json 和 SAMPLES.json 中语料衍生内容按相同许可提供。PINS.json 与 LOCK.json 提供出处、版本和校验值。独立编写的脚本不包含源语料。若另行分发本地重建权重或投影语料，请遵从源许可的署名、修改说明及相同方式共享要求。摘要寻址不能保护词项隐私，不能将本地重建产物视作已匿名化数据。

## 校验和复验

在当前目录用开启断言的 Python 3.10 及以上执行基础检查。无需 NumPy、相邻目录、原数据或隐藏的权重文件。

```bash
python3 -B public.py
```

基础校验核对公开清单、锁内现存源文件和已汇总指标，独立枚举超几何上界。它不能重建逐项预测，也不能证实抽样过程的独立性。

若在本地已取得上述固定版本的六个 .iob2 文件，将它们放入同一目录，保持文件名与字节不变。设置 UNER_SOURCE 指向该目录，在可写的本地副本执行严格复验。

```bash
python3 -B public.py --source "$UNER_SOURCE"
```

严格模式需要 Linux x86-64、NumPy、相邻锁定依赖及 hia_theta.py 所需 HIA 原件。若仓库路径分离，另设 HEPTA_REPO_ROOT。程序不联网。逐个核验 Git blob 和字节数，从训练词面重新编译权重并与公开索引对比，重建全体预测摘要，再评分并核对正式结果与诊断。抽样位置沿用 SAMPLES.json。投影缓存位于临时目录。冻结的打分脚本读取同目录 WEIGHTS.json，严格模式临时创建，正常或异常返回时只清理自己创建且内容未变的副本。进程被强制终止可能遗留本地缓存。已有权重若不相符会报错，不覆盖。

仅需本地调用读取器时，加 --keep-local 保留本地 WEIGHTS.z.base64。它含可被词典猜测的完整寻址表，排除在公开清单之外。请依 MANIFEST.json 枚举公开文件，勿递归发布个人工作目录。旧版 verify.py 供已有本地投影和本地压缩包的内部复算。