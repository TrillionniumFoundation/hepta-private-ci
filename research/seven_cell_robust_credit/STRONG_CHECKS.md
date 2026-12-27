# 双侧终止规则的全量复算

[登记与口径](STRONG_PLAN.md) · [正向结果及下界证明](STRONG_RESULTS.md) · [逆推](strong_reverse.json) · [直接计分](strong_direct.json) · [经验量](strong_mix.json) · [有理数实现](strong_chord.json)

锁定原先停止时的 131,072 对。没有再抽世界、改变策略或重新确定停点。

* 反向条件递推复算了 1,048,576 份分布、524,288 次投影，和正向结果一致。左右两侧合计完整模型调用和 HIA 调用各 7,675,948 次。分段持久保留了批的签名、程序摘要和复算路径。累计工作进程 CPU 1,754.77 秒，不作为墙钟时间或新的独立样本。
* 第二个计分器直接求 670,629,888 个整数项，覆盖两种评分律、三个分组和三个登记前缀下的全部候选阈值。逐组核对完整向量摘要、门槛和通过位。独立 Python 分数实现复算前后两轮的弦界和总变差半径，对照 JavaScript 大整数版本的 12 组结果。另存较松的旧下界作比较。
* 全混合的独立评分下，按原世界权重合并后再算尾险。与父策略比较，平均收益提高 0.00138903，尾险降低 0.00951848，期望调用减少 0.20836622，综合效用提高 0.00585231。按同一口径的单侧总体下界为 0.00248585。样本差值和下界不能互换。初次经验量汇总遇到循环变量复用，修正为独立索引后对原始批次重算。

## 一个不能推出的结论

把每个世界的条件分布单独计分，独立评分下 262,144 个世界中有 40,707 个综合效用上升，20,462 个下降，另有 29,799 个至少一项分量退步，最后一组和前两组可重叠。尾险对混合分布不具线性，所以不能用逐世界差的平均值替代上面的混合值。观察到的退步已排除该固定策略对所有任务都无损。若引入事前切换或保留父策略，必须让切换只使用当时已知的输入，计入再次评分和状态保存的费用，并在独立任务上重新检验。

## 重算

沿用 [STRONG_PLAN.md](STRONG_PLAN.md) 的生成器、源、终止与独立执行映像、封存输出。复算批目录为新建私有目录。计时随机器而变。

~~~bash
set -euo pipefail
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B strong_reverse.py 131072 "$GEN" "$SOURCE" "$TERMINAL" "$INDEPENDENT" "$OUTPUT" "$REV"
python3 -B strong_direct.py "$OUTPUT" | cmp - strong_direct.json
python3 -B strong_mix.py "$OUTPUT" 131072 | cmp - strong_mix.json
python3 -B -S strong_effect.py strong_receipt.json | cmp - strong_effect.json
python3 -B -S strong_chord.py | cmp - strong_chord.json
~~~
