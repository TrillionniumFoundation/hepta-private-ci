# 停止区间 NDU 桥接：交付范围与固定执行入口

本包把连续生成片段与有限控制原语之间缺失的一层写清：必须先给出保留信息流、停止时间、支付和 reset 的停止算子，再讨论有限 Bellman 或 critic 的误差。原事件反折、有限最优值、静态同 μ 通过表都不能替代这一层。

## 本次可审结论

- 对原 NF literal 标量 y-only driver，明列有界停止时刻、渐进 Lipschitz driver、ξ∈L∞(Fτ)、平方可积总鞅后，给出完整存在、比较、稳定和 stopping tower 证明。
- 随机 reset 映射具有统一有界 J(0)、有限 Lipschitz 常数及保序性；G 有界。有限续值盒因此仍产生合格 terminal。非 identity reset 明确是 hybrid 边界。
- encoder 等价要求整盒停止算子、可见菜单、费用和承诺全部相同。连续 SDE 的投影条件是充分条件，生产 encoder 当前仍未知。
- affine driver 的已积分折扣/支付可精确接原 finite step；物理概率保持原 p，风险折扣系数不冒充概率，维数 0 不冒充连续噪声为 0。
- HJB 是带全部截止、失败、Emit 和 reset 边界的条件 verification，不是光滑解存在或神经全局最优定理。

全文见 STOPPED_OPTION_BRIDGE_ZH.md；字段边界见 STOPPED_OPTION_CONTRACT.json。前身 a4ec45be301115705dfa471a40452f9974124376 保留；PROOF_CLARIFICATION.patch 只落实 Root 要求的三个条件补项和措辞，已正反逐字核对。

## 唯一计划执行

Root 完整核对 PLAN.json 中两个原依赖与两个新 JS 的 bytes/SHA 后，在一个 V8 会话中加载定义，调用一次：

```js
runStoppedOptionBridgeV1(
  makeNduRationalV1,
  makeFiniteNduControlV1,
  makeStoppedOptionAlgebraV1
)
```

没有新通用 runner、Owner、H、文件读写、模型、exp 或 log。不得调用任何旧 qualification 入口。源码尚未执行；Root 的新实际结果应另存 actual 目录。

预定 4 cases / 64 exact assertions。五次原 step：四次合法返回、一次指定 pathwise_budget；另一次闭式流域拒绝，总计两项指定拒绝。完整记录在返回对象；一个非预期失败即返回 rejected，不改常数、不重试。

| 固定案例 | 精确比较 | 实际要排除的错误 |
|---|---|---|
| F1 | D=3/4，R=11/16 | 用平均首次到达时间或平均费用代替整段风险与逐支帽 |
| F2 | 早揭示=2/3，晚揭示=4/7 | 相同端点/时长/费用 law 被误认为相同递归算子 |
| F3 | 可行增广状态=1/4，cache-only=3/16 | reset 清空真实时间/容量；非法 RR=9/32 仅记反事实 |
| F4 | 原根最坏=511/1024，独立条件 inf=511/1026 | 把同一根 ε 重复分配到互斥子历史 |

F1 与 F3 的 log(2) 只是指定解析方程的符号参数；固定整数时长的折扣由精确 2 的幂计算，未调用数值 log/exp。F2 的闭式式子仅在声明的 clip 域内使用；离域被拒绝。

## 数量与失败边界

PLAN.json 给每个算术调用、位宽、结构循环及输出帽。静态预期不是运行日志。观测 wall time 不等于有硬定时器；本纯源没有 RSS 或系统执行时间声明。

资源单位明确为合成 toy 单位，finite step 中 cost_units 是四分之一单位。F3 根 step 的 immediate cost 不等于完整路径总 cost；后者由枚举逐支加总并单独比较。真实选择、加载、非线性、decoder 和 scorer 成本均未在此推为 0。

SOURCE_BINDINGS.json 列出原论文内部版本、已读证明范围和已接受实验的原 review/receipt。它不把预印本元数据当全文，不重跑旧 20/26/42/74/98/64/156，也不改任何原科学样本、半径或判据。

## 下一实际接点

为一个真实 option 固定参数、可见信息、停止规则和完整支付，证明其整盒停止算子或统一误差界，再加入既有条件预算目录。只有端点表时，F2 给出了具体拒绝依据；有未知算子/资源误差时仍不得宣告可行或改进。
