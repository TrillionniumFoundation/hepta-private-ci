# 固定主线 HCSN 路径下的逐对象读取

**2,530 个文件路径，2,230 个不同 Git 对象，共 129,740,853 个去重字节，全部取得并核实。** 范围是公开 [hepta-private-ci@f8348ee4](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f8348ee430fcb6ec201c673b10bda82125c4d060) 中路径包含 HCSN 的文件，大小写不敏感。按顶层目录分开递归，核对各树标识且没有报告截断，完整快照有 23,725 条文件路径。[树信息](tree.json) 与从 c723cb5c 加 [19 次提交增量](../causal_speech_audit_20261229/README_ZH.md) 独立复原的 HCSN 清单完全一致。其他分支和其他仓的树级清点范围另计。

## 核对层次

1. [paths.tsv](paths.tsv) 给出 Git 标识、尺寸和路径。按字节检查 blob 标识、长度，并记录 SHA256。除最大一个外均在主审环境读取本体。GitHub 单次传输最大文件时中断，遂在第二执行环境按固定公开提交读取同一压缩文件，验证 21,510,946 字节、Git 标识和 SHA256，并读取全部 2,076 个成员核对 CRC。[记录](archive.json) 含成员名序列摘要，主审环境未再次接收 21.5 MB 原件。验证所有对象不等于逐行理解每个实现或执行了全部训练。
2. [objects.json](objects.json) 每项依次为原始字节数、SHA256、分类、数量、计量、命中的主题。Python 用 AST 计函数与类共 2,780 个，JSON 计顶层条目，文本计行，压缩包计文件数与未压缩大小。文本共 830,435 行，不递归展开压缩成员作主题统计。规则和结果见 [inventory.py](inventory.py) 与 [numbers.json](numbers.json)。未载入任意上游模型、未执行扫描对象的代码，未将二进制作为文本推断。
3. 完整可读 ZIP 和 NPZ 共 106 个，合计 4,701 个成员，gzip 为 51 个。另有 15 个分片，按命名恢复三组，两份拼接后为可完整读取的 gzip，一份是二进制，见 [重组明细](joins.json)。计数按对象去重，路径数可不同。
4. 另有 3 个 ZIP 对象校验失败，对应 7 个路径，均在 bad_patch_candidate、bad_source_patch 或 corrupt_snapshot。2 个按 JSON 解析失败的独立对象中，一个是三个 occupied/ADOPTED.json 的共享负例。另一个 [development01/SUMMARY.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8348ee430fcb6ec201c673b10bda82125c4d060/tools/hcsn/native_financial_r20_20261101/development01/SUMMARY.json) 结束于字段值前。不能将这份摘要当成完整的高精度检验通过凭据，未补写其缺失数值。

## 对基座决策的约束

- 106 个文本对象匹配直接赋权、参数场等规则，97 个匹配留出，457 个匹配对照，三组交集仅 10 个。这里统计字面命中，可能遗漏同义表述或把否定描述包含在内。交集不代表十个独立实验。权重编辑应保留局部保持约束、真实后继收益和同功能直接算法三个检查。[PFT 讨论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8348ee430fcb6ec201c673b10bda82125c4d060/research/hcsn_rollover_theta_20261229/THETA_PFT_AUDIT_ZH.md) 中提出的正谱与参数可达性，分别对照了本分支的[正谱状态](../causal_temporal_20261229/README_ZH.md)及[受约束编辑](../causal_stem_20261229/locality.md)。
- 对应宿主、恢复、迭代三组的交集为 5 个文本对象。按[Cell 接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8348ee430fcb6ec201c673b10bda82125c4d060/research/hcsn_foundation_20261227/CELL_REQUIREMENTS.md) 与[固化 HIA 规格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8348ee430fcb6ec201c673b10bda82125c4d060/research/hcsn_rollover_theta_20261229/HIA_INTEGRATION_REQUIREMENTS.md)，核对接口版本、时钟和离线选择。实际运行见[三档状态交接](../causal_handoff_20261229/README.md)、[受控消费者](../causal_consumer_20261229/README.md)及[历史拒绝](../causal_history_20261229/README.md)。未证明跨宿主认证、真实用户收益或自治晋级。
- 此口径会遗漏文件名不含 HCSN 的研究。也没有覆盖每个历史版本、私有原始模型或远程删除历史。结果只对上面的固定版本成立。

## 复算

本目录执行 `python -B verify.py` 核对归档清单、异常位置和计数。要重读本体，按清单将每个原始 Git blob 按标识存放于同一目录，运行以下两条。最大对象如在本地存在，则直接重新验证，否则只使用已保存的第二环境记录。

```sh
python -B inventory.py "$BLOBS" > reread.json
python -B fragments.py "$BLOBS" > joined.json
```
