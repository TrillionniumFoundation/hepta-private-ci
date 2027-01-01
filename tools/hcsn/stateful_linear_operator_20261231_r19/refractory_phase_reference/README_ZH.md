# 不应期 phase 替代的研究补件

**规范决定：保留 R19 的确定性物理年龄。** 本目录只为已有 finite-phase 模型补充误差语义、明确反例和独立数值参照，不提供新的活跃生产传播入口。

## 已闭合内容

`THEORY_ZH.md` 给出固定有限活动生成元、确定不应期 h 与 m 个 Erlang phases 的完整证明：对 f∈Dom(A²)，有限时弱误差≤hT||A²f||∞/(2m)；非网格年龄的正线性投影另加h²||A²f||∞/(8m²)。连续 R18 扩散的推广明确附加 Dynkin/正则性条件；活动空间离散未包含在此界内。

同时证明：出口时间的总变差对任何有限m均为1；从年龄0在T=h观察活动指示时，误差下界趋于1/2。故正性、质量守恒、相同平均不应期及有限面板通过，都不能证明 phase 模型等同确定年龄模型。参数切换的界需要核对真实未来读出的域，不能仅保留旧读出常数。

## 实际结果

预先保存的 `PROTOCOL.json` 与源码在运行前后哈希一致。`RESULTS.json` 保留540个平滑查询、108次全概率传播、12个独立Poisson环参照、18个释放反例、20项拒绝及零活动率控制，全部通过规定门。

| 指标 | 实测 |
|---|---:|
| 最大概率质量误差 | 3.597122599785507e−14 |
| 最小概率 | 0 |
| 独立环参照最大误差 | 2.220446049250313e−16 |
| m=8最大平滑误差 | 0.3026129535982527 |
| m=256最大平滑误差 | 0.021272710189540023 |
| 本地CPU / wall | 3.357316934 / 3.012795400秒 |

没有将m=256的误差称为高精度，也没有clip或重归一化候选概率。数值资格是F64和80位点值，不是区间舍入证明、云端运行、HIA或应用收益。

```bash
python -B qualify.py --protocol PROTOCOL.json --output /tmp/phase-results-new.json
```

输出路径必须不存在。依赖 NumPy、SciPy、mpmath；实际版本记录在结果中。

## R19 独立审查

[历史 R19 审阅](../independent_review/R19_REVIEW_ZH.md)和[原始发现](../independent_review/R19_TARGETED_REVIEW_RESULTS.json) 记录原候选的两项可复现问题：近退出年龄舍入到非法h使总质量变0；subnormal扩散下CDF接受0.0916绝对误差。未修改root源码。修复后可用独立脚本重新定点核对，允许明确拒绝未支持输入：

```bash
python -B ../independent_review/reproduce_r19_review.py --source /path/to/transient_reference.py --output /tmp/r19-review-new.json
```

`SOURCE_MANIFEST.json` 记录本补件文件身份与固定基线来源；原始结果不因后续修复改写。

该历史审查绑定 v3 候选；当前 R19 的修复及资格见[当前传播参考](../TRANSIENT_REFERENCE_ZH.md)。本目录的数学证明、候选、协议和原结果保持已执行字节，导航说明与发布清单为整合时生成。
