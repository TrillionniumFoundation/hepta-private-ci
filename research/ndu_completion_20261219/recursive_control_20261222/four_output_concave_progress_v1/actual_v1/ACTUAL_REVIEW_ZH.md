# 四输出凹 progress 基准：唯一实际数学入口记录

## 结果与作用域

固定源先封存并全文回读：
`67ef6704f6e5ea1009723494495617e6d6273120`，69637 bytes，
SHA256 `d01322a7c16fb2d23d3b4405c603d0002d3b156f1a7d9f5b65914b39815994ab`。
随后只调用一次 `runFixedFourOutputBenchmark`，完整返回 `complete=true`、`first_error=null`。

这次是纯数学验证：H、模型、Reader、训练、新 actor 参数候选均为 0，未调用旧 audit、adjoint、费用或训练入口。
声明的四条凹 progress 曲线没有被写成真实 decoder 或硬件测量。
原 terminal 常数费用 2、Riccati profile、Mobius 算子及所有固定帽保持原样。

## 连续控制结论

对 simplex 控制，
`rate = 7/8 - (1/2) sum_i (w_i-1/4)^2`。
因此 uniform 控制是整个连续域中唯一的最大 rate，并逐路径最大化 terminal 值。
对任意随机适应控制，由同 driver 的标量 BSDE 比较，uniform 仍全局最优。
唯一性只忽略 dt×概率零测集；零剩余时间不约束控制。

该内点由明确的严格凹 progress 律产生。NDU 保序运输不改变 terminal 最优排序，但给出不同根值和严格的动态 regret。
固定时刻从同一当前状态重启的 uniform 反事实 BSDE 给
`regret = E_t[exp(integral k) D]`，
`k in [-1/16,1/16]`。它和 D 一般相关，没有拆成期望乘积。
完整证明及其 Brownian filtration、值域、固定成本与可达状态前件保留在 PROOF_ZH.md。

## 固定验证实际完成

- 969 个分母 16 的 simplex 点全部唯一覆盖；最大点只有 (4,4,4,4)/16，最小值为四个 vertex。
- 9 个有理 E/y 点、每点 3 个预定控制：27 个精确 HJB residual 全部符合独立公式。uniform residual 为 0，其余两个控制严格为负。
- 根处只执行 2 次原 outward-Q96 interval flow；9 个 HJB 点另作精确有理 Mobius 求值。
- 一个 exp(1/16) 参数采用原 48 项 Taylor 和尾界，两次根 flow 均命中该 exp 缓存。
- 独立 checker 共完成 **13773 项语义断言**；另有 236285 次算术/输入 guards。两者没有混为一个数量。

连续域与随机适应类结论来自符号证明，不是把网格枚举外推。
本入口没有模拟随机控制，也没有声称验证 Brownian 样本路径。

## 原始根区间与真正 NDU 差

Uniform terminal 进度为每个输出 7/32，terminal payoff 为 -9/8；
vertex terminal 进度为 (1/2,0,0,0)，payoff 为 -3/2。

Uniform 根区间：
```json
[["-23297451595829992492893121235","19807040628566084398385987584"],["-93189806383319969971572484939","79228162514264337593543950336"]]
```
Vertex 根区间：
```json
[["-123519537820937534109655987355","79228162514264337593543950336"],["-61759768910468767054827993677","39614081257132168796771975168"]]
```
Uniform 减 vertex 的严格正 regret 区间：
```json
[["15164865718808782069041751207","39614081257132168796771975168"],["1895608214851097758630218901","4951760157141521099596496896"]]
```

仅为阅读显示，uniform 根值约 -1.176220720334666，
vertex 约 -1.5590357506864927，regret 约 0.38281503035182674。
上述十进制不是证据端点；精确有理包围才是原结果。
独立闭式为
`-36E/(23+9E)`、`-12E/(5+3E)`、`96E/((23+9E)(5+3E))`。
它们与原 flow 的所有端点包围相容；regret 也被
`(3/8)/E_upper` 与 `(3/8)*E_upper` 夹住。

## 实际计数与失败保全

Benchmark：972 次 rate 调用/返回，969 grid 点，9 HJB 点，27 residual，
2 interval service 调用/返回。
Exact 算术：46302 有理构造、167727 GCD 步、
436833 guards；最大 reduced/intermediate 位宽
411/818。
独立 checker：23882 有理构造、
107996 GCD 步；最大位宽
821/1223。

全部都在预先冻结的上限内。首次入口没有失败；完整结果含全部 grid/HJB 行、
原 Taylor 包围、根值、comparison bounds、counter 和 failure-prefix 字段。
记录的 206 ms 是 cache 宿主计时，不是模型性能、真实硬件 resource 曲线或 owner 时长。
无重复执行、改帽、变更预期或后验选择。

## 后续可用范围

这个基准提供一个可执行的四输出连续资源分配内点例，以及原 Riccati NDU 下的值函数、
HJB residual 和真实 regret 界。实际多模态模型必须另外给出测得或论证过的
progress/law/decoder/cost/clock 模型；不能直接把本例 uniform 比例冒充实际全模态最优配置。
