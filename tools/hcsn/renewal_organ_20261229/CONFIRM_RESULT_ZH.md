# 双句核对增加了少量完整命中

[固定两句读出](confirm_read_ZH.md)仅读上一条 SYSTEM 核对原文和本轮 USER。仅覆盖订餐与播放，分别经历字段来源门、必填键检查、肯定或单项修正检查。结果为离线提案。日期、时间、版本继续使用[既有投影](ARGUMENT_FIELD_ZH.md)。按[已提交的映射及预测摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/47d20b904d22af3792142c0b7545df9f8cbec32c)重新生成，两批随后评分。

## 逐项核对

| 条件 | test | dev |
|---|---:|---:|
| 所有用户轮次 | 42,297 | 24,363 |
| 目标相邻调用 | 2,190 | 1,370 |
| 跨轮已有结果 | 116 | 75 |
| 新读出单独给出提案 | 31 | 14 |
| 新读出在相邻调用内给出 | 30 | 14 |
| 其中全部正确 | 22 | 11 |
| 补入后的全部正确 | 138 | 86 |
| 补入后的提案总数 | 224 | 152 |

test 在原有 1 次订餐命中外新增 17 次，播放从 0 到 5。dev 订餐从 0 到 11，播放仍为 0。单独的核对头只保留字面值时，test 31 份提案中仅 2 条正确，dev 18 份中 0 条。着重保留两套统计，dev 转换后少了 4 份提案，版本适配可以暂缓不兼容字段。

[组合算法](confirm_replay.py)约束为原提案仅在等于 None 时才可增加候选。任何原本完全正确的位置都有原提案，因而绝不撤销完整正确。两套提案没有给出不同非空答案。该性质不保证新增候选正确。test 新提案中 9 次不满足完整命中，dev 有 3 次。选择性提案不能直接发往服务，已有分区也不能作为全新来源。

[评分结果](results/confirm_score.json)中 raw 为已投影的双方历史版，literal 为双句原文版，confirmed 为双句投影版，combined 为补入版。重放需[四个既有目录](ARGUMENT_RESULT_ZH.md)。

```bash
python -B confirm_replay.py TEST_ROOT DEV_ROOT TEST_WORDS DEV_WORDS > local.json
cmp local.json results/confirm_seal.json
python -B confirm_replay.py TEST_ROOT DEV_ROOT TEST_WORDS DEV_WORDS --score local.json > scored.json
cmp scored.json results/confirm_score.json
```
