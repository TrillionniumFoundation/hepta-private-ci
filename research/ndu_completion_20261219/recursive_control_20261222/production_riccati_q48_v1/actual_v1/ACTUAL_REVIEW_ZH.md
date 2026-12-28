# Q48 production Riccati：独立数学核验与固定返回向量

## 完成状态

源码先封存并完整回读：`dad3a364e73e9b3bdd7a06118ef256ce4ba1a7bc`，
73054 bytes / SHA256 `32c46e67514e456243c2f013da1ba351f68a0be5e2db5654d166e6398fefcda7`。
随后唯一入口 `runProductionRiccatiVectors` 返回 complete=true、first_error=null。
没有重跑旧 adjoint/费用/HJB/训练入口。

本报告验证的是已声明 production 算序的独立整数参考、全域证明和固定向量；
**生产 Rust 编译/运行、H、模型、Reader、owner mutation 均为 0**。
不能把这个结果写成实际 Rust kernel 或 owner 已通过。

## 已证明并按原 source 接合的关键边界

- P_Q32 任意合法整数时，精确参数必须是 U=(4Q−P_L−P_R)d，u=U/2^38。
  不能先量化 four_a_Q32。与 repository_audit_v3 已一致采用原 Q38，未扩大 clock/profile。
- 四十个正阶 Taylor 项加常数项，tail 为
  ceil(hi40·U·42/[41(42·2^38−U)])。
  全域累计 E 区间宽度≤54个 Q48 tick，Ehi<5S/2。
- 条件均值保留原 positive count/M≤64，不提前舍入；Mobius 分母严格正。
  所有主要中间量 i128/u128 可容：N<2^124、Df<2^90；
  负输出采用 −ceil(正幅值) 与 −floor(正幅值)，没有误用有符号截零。
- point-child 的有理条件均值只需≤2个 Q32 tick 的最终包围。
  一般 child interval 另按证明中的 Lipschitz 式传播，完整递归不能一律称2tick。
- 严格 lower>其他upper 才选动作。重叠、端点接触、相等均返回 ambiguity。

## 固定实际完成的数学工作

8组 P/clock，含最大/最小系数、d=0/1/9、P抵消和一个 P tick 的精度边界；
每组6个 positive-count mean，共48组。
固定6个负数向外舍入向量和5个 strict/ambiguity 菜单也全部通过。

独立 checker完成 **3938项语义断言**。
原精确48项 Taylor/Q96 late-backup对照逐组包含于新Q48/Q32包围，未交换mean和flow。
参考模块实际 280 个量化 Taylor term steps、48 mean flows、5 selectors，
3795个checked unsigned算术wrapper调用和18015 guards。
最大 unsigned 中间量实际占124 bits；已转换/检查的signed magnitude最大50 bits。
大正 numerator仍经明确 n≤i128::MAX 的准入后才解释为signed等价操作。

原独立精确算术实际：3868 rational、
474683 GCD、42826 guards；
最大 reduced/intermediate 2067/4130 bits。
8个原Taylor参数共384 terms，48 cache hits，48原Q96 flow，72 conditional atoms。
这些是本次新数学对照次数，不是Rust或模型次数，也不是旧科学重放。

## E_Q48 固定返回

| profile | d | U | Elo | Ehi | width |
|---|---:|---:|---:|---:|---:|
| zero_duration | 0 | 0 | 281474976710656 | 281474976710656 | 0 |
| max_a_one_unit | 1 | 25769803776 | 309139784289802 | 309139784289839 | 37 |
| max_argument | 9 | 231928233984 | 654448928477150 | 654448928477187 | 37 |
| min_a_nine_units | 9 | 77309411328 | 372893759109837 | 372893759109874 | 37 |
| cancelled_P_one_unit | 1 | 17179869184 | 299628553032524 | 299628553032563 | 39 |
| zero_P_nine_units | 9 | 154618822656 | 494003968693824 | 494003968693861 | 37 |
| one_tick_from_min_a | 9 | 77309411337 | 372893759122045 | 372893759122086 | 41 |
| one_tick_from_max_a | 9 | 231928233975 | 654448928455721 | 654448928455763 | 42 |

固定点均值的实际最大输出宽度是 1 tick；
全部含interval的固定向量最大宽度是 2 tick。
这些有限实测宽度不取代全域54tick和一般传播界。

term16统一界中的独立整数比较实际为
`79766443076872509863361 < 89862698310039502848000`。
原 RESULT 保留全部280逐项lo/hi/sum、tail字段、48组未舍入质量、numerator/denominator、
原精确E和Q96值、返回与failure-prefix。
FIXED_EXPECTED_VECTORS.json只是从该首次原结果提取，没有新求值或后验选点。

## 适用与后续边界

固定域外输入必须先拒绝，再算乘加/取负；不能用已证明的合法域上界替代实际ingress检查。
本数学包没有改变费用位置、状态机、confirm或Rust版本。
下一步生产实现可逐字消费固定返回向量，再走其自身编译/原资格；这里没有预填成功。

记录的 136 ms 只表示V8缓存宿主时间，不是生产性能比较。
第一次入口没有失败；预算、域、输入和预期没有改动。所有 source 和实际原件保留。
