# Laplace v2：负漂移和极小 discount 的消去误差闭合

## 发现、修正与实证

独立审查发现：v1 的 renewal Laplace 公式代数正确，但对负漂移一律使用有理化形式，
会在极小 discount 下把分母算成零。新 v2 保留 v1 源码、协议和原证据，
仅按漂移符号选择稳定表达，不修改 Hepta 模型、训练 forward 或 renewal law。

唯一实际任务 `1a276147721-10ced-1aca5` 已确认 succeeded / exit 0，输出完整且持久。
科学执行 **0.49001725 秒**，没有新模型调用、训练步骤或 Monte Carlo 路径。
**57 / 57** 个 90 位 Decimal 边界对照通过，最大相对误差
**6.02297613e-15**，预定门为 5e-14。
原 324 格密度 / CE 检查和 9 个 Laplace 积分回归均通过，无 warning。

同一批固定输入中，v1 保留 **9 次异常**、**12 次有限值相对超差**。
这些次数没有用于选择新网格或调整门。非负漂移的 32 格中，v1/v2 F64 返回值精确相同。

## 为什么代数等价仍会失败

设 b>0、v<b、sigma>0、s>0，
\[
\varphi_x(s)=\exp(a x),\qquad
a=\frac{\mu-\sqrt{\mu^2+2\sigma^2s}}{\sigma^2}
  =\frac{-2s}{\mu+\sqrt{\mu^2+2\sigma^2s}}.
\]
冻结系数 reset 模型的计数均值 Laplace 变换是
\[
L(s)=\frac{\varphi_{b-v}(s)}
{s(1-\varphi_b(s))}.
\]
原表达已经用 expm1 稳定计算分母，但指数 a 的有理化必须按符号使用。

mu>=0 时，直接计算 mu-root 会减去两个接近的正数；右侧分母 mu+root 同号相加。
mu<0 时，右侧 mu+root 会减去接近的绝对值；左侧 mu-root 则是两个负贡献相加。
因此 v2 在 mu>=0 使用右式，mu<0 使用左式。数学上的 a 与 L 都未改变。

预先声明的反例为
\[
(v,\mu,\sigma,b,s)=(0,-1,1,1,10^{-20}).
\]
F64 中 sqrt(1+2e-20) 舍入为 1，旧分母 -1+1 为零，真实执行捕获
`ZeroDivisionError: division by zero`。
v2 返回约 **1.5651764274966567e19**；
对应实际二进制输入的 90 位参考开头为
**15651764274966566040.075113383092398773...**，
本例相对误差为 **5.57077701e-17**。

这不是宣称所有极端有限浮点输入都已获得范围或外向舍入证书：
root 的平方、sigma²s 的极端溢出 / 下溢仍属于另外的数值范围问题。
本次修正针对已定位、可重现的消去缺陷。

## 预冻结验证范围

高精度使用 Decimal 的 90 位上下文。
输入通过 Decimal.from_float 保留被测 F64 的精确值，避免用理想十进制参数替换实际输入。
除上述反例，另有固定 Cartesian 56 格：

- v=.2、b=1；
- mu∈{-3,-1,-1e-8,0,1e-8,1,3}；
- sigma∈{.35,1}；
- s∈{1e-30,1e-20,1e-12,1e-6}。

每格保留原版值或异常、新版值、90 位参考、相对误差及非负分支是否原样保持。
高精度参考直接计算左式和完整变换，没有复用 F64 的符号分支。
这一算术对照再由原九个独立时间积分补充，不能仅靠两个等价实现互相印证。

新确定性 verifier 显式导入 v2；原 324 格及 9 个 Laplace 积分代码区段逐字保持，
区段 SHA256 为 `4521a26691a8bb6fe3af5c9c59525f8f52dc13ecc887cb24263038016c1cd11c`。
原误差门和积分限制没有调整。未受修改的 16×50000 计数采样没有重做，
其旧见证继续按 v1 身份保留；新报告 sampling_cases=0。

| 回归项 | 规模 | 最大绝对误差 |
|---|---:|---:|
| First-passage CDF 与密度积分 | 324 几何配置 | 7.77156e-16 |
| E[N] 与独立密度尾和 | 同上 | 3.59712e-14 |
| Laplace 变换与时间积分 | 9 | 4.97380e-14 |
| 高精度边界相对误差 | 57 | 6.02298e-15 |

原 count-reward CE eta{0,1,4}、吸收密度零阶 / 一阶矩、解析尾界、
零时间与六项无效输入门也完整保留。独立积分记录 444,507 次密度、
134,760 次 killed-density、1,905 次 Laplace integrand 调用。
峰值 RSS 76,955,648 B；CPU 累计 0.673803 秒。
均值闭合反例仍为 .3173105078629141 对 .3753447399948449，
此项不因数值修正而消失。

## 版本、执行入口与原证据

源码在科学执行前冻结并通过实际 compile。
v1 原源码 blob `f86da7fdcb20d38844240b1882a36d458a77c72d`，
SHA256 `662be979fdec1eebaef3817ea63d7ba04452bc678d648f31e0adc9e179f2d7f1`，未修改。
新增 v2 同时移除不需要的 Python future annotations 导入，不影响数值。

| 新文件 | 字节 | SHA256 | Git blob |
|---|---:|---|---|
| renewal_reference_v2.py | 9629 | 5a491cf08d27121783e9f45fb829829eab802e58bc979468f7dbc602a59f8b3b | 3dda28a95ec25d3a144a0fac9ca21b645e41ea56 |
| verify_renewal_v2_regression.py | 10526 | 7d55d62412b16640751234f8c93f5091c4dd10eef83fb4101c4a3c9a40e91f51 | bc8357368c5a23898af9cbeb87b0921a8be8be19 |
| verify_laplace_boundary_v2.py | 7450 | 1d5a9d199f73a3961ad798febcf300bb560648fdc928cd6ff200c3a153cd0ec0 | 221f2a98d08a412d71880b904a424ffdd1b46aa6 |
| LAPLACE_V2_PROTOCOL.md | 3661 | b2fc2287785aec67906a0b79e583062b88d41d3ec09d687ca264e7b358bac350 | a0ad54d973882a9b843ccd97b2db0de5795a642c |

复核入口为 verify_laplace_boundary_v2.py。在隔离执行目录放入上表四件及原
renewal_reference.py。另将已发表 verify_renewal.py 原字节复制为
verify_renewal_v1.py，仅供新入口比对旧确定性代码区段；
该 staging alias 的 Git blob 必须仍为
`fdc7c6012e1102e54549b8a02eed686db57a4b5f`。
它不是修改旧 verifier，也不是将旧模块 monkeypatch 为 v2。
完整 staging 映射、源码 SHA、资源上限与实际 job 身份见
laplace_v2_runtime_receipt.json。

实际 summary.json 为 3,563 B，
SHA256 `dd8e60bd498f577c022d3a218f933842749f6f32168954ff43ec827b07831872`。
原输出 manifest 为 1,417 B，
SHA256 `b25fd48a0c8ff598be3ed75b7ee9311ff51c36a1b8e2dc2bf34385dea7b46d2e`，
绑定全部 57 行、原 324/9 回归、部分检查点和最终摘要。
partial 文件是同一任务的持久检查点，不是额外实验。

此次运行只修正一个浮点缺陷。它没有将神经元均值递推变成完整概率过程，
没有证明适应性或跨步分布闭合，也没有产生模型质量提升证据。
