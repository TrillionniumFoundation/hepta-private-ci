# Core v9 count kernel 的静态 CoreVM 计步上界

本文件核对固定 HIA 源 `52dc8f809d41212661585834121233205d527056` 与 R1 官方解析出的 canonical Core（55,568 B，SHA-256 `bcd4d1fddae6153427e2e1a615d929a1faa089f091f714f376c8247234c38974`）。逐函数、逐 block 比较名称、opcode 次序、指令数和 terminator：9 函数、65 blocks、423 ops 全部一致。下面是静态路径计数，不是执行 CoreVM 后得到的测量。

## 计步合同

固定 Hepta `4959d90065628ef211531e7272e74d4f980d11b3` 的 `hepta/hia_program_runtime.py`（blob `fc63fc236a4cbf56e4445c6b7e14ffc5e08feae4`）中：

- 每次 `invoke` 在合法调用深度检查之后增加 1 tick。
- 每条实际执行的 op 增加 1 tick，`call` 自身的 tick 与进入被调函数的 tick 分开。
- 每次执行 terminator 增加 1 tick。
- 另一处增量是销毁 recursive chain 的循环；此计数核没有 chain 操作、递归或 owner 分配。
- buffer bulk copy/fill 在此合同内各计一条 op；它们实际执行有界字节工作。因此 tick 不是 CPU 周期或墙钟时间，也不是独立的 native ISA 指令数。

原 service 的 foreign-buffer 分支固定每例 10,000,000 ticks，并未开放可调 flag。本新封套不修改该门。

## 直线 helper

`pc_load32` 为 call-entry 1 + 29 ops + return 1，共 **31**。

`pc_store32` 为 1 + 25 + 1，共 **27**。

`pc_add_output` 的完整成功路径为 1 + entry(12+1) + room(2+1) + write(3+1)，共 **21**。entry 或 room 拒绝会跳到仅两 tick 的 error block，不比这个成功路径更长。

`pc_seed_first` 只处理两个初始符号：1 + entry 2 + loop 3×3 + item 2×20 + ok 2，共 **54**。这是 t0 首观察专门路径，不计 hazard 分叉。

## 前缀与完整质量校验

前缀校验从 byte 32 迭代到 byte 127，共 **96 次**，包含 32 字节保留区和 64 字节历史区；不是仅 64 次。其成本为：

$$
1+2+97\cdot3+96\cdot13+96\cdot3+2=1832.
$$

两个 count validator 的 opcode 和控制结构相同，区别只是 readbuf/mutbuf 类型。每次成功均扫描 2×64×65 = 8,320 个槽，包括必须为零的非活动槽。

| Block | 完整成功执行次数 | 每次 ticks（ops + terminator） |
|---|---:|---:|
| entry | 1 | 3 |
| setup | 1 | 11 |
| plane | 3 | 4 |
| row | 2×65 = 130 | 4 |
| cell | 2×64×66 = 8,448 | 3 |
| item | 8,320 | 23 |
| accepted | 8,320 | 6 |
| row_next | 128 | 3 |
| plane_end | 2 | 3 |
| plane_next | 2 | 3 |
| ok | 1 | 2 |

再加唯一函数入口 1，得到每个 validator **267,569 ticks**。remaining-budget 的数值不改变成功路径次数；任何非法槽/不足或超出质量会提前退出。每符号质量分别核对，T64 两符号总和 $2^{64}$ 从不塞进一个 u64。

## 一般更新

对当前 cursor $1\le t\le63$，`pc_transition` 有两符号、t 行、t+1 个列，即 **2t(t+1)** 个源槽；即使某槽值为零，也经过两条固定目标累加。下面的 block 成本已包含每个 `pc_add_output` 的完整 21 ticks：

| Block | 次数 | 含被调 helper 的每次成本 |
|---|---:|---:|
| entry | 1 | 5 |
| plane | 3 | 4 |
| row | 2(t+1) | 3 |
| cell | 2t(t+2) | 2 |
| item | 2t(t+1) | 28 + 21 |
| second | 2t(t+1) | 17 + 21 |
| cell_next | 2t(t+1) | 3 |
| row_next | 2t | 3 |
| plane_next | 2 | 3 |
| ok | 1 | 2 |

加调用入口 1 后：

$$
C_{\rm transition}(t)=184t^2+200t+32.
$$

当 t=63 时为 **742,928**。此式只适用于声明 export 下的这条受界更新路径；任意直接调用内部 helper 不在 ABI 资格内。

## 外层与 8 个正例

外层完整成功路径（排除 seed/transition 的被调内容）包括 16 次 load32、3 次 store32、一次 prefix 和两次完整 counts validator，加外层自己的 ops/terminators/入口，总共 **537,690**。

因此：

$$
C(0)=537690+54=537744,
$$
$$
C(t)=537690+184t^2+200t+32\quad(1\le t\le63).
$$

| 冻结正例 | 静态预测的成功 ticks |
|---|---:|
| genesis_append_0、genesis_append_1 | 各 537,744 |
| zero_t1_append_0、zero_t1_append_1 | 各 538,106 |
| zero_t63_append_0、zero_t63_append_1 | 各 1,280,618 |
| alternating_t63_append_0、alternating_t63_append_1 | 各 1,280,618 |

这些正例在数值封套中要求实测 ticks 与预测完全一致；目前尚未执行该面板。8 正例每个角色的预测合计为 **7,274,172**，不是 8 个独立模型或搜索结果。

## 拒绝分支与保守上界

所有显式错误 block 只有 const + ret 两 tick。顶层长度/头/域/游标拒绝在进入大循环前结束；前缀/质量拒绝只截短已列的有界循环；内部 checked arithmetic trap 亦在对应 op 处中断。累加 helper 的失败路径较其完整成功路径更短。外层取得失败码后只进入短 error return，不会再次执行被拒绝的循环。

在原 borrowed-buffer profile 提供三个独立、存活、合法类型的外部根且只调用声明 export 的前提下，这些路径均不长于 t63 完整成功路径。封套使用稍宽的 **1,290,000** 静态保护值，同时保留官方 **10,000,000/例** hard gate。1,290,000 不是新 VM 合同，也未写进原安装。

任意重叠指针、外部破坏对象、直接调用未导出的 helper、并发改变原输入或原生硬件故障不因这个静态计数获得资格。实际别名边界仍由原 snapshot ABI 和每次调用存活期保证。

## 不应混同的总量

从 t0 连续执行到 T64 的完整轨迹，在这个总是校验整块 dense 表的实现下，其成功 ticks 合计是 **50,520,726**。这与 349,440 次 dense 两路加法加 2 次 seed 写入是不同量；也与某一次 t63→64 的 1,280,618 ticks 不同。本轮冻结面板没有执行整条 64 步轨迹。

实际 $N_t$ 的数学正确性与逐格 oracle 仍由独立组合参考和后续数值回执检验。此文只补上计步来源；没有调用 `_Machine`、编译器、VM、native、模型或 owner。
