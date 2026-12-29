# 量化谱、矩界和策略残差

对 31d260c8bfb49391f11be8cf73d928e331c7e391 的 7 个新增提交核验净变更的 57 个 Git 对象，694,070 字节。另复核运行时所需的 3 个旧文件。使用独立 CPU 在无训练条件下重跑以下三组检查。

|项目|检查|结论|
|---|---|---|
|151 个正权重|195 项，另用精确分数从排序阈值重算|Q48 质量精确，最小值 7,658,771 个单位，最大累积绝对值恰达 2 的 112 次方|
|单侧矩界|380 个边界条件和 100 个无效组合|特定估计矩形用单位系数会低估误差，反例误差 5.312e−6 正确界 5.333e−6|
|连续策略|48 个独立求根、960 个坐标差分、144 个线性规划和 192 个量化策略|最大坐标梯度误差 1.486e−10 以内|

另对上游已封存的策略重新核算分数，未重复训练。检查评分前后全部 18 组数组一致，排除已知回归点。4 种子各 36 个内部持出配置中，113 次原始残差超过 0.005，原始模型未过门。触发精修后这些组合的最大观测残差降至 7.7751e−7，其余 31 次未改变动作，最大值为 0.004978。根据保存值逐项重算整数策略与各自 oracle 的差距后，K12 的平均差距从 0.0192992 降到 0.00055128，K24 从 0.0177303 降到 0.00021171。精修使用另一个数值求解步骤，原始模型不能领取这部分改进。配置已公开，后续须按已见处理。尚不能外推到真实用户效用、自然多模态或三档规模。

## 重放

M15 指向上述主仓提交的检出，OUT 必须是新目录的绝对路径。从本研究分支根目录运行。

```bash
set -e
mkdir -p "$OUT"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
(
  cd "$M15"
  python -B tools/hcsn/positive_weight_q48_20261229/qualify.py --output "$OUT/q48_a.json"
  python -B -m experiments.multimodal_output_portfolio.one_sided_moment_bounds_20261229.qualify --output-dir "$OUT/one_a"
  python -B -m experiments.multimodal_output_portfolio.residual_controller_20261229.qualify --output-dir "$OUT/res_a"
)
python -B -m tools.hcsn.main_delta15_20261229.check "$M15" "$OUT"
```
