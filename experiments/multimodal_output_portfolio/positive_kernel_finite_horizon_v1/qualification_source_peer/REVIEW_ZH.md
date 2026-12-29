# 固定九案：独立源码及有理数推导审阅

**结论：所读冻结闭包中未发现确定阻断，可以交根决定是否执行唯一资格。** 本审完整读了三个 Python 源、协议、案例计划、来源清单、拟请求、静态记录及交接索引；只核文本和文件身份，未导入或调用 experiment/error_bounds，未运行九案或独立枚举。以下数值是手工代数推导，不能标成实际执行返回。

## 1. 来源与实际审阅边界

新 experiment.py 为 30,545 B / e25cd26bd20ead823944f92a7cf8772937a436d1a540ab939c3daf976c7e0a6c。error_bounds.py 与此前独审的 9,020 B / 1d965d15db96c24dd83726987305b9b2e0b78d440317fdc3bbb625aceeb92261 全字相等。run_once.py 与既有正核外层 5,007 B / c4c1832079c55ddf4dc4479b2252ee8517c3531b881a747e5dc97f0e067c2dbb 全字相等。

SOURCE_MANIFEST 为 f9535119aa6c2a5f74fe0ea17d96e516332373f5fcb1bc2151bf6fdc71f7a699；PROTOCOL 为 8e35c980c08ebdfdab0e30c1e7633a5db09b6b4eae6e6b13d25492cbf6ed6fb3。原候选仍保留 source-only 历史与外部前提未认证字段，本次九案不将它们追认为完整全域证明。

## 2. Q04：独立模型、27 策略与真值

reference_world 不调用候选传播函数。其明确定义的参考动作是

\[
T_a(v)=\lambda_a\{\max_{K\in\mathcal K_a}E_Kv+p_a\}-c_a,
\]

Stop 则直接返回冻结值。所有本案 kernel 均非负且精确归一；费用确实在 lambda 之后。该有限模型的内层 kernel max 直接求值，不是另一个尚未求解的策略问题。

真终端是 \((3/5,1/5)\)。逐动作代数为：

| 状态 | Stop | C1 | C2 | 最优值 |
|---|---:|---:|---:|---:|
| \(s_0\) | \(21/100\) | \(7/50\) | \(11/50\) | \(11/50\) |
| \(s_1\) | \(8/25\) | \(81/200\) | \(13/50\) | \(81/200\) |
| root，以真最优子值输入 | \(3/10\) | \(6/25\) | \(689/2000\) | \(689/2000\) |

例如 \(s_1\) 的 C1 为
\[
\frac34\left(\frac34\frac35+\frac14\frac15+\frac1{15}\right)-\frac1{50}
=\frac{81}{200};
\]
根 C2 的两个核期望最大者为 \(81/200\)，故
\[
\frac9{10}\frac{81}{200}-\frac1{50}=\frac{689}{2000}=0.3445.
\]

源码用 product(range(3), repeat=3) 枚举 root、\(s_0\)、\(s_1\) 三个决策状态的全部 \(3^3=27\) 个确定 Markov 动作组合。根 Stop 下的不同离轨子策略仍分别记录，不能把 27 解释为 27 个不同根收益或独立实验。由于各子状态动作可独立选取且参考动作逐坐标单调，真 Bellman 子值能同时实现，所以枚举最大值确等于上述 Bellman 根值。

Bellman 与枚举都独立于候选 error_bounds，但二者共享 true_action 这一参考公式；它们不是两个完全独立编写的算子实现。本审另外逐式核算上表，从而不把“枚举与 Bellman 相同”单独当成公式无误证明。

近似表由下一层冻结 critic 与逐动作固定 bias 构成，手算得到：

\[
\widehat Q_0=(57/200,13/50,11/40),
\]
\[
\widehat Q_{1,0}=(43/200,113/800,409/2000),\qquad
\widehat Q_{1,1}=(8/25,641/1600,57/200).
\]

故选择为 \((0,0,1)\)，根实际策略 Stop 值 \(3/10\)，真 regret 为
\[
\frac{689}{2000}-\frac3{10}=\frac{89}{2000}=0.0445.
\]
原 root 提出的 \(0.3445/0.3/0.0445\) 三数相符。这里没有新模型、实际任务质量或 B2 最优性结论。

## 3. Q04：误差包络的独立代数

各动作 operator error 恰为固定 bias 的绝对值；参考动作的全核敏感度包络是 \(\lambda_a\max_K E_K e\)。因此本案给候选的 epsilon 和 sensitivity 是从完整参考公式推出的，不是从候选输出反求。

终端误差为 \((1/50,3/100)\)，同表 residual 为
\[
d_0=83/200,\quad d_{1,0}=7/200,\quad d_{1,1}=81/1600,
\]
各选择缺陷均为零。逐项递推得到：

| 层/状态 | 最优值误差 \(E^*\) | 所选策略误差 \(E^\pi\) | direct regret 包络 |
|---|---:|---:|---:|
| \(s_0\) | \(7/100\) | \(1/25\) | \(1/25\) |
| \(s_1\) | \(5/64\) | \(31/400\) | \(87/1600\) |
| root | \(1617/3200\) | \(43/100\) | \(337/3200\) |

例如子状态最佳动作误差分别为 \(7/200\)、\(11/400\)，所选动作误差分别为 \(1/200\)、\(43/1600\)。根最佳误差为
\[
\max\left\{\frac3{200},\
\frac3{100}+\frac45\frac{7/100+5/64}{2},\
\frac1{50}+\frac9{10}\frac5{64}\right\}
=\frac{289}{3200}.
\]
根所选 Stop 误差为 \(3/200\)，于是 direct 为 \(337/3200\)，不含 \(2d_0\)。

统一量是
\[
r=(83/200,81/1600),\quad\epsilon=(3/100,1/50),\quad
\lambda=(9/10,3/4),\quad e=3/100.
\]
因此 symmetric 为 \(8461/8000\)，减去 \(2r_0=83/100\) 后 direct 为 \(1821/8000\)。这些数均与固定断言一致。

## 4. 其余案例的关键条件

- **Q01：** 无决策时，真 policy regret 为零。terminal value error 仍保留 \(2/5,3/7\)，symmetric 的 \(4/5,6/7\) 只是松包络，不被误称真 regret。
- **Q02：** pre-root 四项和 \(1/10+1/20+1/25+1/100=1/5\)。lambda 为 \(1/2\)，后置 fee 误差 \(3/100\) 不缩减，总误差 \(13/100\)。
- **Q03：** 真动作值 \((1/5,0)\)，同一近似表 \((1/10,1/10)\) 平局选择第二动作，精确 regret \(1/5=2\epsilon\)。critic \(71/10\) 使 \(d=7\)，但 direct 仍为 \(1/5\)，symmetric 为 \(71/5\)。本案允许近似平局选第二，不受 Q04 的较小索引规则约束。
- **Q05：** 仅 root critic 从 \(7/10\) 加 100；该固定点原 critic 已高于表最大值，所以 residual 确实增加 100。动作表、选择、全部未来状态和参考世界不变；两类 value 包络各增 100，symmetric 增 200，direct 不变。代码复用 Q04，不第二次枚举。
- **Q06：** \(r_0=9\) 在 direct 中消去，但两层 sensitivity 为 \(1/2\)，未来 \(r_1\) 的贡献仍为 \(2(1/2)r_1=r_1\)。故 \(1/10\to3/10\)，未错误删除未来 residual。
- **Q07：** 唯一 Stop 的 sensitivity=0、kernels 为空。未来 terminal error 1000 仍在返回中，却不传回当前层；direct 包络 \(2/100=1/50\)，symmetric \(2(2+1/100)=201/50\)。唯一动作的实际 regret 为零，\(1/50\) 是允许保守的误差界，不是实际损失。
- **Q08：** 六入口按实际类型门分别触发 float TypeError、未归一 kernel、Stop 非零 sensitivity、kernel 维度、uniform 长度及 lambda>1 的 ValueError。异常 type/message/traceback 先保存；未知异常不能被计为指定预期拒绝。
- **Q09：** Fraction 保留规范分子/分母字符串；tuple/list 经 JSON 同为 list 的信息损失明确保留。恢复依赖事先保存的外部 layout，不能声称裸 JSON 自带原 tuple 类型。大整数比例的分母为分子两倍加一，故既约形式与冻结断言相符。

## 5. 调用、保存和外层接线

静态逐入口计数是 22 尝试：action_error 2、backward 8、same_table_defects 5、uniform_bounds 6、project_exact 1；预期 16 返回、6 指定异常。dataclass 构造、参考运算与记录未冒充这些 API 的独立实验。九案例各只调用一次，Q04 一次 27 策略枚举。

每个候选调用的 REQUEST 先写；完整 RETURN 或异常在返回给调用方前写。每案 INPUT 先写、完整案 RETURN 在 CHECKS 前写；Q04 完整参考与 Q09 fixture/layout 另先写。第一次非预期失败进入 FAILED_PREFIX 后停止，不调整输入或重试。这是关闭文件后的保全顺序，不是逐调用 fsync 的掉电耐久承诺。

成功路径静态文件计数：44 个逐调用文件＋27 个案例文件＋2 个辅助原件＋ADMITTED_PROTOCOL、COUNTS、FINAL_COUNT_CHECKS、CHECKS、RESULT 共 78 个返回文件；再加 6 个外层控制和 protocol/MF/3 源，得到 89 个归档成员。此处只确认计数公式，不填写尚不存在的实际归档身份。

外层沿用唯一 create-only actual_v1；child wall 60 s，CPU soft/hard 为 60/61 s，地址空间 256 MiB、每文件 8 MiB。原始两流、源前后、协议/MF 与结果在归档前保存；归档随后逐成员原字/CRC 核对。STATUS 的 passed 在归档之前写，所以完整成功必须合并外层 exit 0、完整 ARCHIVE_REPORT/整 ZIP 与源前后验，不能只读取 STATUS.passed。

本审不启动 qualification；未改 frozen source、协议或原 source-only 历史。当前 B2 使用 action CE，其费用/策略语义不能仅凭这套有限 outer-max 资格改写。
