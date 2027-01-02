# 有界多 Cell 风险准入与连续保持控制

本模块保留 HCSN 的首达、固定 reset、不应期、完整计数与绝对截止。它提供幅度约束下的精确最小风险、向外区间实现，以及有全路径风险保证的保持控制族。科学候选使用 Python 标准库，独立参考使用 mpmath 1.3.0。

## 当前入口

| 功能 | 实现与证明 | 当前证据 |
|---|---|---|
| 完整共享资源最小风险 | `bounded_risk_floor.py`；[主理论](theory/THEORY_ZH.md) 第 2 节 | 新独立 HeptaRuntime 执行 1514 项通过，完整原件已回收 |
| 精确盒／半空间投影 | `risk_projection.py` | 同一面板 40 个 active-set 独立对照 |
| 全域保持风险账本 | `hold_budget.py`；[保持证明](theory/HOLD_RISK_BUDGET_ZH.md) | 冻结 V2：302 断言、12 积分例、7 配置、18 动作计划、32 拒绝 |
| 理想反馈到实际执行的误差 | [主理论](theory/THEORY_ZH.md) 第 3–7 节 | 单侧条件、完整路径 KL、原费用与停止余项；具体实际律期望界须另验 |

`bounded_risk_floor.py` 对 1–128 个 Cell、每 Cell 至多 8 个未来命中计算完整 renewal 计数律与共享非负整数资源越界概率。固定 reset/等待、独立被动 Brownian 噪声和矩形动作幅度约束下，全部适应策略（包括跨 Cell 耦合控制）的最小越界风险由每个活动 Cell 恒取 +U 达到。+U 的风险最小性不等于原费用最优性。

`outward_decimal.py` 使用显式向下／向上 Decimal 运算、Machin π、erf 的带符号 Taylor 积分余项和 erfcx 的带符号分部积分余项。高精度点值用于独立核对。边界无法分清时返回 `numerically_unresolved`。

## 连续保持风险账本

令 f 为 +U 策略的原越界概率。对活动位置，`-f_x` 是首达尾导数的概率混合，权重和不超过 1。实现使用证明中的全域 max 梯度界，对每个固定绝对保持区间解析积分得到向外系数 C。根余额为原 ε 减最小风险上端；每段扣减 `sum(C_i*(U_i-u_i))`，只扣不补。

动作在活动相位保持，不应期关闭，释放后恢复本段同一动作。幅度、绝对时刻、余额和精确投影全部验证后，动作朝 +U 舍入到原边界内可执行的 binary64，再按该实际值扣款。+U 始终是零扣款回退。证明覆盖全部连续轨迹、多 reset 和跨 Cell 适应名义动作；有限测试只验证声明的实现案例。

保持 V1 的首次参考求积将精确常数 1 算为略高于 1，因而与候选精确 [1,1] 比较失败。原失败见 `runs/hold_local_v1/`，源码见 `history/hold_v1/`。V2 将参考常数分支改成精确有理积分；候选与原六源均未改，未扩大门槛。完整 V2 原件见 `runs/hold_local_v2/RESULT.json`。较宽的旧 sum 设计从未取得运行资格。

## 独立执行、冻结与原件

`SOURCE_FREEZE.json` 绑定 6 份科学输入；原协议含 22 风险例、40 投影例、15 拒绝与 11 erfc 边界例。小图参考完整联合枚举，大图参考未饱和完整资源多项式。

新独立执行 job `1a2d668c56c-2493-1c3a` 在 **HeptaRuntime pocket4 Linux CPU** 实际完成：1514 项通过、0 失败，science wall 0.4380673800042132 秒、CPU 0.43785954399999993 秒，Python 3.12.14 / mpmath 1.3.0。科学入口确认一次；源码运行前后与 freeze 一致；子进程 CPU 120 秒、地址空间 512 MiB 的实际限额前后读回一致。原 ZIP、执行／资源收据与读回记录位于 [runs/pocket4_v2](runs/pocket4_v2/)。本次独立任务目录已确认清除，其已知任务进程静止。

优先云路由的 Colab 源上传遇到磁盘配额错误，尚未发出云科学计划；Kaggle 刷新返回 401。这次后继执行属于 pocket4，不标为 Colab/Kaggle。原未知上传已建立未来启动围栏，但其历史结果仍 UNKNOWN；不能用新任务成功关闭旧记录。

首次本地 1514 项通过的原结果目录曾在执行器重置时丢失：wall 2.2387707469897578 秒、CPU 2.225613511 秒、Python 3.12.16。只保留已观察摘要，不回造旧 RESULT/CHECKS。六份源由原输入 ZIP 逐字恢复；新独立执行具有自己的完整原件。恢复范围见 [RECOVERY_SCOPE.json](theory/RECOVERY_SCOPE.json)。

原输入 ZIP SHA256：`0050e6b044ebb135177f79ba581fae5c535fc6cf104a24c0c658e69e421c1dc6`。包装 `colab_entry.py` 与实际使用的 V2 包装同字节，名称不代表执行后端。

```bash
python tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/qualify.py --output /absolute/new/results
```

输出目录须不存在；运行器不重建 freeze。保持控制使用独立的 `HOLD_PROTOCOL.json` 和 `HOLD_SOURCE_FREEZE.json`。

## 决策示例与后续接入

固定双 Cell β=.2、D=.5、x=.6、T=.75、r=1、U=1、权重 [1,1]、预算 1，最小风险约 .07528151614605874224；ε=.07 不可行，ε=.08 可行。浮点输入按原二进制值解释，β−U 先在有理域精确计算。

风险保证依赖所声明的物理与执行合同。实际时钟和观察／动作回执、持久 owner、HIA 原生消费、部分观察、所有外部费用、NDU 与新任务收益继续分别接入验收。本模块不宣布 B7 或全部 HCSN blocker 已闭合。
