# 恢复许可、直方图和首达时刻恰好需要 48 位

**两种模式共 140,743,005,110,319 个可恢复状态，比 47 位可容纳的数量多 5,516,754,991 个。** 原有[六字节编码](../student_teacher_compact/README.md)达到了所需的最短定长位数。只考虑纯观察且模式已知时，理论最少为 46 位，原 47 位字段可再节省一位。若只需输出末态动作，或只处理每条流末尾，不适用此下界。

这里计入长度 0 至 512 的所有允许前缀，首达时刻为第一次超过相应定点阈值的位置，未超过则记 0。先前的[免回退证明](../student_teacher_compact/lower.json)保证这与原始整数判决一致。不同事件排列产生同一直方图与首达时刻时只算一个状态，不同模式分开计。这些是可能组合，不能按均匀概率解释成实际使用频率。

| 已知信息范围 | 从未过线状态 | 正首达状态 | 状态数 | 最少位数 |
|---|---:|---:|---:|---:|
| 纯观察 | 225,180,313,418 | 68,015,757,937,581 | 68,240,938,250,999 | 46 |
| 获准反馈 | 235,883,724,558 | 72,266,183,134,762 | 72,502,066,859,320 | 47 |
| 需恢复模式 | 461,064,037,976 | 140,281,941,072,343 | 140,743,005,110,319 | 48 |

## 两条独立计数路线

[第一条](PROOF.md)固定三项正计数和首达所需正事件数量，按首达前最小可行负项数剔除重复。用替换费用推出最高正增量的最低数量，直接以三角数计入剩余组合。两种模式共扫描 16,803,149,384 个可行的正前缀候选，另有部分要检查相邻的负事件数。两线程[计数](results.json)耗时 123.906 秒，原生 CPU 231.921 秒。

[第二条](VERIFY.md)固定全部四项正计数。分别按降序和升序求每个负项数下能达到的首次过线区间，按区间并集累加。每种模式都走过 2,919,618,945 个正计数组合，两种模式合计访问 142,713,159,850 个有效区间。两线程[复算](verified.json)耗时 704.401 秒，原生 CPU 1,192.113 秒。两次计时均不含各自编译。曾有一次[错误的附加检查](FAILURE.md)造成初次独立复算失败，已保留失败及修正。这两个原生程序最终在按第二至第四种正计数总和划分的 1,026 个分片上，未过线和曾过线两列都逐项相同。

[独立输出](direct_counts.txt)每行依次为模式编号、分片号、从未过线数、曾过线数、正计数组合数、有效区间数。0 为纯观察，1 为反馈。核验原始分片只需运行下面的报告测试。完整重算另需 rustc 1.96.0。

~~~bash
python3 -B -m unittest neuro_joint.student_teacher_census.test_report
python3 -B -m unittest discover -s neuro_joint/student_teacher_census -t .
tmpdir=$(mktemp -d)
python3 -B -m neuro_joint.student_teacher_census.count "$tmpdir/fast" | cmp - neuro_joint/student_teacher_census/results.json
python3 -B -m neuro_joint.student_teacher_census.direct "$tmpdir/check" "$tmpdir/slices" | cmp - neuro_joint/student_teacher_census/verified.json
cmp "$tmpdir/slices" neuro_joint/student_teacher_census/direct_counts.txt
~~~
