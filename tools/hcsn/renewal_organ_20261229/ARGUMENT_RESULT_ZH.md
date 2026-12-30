# 把字段送到与从原话推断字段分开验收

同一个 SGD 版本，两条实验路径均为 CPU 执行，未发出任何服务调用。[评分前的提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/069358094805567699e259c18967454e224d4475)固定了两个分区 66,660 个用户位置的预测摘要、顺序、预测代码、类别输入和计分器。已有其他研究使用过这两批数据。

## 给定字段

[多帧编码](task_frames.py)采用确定的键排序和 UTF-8 长度。每帧 56 个五位符号。35 字节中用五字节标出请求编号、片号、片数和有效长度，剩下的 30 字节依序装填正文与末尾四字节校验。接收端同时检查独立给定的正文摘要。单条请求最多 255 片，最多 7,646 字节正文，调用方负责区分轮次与绑定清单。校验值不代表授权。

[完整重放](results/task_replay.json)给出 2,190 条已经知道全部参数的请求，正文共 158,735 字节，分别有 213、837、511、84、459、86 条使用一到六帧。共 6,567 帧走 0.1B 路径、时序层和本地 SQLite 恢复。中间整数比较 2,206,512 项。全部逐字恢复，逆序重投也通过，缺片、冲突副本、载荷损坏、错序号和外部清单不同各 2,190 例均被拒绝。这一实验绕过了意图、字段和时机预测。

## 只读当前用户原话及冻结的七类预测

[预测方法](argument_head_ZH.md)手写识别规则和三层 HIA 权重。[计分规则](argument_score_ZH.md)对方法、字段和值要求完全相等。[全分母结果](results/argument_score.json)如下。覆盖列为主分母里有任何提案的回合。末列单列整个分区中的其他提案。

| 分区 | 相邻调用 | 非空调用 | 覆盖 | 接口正确 | 键集合正确 | 完全相同 | 分母外提案 |
|---|---:|---:|---:|---:|---:|---:|---:|
| test | 2,190 | 1,977 | 164 | 154 | 131 | 62 | 19 |
| dev | 1,370 | 1,259 | 113 | 92 | 78 | 33 | 21 |

- test 首轮 42/564，后续 20/1,626。天气 34，影片在线搜索 4，另一类影片搜索 16，查音乐 8，其他接口全部为零。只看发出的 183 份提案，62 份达到本研究的完全相同条件。
- dev 首轮 17/326，后续 16/1,044。33 条全是天气，跨接口允许同义键名后为 42。两区空参数调用共 324 次，设计上全部暂缓。
- test 5,476 个真值字段中，133 个完全相同，81 个键对值错，5,262 个缺失，另有 17 个多余字段。dev 对应为 3,390、71、56、3,263 和 25。提高分类精度或扩充传输带宽都无法单独修复这些错误。需要测读历史、参数表示、接口差异与未出现的日历信息。

## 复算

按[角色封存](DIALOGUE_RESULT_ZH.md)和[开发分区复验](DIALOGUE_DEV_RESULT_ZH.md)恢复两份词法预测目录。按 [HIA 运行器](hia_q38.py)提供已核验的原生文件。建议单线程 BLAS。

```bash
python -B argument_replay.py TEST_ROOT DEV_ROOT TEST_WORDS DEV_WORDS > local_seal.json
cmp local_seal.json results/argument_seal.json
python -B argument_replay.py TEST_ROOT DEV_ROOT TEST_WORDS DEV_WORDS --score local_seal.json > checked.json
cmp checked.json results/argument_score.json
```

这些是标注的模拟对话，不是用户授权的真实请求。回放所需的数据遵循 [SGD 来源许可](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/LICENSE.txt)，此处未打包对话。
