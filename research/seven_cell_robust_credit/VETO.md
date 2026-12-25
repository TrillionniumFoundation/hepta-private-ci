# 两种控制器都要求时才付费

[预定方案](VETO_PLAN.md) · [开封前策略](veto_lock.json) · [评分](veto_results.json) · [实际交付](veto_io.json) · [标签敏感性](veto_sensitivity.json) · [等预算对照](veto_budget.json)

**在六个新来源上通过原定的同数据阈值比较。节省一部分付费输入也损失了准确率。** 按每答对一条得 16 分、每次购买扣 1 分，保留合并阈值 P 与收缩强度 8 的 Q 同时请求的行动。用 A、B 的相同信息拟合双方。相对 P，少买 5,078 次，少答对 262 次，净增 886 分。平均正确率下降 0.436 个百分点。结论限于这项价格明确的分类任务。

[规则](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6888513aea3306a164c2301665d6e62a397788d0)先于[拟合](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c0bba5d365c755866d8189f393b83813300e7579)，拟合先于[评分和交付](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a78b12523bd03539a65722d96e4cd2d244655f0b)。训练和评分由同一研究方运行。C 有 938 条去重记录，每条出现于 32 个特征排列和两种距离的组合。60,032 个位置只用来结算，不能当作同样数量的独立观测。切分按行随机进行，C 表示留出集，没有日历时间外推保证。完整记录去重也不能保证主体独立。

| 固定选择 | 答对 | 购买 | 净分 |
|---|---:|---:|---:|
| 全不读 | 38,138 | 0 | 610,208 |
| 同数据阈值 P | 40,599 | 20,289 | 629,295 |
| 固定收缩 Q | 40,540 | 18,904 | 629,736 |
| 交集 | 40,337 | 15,211 | 630,181 |
| 并集 | 40,802 | 23,982 | 628,850 |

## 得失在哪里

| 来源 | 原始 C 条数 | 相对 P 总分差 | 每位置差 | 相对全不读 |
|---|---:|---:|---:|---:|
| concrete | 248 | +358 | +0.02256 | +11,083 |
| biomass | 134 | +58 | +0.00676 | +4,724 |
| fastfood | 127 | +359 | +0.04417 | −647 |
| GrinnellHouses | 163 | +268 | +0.02569 | +3,671 |
| mlbbat10 | 245 | −167 | −0.01065 | +965 |
| BirdNest | 21 | +10 | +0.00744 | +177 |

来源等权平均 +0.015994，最差 −0.010651，5/6 为正。对全不读比较时最坏来源 −0.079601，未满足相同的 −0.02 下限。快餐表里两个方法都为额外信息付费过多。删掉任一来源后的五源均值仍为正。另按六个来源分别翻转符号，在独立对称的假设下单尾有 4/64 种达到观察值。这个事后计算不构成显著性证明。

[HIA](paired_gate.hepta)对两个 32 位动作表求共享位 S，合并位为 P+Q−S。其和最多 $2^{33}-2$，并集至多 $2^{32}-1$，高位装并集、低位装交集不会超过无符号 64 位上界。输入越界返回 1。合法并集为 0 必有交集为 0，故不会混淆。1,152 次策略组合与独立按位运算相符。交集与并集的净分之和等于 P、Q 的净分之和。

另行执行的[交付程序](transfer_io.py)先核对原数据和策略，再由只读廉价输入与参考库的路由进程发单。读取进程实际按偏移提供后缀，预测进程接收相应字节，全部完成后统一评分。8 个方案共 480,256 次 HIA 读取判断，每源每项与一次性计算相符。P 到交集的后缀字节从 83,784 降至 62,003，付费距离计算从 5,456,057 降至 4,114,685。取消的读取中 1,650 项改变预测，430 项纠正、692 项改错。未把缓存、路由、拟合、搜索、打包及进程启动的全部资源折算进价格。这里验证了实际读取路径，未测出产品加速。

## 同一预算能否选得更好

[事后对照](veto_budget.py)固定每个来源、排列、距离中 P 请求的 n 个位置和交集保留的 m 个。前缀已知后就能算出 m。每个对照都读 m 条，因而支付相同字节和相同数量的额外距离比较。没有付费后缀时的预测来自已存的前缀票数，买到时的预测来自 P 实际买到的行。可相加且没有跨行影响，所以任何子集均可回算。这个比较允许批内预知额度，在线服务不能直接假定知道该额度。

单项增益为 $x_i=16(\mathbf1_{买后正确}-\mathbf1_{买前正确})-1$。从 n 项中均匀无放回保留 m 项，净增益的期望为 $m\bar{x}$，方差为

$$
\frac{m(n-m)}{n-1}\left(\frac{\sum_i x_i^2}{n}-\bar{x}^{\,2}\right).
$$

这是由单项入选概率 $m/n$ 和两项同时入选概率 $m(m-1)/(n(n-1))$ 展开二阶矩得到的。全保留或全移除时方差为零。对每层独立抽样后加总。优先低票数的对照只在处于分界票数的层内随机。用分数做精确运算，另[穷举小样本](test_veto.py)核对一阶与二阶矩。以下离散度只来自随机选取，不能充当跨来源标准误。

| 同样购买 15,211 条 | 超过全不读的期望分 | 交集减该方案 | 随机选择标准差 |
|---|---:|---:|---:|
| 随机保留 | 15,580.09 | +4,392.91 | 451.38 |
| 优先读最高票数低的行 | 18,876.61 | +1,096.39 | 306.49 |
| 各票数层保留相同数量 | 17,335.89 | +2,637.11 | 384.52 |
| 再固定首邻一致性 | 18,758.31 | +1,214.69 | 303.63 |
| 再固定半径分侧 | 18,413.95 | +1,559.05 | 288.06 |
| 三项全固定 | 19,973.00 | 0 | 0 |

若固定票数层，按加入另外两项的两种顺序平均，首邻一致性解释 1,490.74 分，半径分侧解释 1,146.38 分。这个分解依赖此处所用的随机对照。188/384 个任务有部分保留，其余没有挑选同等数量的不同行的空间。相对低票优先，fastfood 单源落后 833.9 分，另外五源为正。需要继续验证对读取本身少有价值的来源能否及时停止。

## 多大改变会推翻结论

[固定动作重新计价](veto_sensitivity.py)时，交集相对 P 的差为 $5078c-4192$，相对全不读为 $35184-15211c$。两项同时严格为正需要 $2096/2539<c<35184/15211$。若成本更低，少答对的问题会盖过所省费用。该区间没有重训任何一个对照。

对每个原始行 i，记 $H_i(c)$ 为交集预测类别 c 的次数减 P 的次数。只允许改动 C 的真值，每次同时变更该行的 64 次测量。将标签从原值改为任一参考类别或保持，最大降幅为 $16[H_i(y_i)-\min_{c\in K\cup\{y_i\}}H_i(c)]$。各行决定互不影响，故总分最坏损失正好是降幅前 k 大之和。来源等权时先除以相应源的位置数。改变一条的最大降幅 544，两条达 928。最坏情况下使总分不再为正需要两条，来源均值需要三条，破坏五源胜出或最坏来源下限各只需一条。该分析衡量结论的脆弱性，不能据此判断是否存在错标。

## 复算

沿用[有限集](FINITE.md)和[同数据迁移](TRANSFER.md)的环境与固定版本。使用未存在的输出目录。

```sh
git -C "$work/Rdatasets" checkout "$rev" -- csv/modeldata/concrete.csv csv/modeldata/biomass.csv \
  csv/openintro/fastfood.csv csv/Stat2Data/GrinnellHouses.csv csv/openintro/mlbbat10.csv csv/Stat2Data/BirdNest.csv
(cd "$work/Hepta" && python3 -B -m hepta build --backend native --kind object \
  "$lab/paired_gate.hepta" -o "$work/paired_gate.o")
ld -shared -z noexecstack -o "$work/paired_gate.so" "$work/paired_gate.o"
python3 -B "$lab/veto.py" fit "$csv" "$replay" "$work/pool_credit.so" "$work/paired_gate.so" "$work/masks" > "$work/vlock"
cmp "$work/vlock" "$lab/veto_lock.json"
python3 -B "$lab/veto.py" test "$csv" "$replay" "$work/masks" "$lab/veto_lock.json" > "$work/vscore"
cmp "$work/vscore" "$lab/veto_results.json"
python3 -B "$lab/transfer_io.py" veto run "$csv" "$work/masks" "$replay" "$work/delivery_v" > "$work/vio"
cmp "$work/vio" "$lab/veto_io.json"
for name in veto_budget veto_sensitivity
do
  python3 -B "$lab/$name.py" "$work/delivery_v" > "$work/$name"
  cmp "$work/$name" "$lab/$name.json"
done
(cd "$lab" && python3 -B -m unittest test_veto)
```
