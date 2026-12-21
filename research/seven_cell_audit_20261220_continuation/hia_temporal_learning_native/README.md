# HIA 原生 temporal backward 最小切片

## 本轮完成的工作

既有 `hia_temporal_learning` 只在 Python 中验证连续 backward-Euler Jacobian。
本目录新增实际 HIA Core VJP：读取现有 Q24 forward 保存的状态和 Q16 后继
adjoint，计算状态 pullback 及 lambda、omega、两维外生 drive 的梯度贡献。
生成的 `temporal_be_vjp_q16.hepta` 已经由固定 B3 编译、链接并执行。

研究基线是 `83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a`；编译器固定为
`ef784f65c50bcc3c72ffffbb715caadcf0f96b44`，B3 身份和全部源文件散列保存在
构建回执中。`CONTRACT.md` 定义 ABI、全范围整数上界、舍入方向、连续模型
导数语义，以及先于测试结果登记的误差界。

## 已执行结果

| 验收项 | 原始执行结果 |
|---|---|
| HIA backward / forward 构建 | 两者 PASS；首次约 2.427 / 1.535 秒；ABI 修正后 backward 重建约 0.475 秒 |
| 原生 VJP 调用 | 402 次；其中 363 次成功、39 次输入拒绝 |
| 数值行 | 1,431 行，6 个输出逐项与独立 Fraction oracle 位精确一致 |
| 参数、状态与 shape 边界 | T/L/O 端点、半整数正负舍入、零 dt、球面坐标、N=512、排列独立性通过 |
| 无部分写入 | 39 次拒绝均保留完整输入、输出、workspace 和相邻 canary；包含非法末行 |
| 独立 dense-solve 中心差分 | 48 组、288 个标量方向；理想公式最大偏差 1.279e-10，原生最大偏差 2.507e-5 |
| 原生轨迹组合 | 64 次原生 forward；两条 32 步轨迹分别用恒定和不规则时钟，原生 reverse 递归误差界通过 |
| 固定编译器工作树 | 构建与执行后仍干净 |

在已量化输入处，相对连续平滑模型的局部最大绝对误差为：

| 输出 | 实测最大误差 | 全域保守界 |
|---|---:|---:|
| beta_x、beta_y | 各 7.62939453125e-6 | 0.5 / 2^16 |
| g_lambda | 1.2833709778907874e-4 | 小于 12 / 2^16 |
| g_omega | 1.144352754636202e-4 | 小于 12 / 2^16 |
| g_vx | 1.7546413931270032e-5 | 1.5 / 2^16 |
| g_vy | 2.1660046687098126e-5 | 1.5 / 2^16 |

`evidence_v2/check/RESULT.json` 是最终机器验收结果。原始 before/after bytes、
数值样本、轨迹及构建回执均已保存；`MANIFEST.json` 固定各项身份。
`EXECUTION_CAPSULE.tar.gz` 另包含完整执行目录、真实 object/shared library、
编译器请求及响应和冻结源码。ABI 计时只测函数调用，不构成端到端性能结论。

独立审阅用 Fraction 高斯消元重算了 v1 的全部 1,431 行和 39 次拒绝，确认
数值及边界结果；同时指出 wrapper 继承的 `ctypes.c_uint64` 比 HIA 的 u32
返回合约宽。本轮已修为 `ctypes.c_uint32`，重新构建并完整执行同一固定验收。
v2 的 HIA 源码、原生 library、样本和轨迹输出均与 v1 相同；v1 原始证据保留，
当前源文件身份以 v2 为准。复用了未经修改的首次 forward build。

## 可复现命令

从仓库根目录执行，三个输出路径均须不存在且位于源码目录之外；`COMPILER`
须是上述固定 SHA 的干净 checkout，`B3` 须匹配构建器检查的散列和长度。

```sh
python -B research/seven_cell_audit_20261220_continuation/hia_temporal/build.py --compiler-root "$COMPILER" --bootstrap "$B3" --output "$RUN/forward-build"
python -B research/seven_cell_audit_20261220_continuation/hia_temporal_learning_native/build.py --compiler-root "$COMPILER" --bootstrap "$B3" --output "$RUN/backward-build"
python -B research/seven_cell_audit_20261220_continuation/hia_temporal_learning_native/verify_native.py --build "$RUN/backward-build" --forward-build "$RUN/forward-build" --output "$RUN/check"
```

## 关闭范围与下一步

本轮关闭的是“已有连续 Jacobian 尚未成为可编译执行的 HIA backward 原语”这一
数值工程缺口。它没有产生参数更新、在线 eligibility trace 或系统级任务收益。
这里的梯度属于连续平滑模型在保存的量化状态处的导数；量化离散映射本身的
精确导数不是本合约。轨迹检查采用相同保存状态的 smooth shadow，且仅含终点 loss。

下一切片应复用研究分支已存在的 learner、训练 admission 与 durable owner：
在固定训练窗口内接入这个 VJP，另外给共享参数梯度累加器、约束更新与 artifact
定义整数范围；把真实 future-window loss、来源隔离、retention 与 rollback 作为
adoption 前证据。随后才扩展状态依赖 drive 的额外链式项、逐步 loss 和前向
eligibility 递推。该数值切片本身不改变主分支部署状态，也不能证明七类细胞
已经组成会持续自我改进的系统。
