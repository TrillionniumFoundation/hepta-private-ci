# 原 NDU / proper-risk 训练 v2：完整原人口已执行

原 canonical study `ndu-rr-constrained-training-b388-ai395-v2` 已在 HeptaRuntime AI395 完成全部 101 个登记 job，native job `1a25b667fad-e37d-23846` 终态 succeeded、退出码 0、无 stderr、未超时。`EXECUTION.json` 同时记录 `complete=true` 和 `scientific_complete=true`。实际墙钟为 1544.813 秒。

## 原身份与执行保护

本轮没有寻找并伪称恢复未知 native key。开始前只读确认原目录没有科学 effect，然后使用明确的首次平台 launch key，执行原已封 `ENTRY.py`。原包装先用 exclusive create、flush 与 fsync 写 `PLATFORM_ONCE_CLAIM.json`，在任何神经计算前拒绝第二次科学执行。原 source manifest 为 `a5a917d63b7584baa67efe8678b8316f2bdf4d7da1496201220f9d80fdaeae5f`，ENTRY 为 `c0342b2c7ec7105ecdbdc437d881f82e2f9420cbcb71c04fa199700beecc3eaa`。

原研究严格绑定 AI395 的 Python 3.14.4、Torch 2.13.0+rocm10.0.0、NumPy 2.5.2、Pillow 12.3.0，CPU float64。平台限制为 2 CPU、12 GiB、nice 10、14400 秒；每个 worker 单线程。它继续使用原 numerical-v5，与本轮另行 Kaggle 执行的 common-primal 新 profile 分开。

先实际通过 weights_only=True 的零更新第二实例 model/55 块 Adam/dual 恢复，再通过原 PREFLIGHT。原 v1 因 checkpoint metadata 序列化失败而留下的两个 15 更新前缀，已逐个核对完整原梯度、裁剪梯度、model/Adam/dual 与标量逐位重演；两份原 parity 回执均保留。原失败仍是失败，本次 960 更新中包含这 30 次重演，不能把它们算作新的独立样本。

## 完整执行与选择

原 4 个训练 arm × 2 个种子 × 120 更新全部完成，共 64 个 TRAIN 块。八个训练端点及祖先在 FIT 前完整冻结，随后全部 18 个 FIT 块完成；预登记选择冻结之后再执行全部 18 个 CONFIRMATION 块。包括 PREFLIGHT，101 个 job 全部 complete，本次登记执行中失败 job 为 0。完整原分析保留九端点及 64 个预登记名义配对比较，没有删掉不利指标或种子。

FIT 八个训练候选都未达到预登记 risk cap 0.65。原 fallback 因而只提出 FIT 风险最低的 `cv_fixed_risk-seed202612091801`，没有宣称可行或采用。其独立确认均值为 inverse-NDU J=0.6631891000、joint risk=0.6277147318；祖先为 J=0.6719853901、joint risk=0.6648994582。这些是固定已知数据上的描述性均值；完整名义区间及全部候选在 `RESULTS.json`，没有执行 joint NDU-risk sequential gate，也没有部署候选。确认集结果没有用于替换原 FIT 提案。

## 实际成本和证据

实际原计数为 960 optimizer steps、975 autograd、9252 candidate roots、12 原完整参考、2325 encode、31329 shared-core、11056 decoder/emission/delivery、44224 媒体文件、1884490 tariff credits。

`ORIGINAL_COST_READBACK.json` 是单独的只读复核：逐个核对 101 个原 RESULT 文件的 SHA，再按 27 个阶段/端点组聚合原计数，与最终原 analysis 及 EXECUTION 完全一致。没有新神经计算、随机样本或更新。分组 elapsed 是可能重叠的 job 墙钟之和，不能当 CPU 秒；没有测量货币或能耗。

本目录保存原封源 archive、ENTRY、平台登记/claim、全部终态/冻结/选择/完整 analysis JSON，以及 `ALL_ENDPOINTS_AND_BOOTSTRAP.npz` 的原字节。该 NPZ 为 197455 字节，SHA-256 为 `3695e15d96cc1e646d22446fd66a991e4d720c1f3745422f553b037d40b4efa6`，包含全部九端点与原 bootstrap 索引，允许独立数值复算。

102 个原 raw archive 和未归档原目录仍私有保存在原 AI395 task。`OUTPUT_ARCHIVES.json` 给出每包完整 SHA、大小、原成员数，所有包都不超过 1 GiB。私有模型权重及大规模原梯度没有复制到本仓库。`DELIVERY_SUMMARY.json` 汇总本地小件哈希与远端原档总量。源 archive 本身不代替原私有祖先、输入、资格与数值依赖，重现必须重新核对完整原依赖身份。

本次闭合的是原 960 更新/101 job 的执行与完整结果保全缺口；它不证明 NDU 总体梯度无偏、自然多模态泛化、动态 STOP 最优策略或全局最优输出组合。两枚训练种子也不足以估计一般重新训练不确定性。
