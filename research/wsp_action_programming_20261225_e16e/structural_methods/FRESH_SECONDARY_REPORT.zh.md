# Fresh512 次级经验 Bernstein 分析：实际结果

主实验 `completed=true` 后，只读其保存的 512 个完整 PMF 记录中的 mean/calls 汇总，完成一次次级分析。它保留同一 12 候选、2 laws、2 baselines、2 指标的 96 项比较；没有 redraw、候选重选、参数变更、Actor/teacher 调用、PMF 重算或 bootstrap 重跑。

## 主要结论

**96/96 个下界都严格紧于原 Hoeffding 下界，但没有新增正下界比较。**

| 指标及正方向 | 比较数 | 原 Hoeffding 正下界 | 次级 Bernstein 正下界 | 严格变紧 | 最佳次级下界 |
|---|---:|---:|---:|---:|---:|
| mean：候选 payoff 更高 | 48 | 0 | 0 | 48 | −0.2994654838230236 |
| calls：候选调用更少 | 48 | 8 | 8 | 48 | +0.5360019298378239 |
| 合计 | 96 | 8 | 8 | 96 | 不混合不同量纲 |

mean 的次级半径为 0.3152356583 至 0.3365570686，原半径约 0.7071067812；calls 的次级半径为 0.4985299079 至 0.9460382342，原半径约 1.0606601718。所有严格变紧判断都比较精确的新下界与原下界的保守上包络，不靠显示小数。

## 八项正下界全部来自既有原始 root endpoints

下表下界单位为每个世界的期望调用减少量。它们不是 ray 方案的阳性结果，也不是新增检出；原 Hoeffding 已经给出这八项正下界。

| law | baseline | 固定候选 label | 样本平均减少 | 次级同时下界 | 原 Hoeffding 下界约值 |
|---|---|---|---:|---:|---:|
| learned | e6 | root_adam__endpoint | 1.2241442311 | 0.3199716669 | 0.1634840593 |
| learned | e6 | root_direct__endpoint | 1.1690819103 | 0.2349651533 | 0.1084217386 |
| learned | zero159 | root_adam__endpoint | 1.4011254952 | 0.5352157852 | 0.3404653234 |
| learned | zero159 | root_direct__endpoint | 1.3460631745 | 0.4467807787 | 0.2854030027 |
| independent | e6 | root_adam__endpoint | 1.2249806800 | 0.3208230644 | 0.1643205082 |
| independent | e6 | root_direct__endpoint | 1.1698626078 | 0.2357732802 | 0.1092024361 |
| independent | zero159 | root_adam__endpoint | 1.4019221481 | 0.5360019298 | 0.3412619763 |
| independent | zero159 | root_direct__endpoint | 1.3468040759 | 0.4475327144 | 0.2861439041 |

因此，本次有效但更紧的界仍不能支持任何 fixed candidate 的正总体 mean 改善，也没有为任何 ray 候选新增总体 calls 改善证据。已有 calls 阳性只支持该指标的方向，不支持总体 CVaR、J/NDU 或四预算共同通过。

## 定理与数值有效性

依据 [Maurer–Pontil 2009 原文](https://arxiv.org/pdf/0907.3740) 第 4 页 Theorem 11，独立非同分布的世界可以直接 pooled 分析。本次目标为固定历史条件下 256 IID 与 256 OOD 所对应的等权混合均值，使用保留域间差异的 pooled 样本方差。family=96、alpha=1/20、每项 delta=1/1920，因此使用 log(3840) 的精确保守上界 83/10。范围宽度 8/12 来自预声明的生成器支持界。

代码用精确配对差值、向下的 80-bit dyadic 均值、向上的方差和平方根。指数正项级数验证和三个负值/端点/常数小例子均在同一次运行通过。完整证明及舍入条件见 `FRESH_SECONDARY_DERIVATION.zh.md`；不是把同分布定理错误用于分层样本。

## 运行与身份

唯一一次数据分析执行成功，消耗 **0.600731857 CPU 秒**；设置软/硬 CPU 限制 18/19 秒。三项小规模算术验证包含在上述时间内。主实验 CPU 为 366.36901831399996 秒；次级代码没有重新执行主实验。

读取并校验 512 个 PMF 文件的完整 bytes/SHA256 pins，检查世界名称、stratum、label 集合与冻结 manifests 对齐。分析开始与结束重新核对所用 run receipts；原 `STATISTICS_RESULT.json` 保持 SHA256 `289ce6fed1b5d4841a77cdde5e27d4a5bd0401bc8769b56016d647b7b6e7d04e`。这不重新证明旧 Actor 或 PMF 生成器的正确性，其责任仍由已完成主实验及前置审阅承担。

`fresh_secondary_bounds.py` 共 248 行，16350 bytes，SHA256 `ae2a550199d8f863b8d1edd3975c6600276f144de9d5d943f7d97ae3d027a1aa`。它只有 Python 标准库依赖，不导入主实验代码，不硬编码工作区或数据目录。通过 `--run` 接受既有完成目录，向 stdout 输出聚合 JSON，自身不创建或修改文件。

```sh
python3 -B fresh_secondary_bounds.py --run "$FRESH_RUN_DIR"
```

`FRESH_SECONDARY_RESULT.json` 保留唯一一次执行的完整 stdout，包括全部 96 项精确聚合下界与输入身份。不含 per-world 数值、参数数组、私有 checkpoint、行情或设备路径。该分析明确标记为 secondary；原 Hoeffding 仍是预注册结果，没有将两套 95% family 界合并声称共同 95% 覆盖。
