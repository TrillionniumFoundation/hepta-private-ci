# Renewal Laplace v2：消去误差修正的预冻结验证协议

保留 renewal_reference.py v1、原协议、原 324 格 / 9 Laplace / 16×50000 计数见证和全部结果。
新增 renewal_reference_v2.py，只改变 Laplace exponent 的浮点计算分支；数学习题、模型参数、
原训练 forward、count law、first passage 和积分合同不变。Python 3 文件同时去掉不需要的
future annotations 导入；它不改变数值。

## 已识别的缺陷与修正

对 s>0，理论指数
\[
a=(\mu-\sqrt{\mu^2+2\sigma^2s})/\sigma^2
  =-2s/(\mu+\sqrt{\mu^2+2\sigma^2s})
\]
代数等价。v1 对所有符号使用右式。负 μ 且 s 很小时，其分母消去；
(v,μ,σ,b,s)=(0,-1,1,1,1e-20) 在 F64 中会除零，真实 Laplace 变换有限。

v2 固定采用：

- μ≥0：右式，避免左式的正数消去；
- μ<0：左式，分子是同号相加，不发生 μ+root 的消去。

其余公式仍是 exp(a(b-v)) / [s * (-expm1(ab))]。
这是数值错误修正，不是 renewal 数学更新，也不是新神经动力学模型。
仍不声称对任意极端有限浮点输入建立范围或外向舍入证书。

v1 reference blob f86da7fdcb20d38844240b1882a36d458a77c72d。
v2 reference blob 3dda28a95ec25d3a144a0fac9ca21b645e41ea56。
原 verifier blob fdc7c6012e1102e54549b8a02eed686db57a4b5f。
新增 deterministic regression blob bc8357368c5a23898af9cbeb87b0921a8be8be19；
其原 324 格与 9 Laplace 的代码区段逐字与原 verifier 一致，只显式导入 v2，
修改新报告 schema、停用未受改动的 Monte Carlo 重采样和相应计数期望。
不把原 800000 计数结果冒称 v2 新样本。

## 预定高精度边界见证

90 位 Decimal 精度，直接用左式与其完整变换计算参考值。
所有输入通过 Decimal.from_float 保留被测 F64 的精确输入值；
不是拿十进制理想参数偷换实际二进制参数。

包括上述 1 个明确除零反例，以及固定 Cartesian 56 格：

- v=.2，b=1；
- μ∈{-3,-1,-1e-8,0,1e-8,1,3}；
- σ∈{.35,1}；
- s∈{1e-30,1e-20,1e-12,1e-6}。

共 57 格，全部保留 v1 数值或异常、v2 数值、90 位参考和相对误差。
v2 必须为有限正值，与高精度参考的相对误差 ≤5e-14。
μ≥0 时 v2 与 v1 F64 返回值要求精确一致。
明确反例必须保留 v1 的 ZeroDivisionError，不能捕获后当成 v1 通过。
其它 v1 误差或异常只描述，不要求有多少失败，也不筛选新样本。

## 原确定性网格回归

完整使用原 324 格：μ{-1,0,1,3}、σ{.35,.7,1.2}、b{.5,1,2}、
v/b{-.5,0,.5}、t{.1,.5,2}；first-passage density、count mean、吸收终值一阶矩、
count-reward CE eta{0,1,4} 的积分路线、误差门和尾界检查全部保持。
完整 9 Laplace 积分仍是 μ{-1,0,1}、discount{.25,1,3}、v=.2、σ=.7、b=1，
原积分容差及完成门不变。零时间、无效输入、同均值不足以闭合的反例保持。

新增 verifier 通过直接导入 v2 执行这些回归，不改原 verifier 或 monkeypatch 原模块。
高精度边界见证和原确定性网格都通过才算本次 complete。
保留所有异常、失败、部分结果与旧版本；未知任务终态不改 key 重提。

## 执行与范围

所有新源和本协议先存 Git blob，再执行。使用已有 CPU venv，单线程，不装新依赖、
不用 GPU、不读取模型或新评价数据。总科学限120秒，持久任务150秒，CPU quota100%，
memory max1GiB。报告 wall/CPU/RSS、输入源 SHA、全部 57 行及原 324/9 行。
该批只修正有证据的数值边界，不声称训练、质量、参数优化或适应性 Hepta 闭合。
