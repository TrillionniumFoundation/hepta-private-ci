# WeightCode 数学审阅的发布布局

原审阅在 r18_weightcode / r18_weightcode_review 名称下冻结；发布目录为
weightcode / weightcode_review。原 INPUTS.json 和验证器身份均保持，不改路径
再冒充原冻结源。本准备器先核对固定 manifest、7 个审阅文件和 14 个输入，
然后在新目录物化原名称。准备步骤不导入模型，不运行任何 forward。

在发布的 R18 根目录执行：

```bash
python prepare_weightcode_review.py --source . --layout published --output /tmp/hepta-weightcode-review
python -B /tmp/hepta-weightcode-review/r18_weightcode_review/verify_algebra.py --output /tmp/hepta-weightcode-algebra-new.json
```

两个输出必须尚不存在。第二条只执行标准库/Fraction 和纯字符串核对，不重放
WeightCode 模型。后续 offline-transport 独立补充审阅不属于原 7 文件冻结包。
原模型复现结果和完整成本必须读取对应云请求原件；本工具不能改变其执行状态。
