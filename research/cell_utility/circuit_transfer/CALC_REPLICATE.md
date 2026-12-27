# 三端学习能继续获益，原补偿条款没有迁移

**原先的固定条款没有通过。** 从 [SVAMP 事后分析](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f027d9111ec01d028eeaa9d10e42a2ae69bece3c/qualification/trajectory-useful-learning/circuit_transfer/CALC_SETTLE.md)带来的核验来源 0、1、3 与同一组每千题补偿，在新题库上出现接收端 2 最差净亏 11.88533 分。12 个预先指定的情形中，最差总体仍有 47.33 分净增。

[事前方案](CALC_REPLICATE_PLAN.md) · [公开数据版本](https://github.com/CogComp/arithmetic/tree/9c8b5855e9d25dc312f25569fccb740cab6ab61e) · [逐组结果](calc_replicate.json) · [复核测试](test_calc_replicate.py)

## 固定题库与新输入

[Aggregate](https://github.com/CogComp/arithmetic/blob/9c8b5855e9d25dc312f25569fccb740cab6ab61e/README.md) 共 1,492 条。剔除说明中的一题，按既定文本处理与此前公开材料完全重合 0 条，组内重复 0 条，余 1,491 条。近似题型和过去公开曝光仍可能存在。首批决策已经封存时，原数字解析器遇到 19 字符的操作数中止。保留此前的 18 字符上限，按方案对非法操作判错。首批选择重跑逐字节相同。15 道超限题留在分母。没有缺少标准答案或不足两个书写数字的题。

各固定动作答对题数为和 336、绝对差 302、积 168、大数除以小数 144。四者已知答案后的可达上限 945。原来按 SVAMP 的 750 条指定提供者记录训练并冻结的选择器命中 339，先前训练需要取得那 750 个终值和 3,000 个动作结果。本次不把这笔投入计入新题的在线核验成本。完全冻结只比最强常数多对三题。下面三种顺序各自从零学习，继续取得新题的独立数值终态。

| 参与方 | 原序 | 逆序 | 正文排序 |
|---|---:|---:|---:|
| 固定集合 0、1、3 | 402 | 364 | 455 |
| 移除 0 | 400 | 366 | 451 |
| 移除 1 | 390 | 369 | 418 |
| 移除 3 | 387 | 380 | 441 |
| 四端同时核验 | 411 | 381 | 467 |

三端及其完整退出的 12 种状态中，实际总正确数至少比最强固定规则多 28，比冻结权重多 25。原序三端比四端少 9 题。表现对次序敏感，不能把同一题库的三个顺序当作三份独立新任务。

## 为什么原来的补偿失效

原方案的参照是绝对差。新题库上最好的固定动作是相加。每次多核验一个动作计 0.005 分，前七批由有资格的来源承担。原补偿向量按 1.491 倍严格缩放，正值为收取。每个最低值可能发生在不同状态。

| 接收端 | 本机绝对差命中 | 补偿前最低净值 | 固定补偿 | 补偿后最低净值 |
|---|---:|---:|---:|---:|
| 0 | 76 | 11.11 | +6.45603 | 17.56603 |
| 1 | 79 | 8.11 | −2.98200 | 5.12800 |
| 2 | 75 | −2.00 | −9.88533 | −11.88533 |
| 3 | 72 | 14.11 | +6.41130 | 20.52130 |

接收端 2 在本次逆序三端核验时只对 73 题，自己没有核验成本。在首份题库中它还能保证正收益并向他人补偿。按新资料重算补偿有解，但这不挽回已失败的跨题库条款。没有实际支付或承诺。核验和回放采用同一操作者维护的公开材料，不代表多方身份、在线验收或真实产出。

## 复现

[操作数失败修正](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/66679afe87eecf74030e9c10fd22a4578fcefd5f)。准备 [GSM8K](CALC.md)、[SVAMP](CALC_TRANSFER.md) 和指定原始文件。COG175 指向 data/questions.json，COSEAL175 指向不存在的临时目录。省略最后一个参数时不写出逐批选择。

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B calc_replicate.py "$ARITHMETIC_ROOT" "$TRANSFER_INPUT" "$COG175" "$COSEAL175" | cmp - calc_replicate.json
python3 -B -m unittest test_calc_replicate
```

数据与研究来源为 Subhro Roy 和 Dan Roth 的 Solving General Arithmetic Word Problems（EMNLP 2015）、Unit Dependency Graph and its Application to Arithmetic Word Problem Solving（AAAI 2017）以及 Mapping to Declarative Knowledge for Word Problem Solving（TACL 2018）。
