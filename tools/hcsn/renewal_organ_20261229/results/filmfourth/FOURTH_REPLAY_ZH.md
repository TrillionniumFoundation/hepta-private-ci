# 第四批 12 臂独立核验与复算

本结果包配合第四组抽样协议、核验源码包和此前面板的核验依赖使用。设置 METAPILOT_HOME、META_SECOND_HOME、META_THIRD_HOME 对应前三轮复核目录，提供按约定保管的原始输入、匿名投影、顺序承诺及预测清单。前三条命令仅由独立保管端使用，后续报告可以直接从本包内的汇总结果生成。

```sh
PROGRAM_SHA=b142d1d1b438a94549d8d25f8020770c288f39c7ca9fbe2db9f91972d4ab1d75
SEAL_SHA=dd5a7888e5777d770a317fd4a621149e4921acb7911ee0ec94f2d740f21b2f17
SCORE_SHA=d523762f8c310446b62cd5e360fea62265c13b6cb4c73ffbf7554019a9efaba7
PAIRS=baseguard,basefull,spanraw,spanfull,spanroot,span1/spanroot,span2/span1,span3/span2,spanlocal/span3,spanguard

python3 -I -B fourth_score.py "$SOURCE" "$PINS" "$CATALOGUE" "$PREVIOUS" "$THIRD" "$EXPANDED" "$PUBLIC" "$OWNER" "$DICTIONARY" "$MANUAL" "$SUBMISSIONS" "$SEAL_SHA" "$PROGRAM_SHA" "$PAIRS" > score-replay.json
python3 -I -B fourth_verify.py "$SOURCE" "$PINS" "$CATALOGUE" "$PREVIOUS" "$THIRD" "$EXPANDED" "$OWNER" "$PUBLIC" "$MANUAL" "$SUBMISSIONS" score-replay.json "$SEAL_SHA" "$PROGRAM_SHA" "$SCORE_SHA" > verified-replay.json
python3 -I -B fourth_cross.py "$SOURCE" "$PINS" "$CATALOGUE" "$PREVIOUS" "$THIRD" "$EXPANDED" "$OWNER" "$PUBLIC" "$MANUAL" "$SUBMISSIONS" score-replay.json fourth_commit.json verified-replay.json > cross-replay.json
cmp score-replay.json fourth_scores.json
cmp verified-replay.json fourth_verified.json
cmp cross-replay.json fourth_cross.json
python3 -I -B fourth_render.py fourth_commit.json fourth_scores.json fourth_verified.json > summary-replay.md
cmp summary-replay.md FOURTH_RESULTS_ZH.md
```

二值块检验的第二种算法把每块差值的绝对量记为 d，构造所有 (1 + x 的 d 次幂) 的乘积。每个系数对应一种子集和的计数，指定总块数加一的二进制位宽即可防止系数间进位。把子集和乘二再减去全部绝对量之和即得到带符号总差。以此复查全部精确尾计数。宏 F1 直接用整数公分母、枚举或相同随机掩码按位复算。合成控制覆盖 199 个对比，实际程序与这一核验实现分别检查公式及输入绑定。独立实现使用共同的正式数据源。

每跳再区分原有模板和新增覆盖模板的交叉表独立放在 fourth_cross.json。对每一交叉分组，paired 中先报旧正确、新正确、修复、破坏。该附加表仅用于解释变化，已验证按跳或按模板边缘合计均还原主评分，没有用于选择模型或改写判定。
