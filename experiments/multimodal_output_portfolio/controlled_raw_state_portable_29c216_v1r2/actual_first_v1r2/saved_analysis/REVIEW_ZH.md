# Portable raw-state 首次实际：保存结果的独立分析

## 结论与范围

真实 residual 输入改善了相对于 coarse 的结果，但没有完成“原 NDU 训练同时提高硬输出净质量”的目标。两臂训练 NDU 都提高，external hard-net CE 相对各自初始随机策略却都下降；raw-aware 降得较少，仍输给训练侧选出的固定单步 schedule。

本分析完整读取 103,869 B public RESULT，SHA256 `8d140cf39ccc7da2a2705e94f5c562b2538fdaaa1164be3a9db409ced8418713`，核原 normal/receipt/source pins，对全部 384 组保存逐行指标、两条 17 点训练轨迹、21 个 schedule 训练值做普通四则运算。没有导入候选，没有重算 forward、梯度、DP、CE、exp/log、量化或逆根。唯一纯数据分析原件是 `ANALYSIS_PROCESS.json`。

科学 actual 是 ROG job `1a2ba953e08-49c7-3072`，exit0，完整 stdout266/stderr0，wall约406.3439秒。PROCESS 保存 user CPU5.135169秒、system CPU0.558036秒、math wall405.6609997190535秒；不能把墙钟当训练 CPU，或据总数推算各函数耗时。formal Colab plan 失败另保留，本次不是 Colab kernel。

receipt 报告 5,537 请求/返回、11,084 帧及内部完整读回 PASS。root 已核原 ZIP 18 成员，runtime_hia 独立 reader 也已完成完整 typed 审计。本包继承其精确handoff，不冒称自己又执行全归档/全图reader。随后已完整读取其导出的96个DP端点、32个update和两份FD原件，普通比较结果见 `REFERENCE_APPENDIX_ZH.md`，不以重跑补齐。

## 原目标与硬指标

下表为原评价 split 聚合值，显示截短；CE 不是逐行算术平均。完整 decimal/F64 hex 与精确保存词差在 JSON/CSV。

| 状态/对照 | 递归 NDU | hard-net CE | 平均 hard quality | 平均 refinement | 平均 actor |
|---|---:|---:|---:|---:|---:|
| 共同初始 | .662204009663 | .722141117582 | .748732026144 | 1.440000000000 | 1.800000000000 |
| coarse 第16步 | .667299678698 | .691741672817 | .720873737565 | .591608526372 | 1.406025612327 |
| raw-aware 第16步 | .668245134378 | .698500444208 | .726345886113 | .717381923633 | 1.471297181459 |
| fixed `[0]` | .668322485435 | .710009904852 | .735130718954 | 1 | 0 |
| pre-entry Stop | .666332998158 | .666332998158 | .697385620915 | 0 | 0 |
| full-state DP 中点诊断 | .692236946209 | 未提供 | — | — | — |

raw-aware 评价侧保存差：相对 coarse，hard `+.006758771390672713`、NDU `+.0009454556797856561`；相对自身初始，hard `−.02364067337408604`、NDU `+.006041124714815882`；相对 fixed，hard `−.011509460644483327`、NDU `−.00007735105765338535`；相对 pre-entry Stop，hard `+.03216744604913324`。

训练侧同样从初始 hard `.7221411175810886` 降到 raw-aware `.6985004438112203`。这不是仅评价行出现的反向变化；平均 hard quality 也下降，不能只归因于 CE 风险重加权。

来源：`inputs/RESULT.original.json` 的 before/after/per_row_metrics/baseline；`source_read/model.py` 的 forward/metrics/schedule/metric_summary；`ANALYSIS_VALUES.json/aggregates` 和 saved_aggregate_differences。

## 训练轨迹与逐行结构

两臂保存的 16 个训练 NDU 增量全正。raw-aware 训练总增量 `.0060411246288319953`，末步仍为 `.00024178469368607569`；coarse 总增量 `.0050956687997421035`，末步 `.00015151943670244084`。这不是收敛、驻点或最优性证明。原程序仅在 before/after 保存 hard metrics，中间15状态无 hard-history，本分析不插值或重算。

原 `Experiment.arm` 用完整 policy/value reverse，对110权重和5bias分别归一化方向，固定16次、步长1/16；没有 line search 或 hard floor 验收。原固定初始 FD 只是一个预声明方向的经验导数吻合，不是全方向/全部训练点证明。继续增加 epochs 可能继续提高原 NDU，却没有保护 hard CE 的机制。

raw 相对 coarse，在训练、评价两个 split 均是48/48行 hard CE、quality、refinement、actor更高，但只有8/48行 NDU更高、40/48更低。八个正NDU行都是prefix0。下表为评价侧每prefix八行的**算术平均**，不是新算的prefix CE：

| prefix | warmup数 | coarse NDU | raw NDU | coarse hard CE | raw hard CE | coarse root Stop质量 | raw root Stop质量 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | .518319192735 | .523936693635 | .539966751548 | .553255331518 | .500116484251 | .384114651883 |
| 1–4，每组各八行 | 3 | .679649942311 | .678654514185 | .705642518122 | .709959966070 | .577340165990 | .512567482109 |
| 5 | 12 | .910455436749 | .908817507571 | .932824929410 | .932994442794 | .754369177824 | .737832330926 |

prefix1–4仅显示精度内相同，原F64微差保留。raw−coarse逐行NDU算术均差约−3.568e−7，但context CE差为正。原context CE导数权重正比exp(−4 value)，低值prefix0权重更高，故两者可并存；这里没有重算权重。

H=2路径枚举给出：若A为期望actor、R为期望refinement，则root Stop质量为2−A，两次refinement质量为R−A+1，一次refinement质量为2A−R−2。从保存数得到初始root Stop .2，训练后coarse约.5939744、raw约.5287028。两臂都减少refinement，raw保留较多，与硬质量变化一致；这是原数字的结构分解，不是新rollout。

来源：`ANALYSIS_VALUES.json/history`、raw_minus_coarse_row_differences；`ALL_384_SAVED_ROW_METRICS.csv`；`PREFIX_GROUP_SUMMARIES.json`；`source_read/experiment.py/arm` 与 model.py/metrics。

## 表示、优化、支持与计费四类 gap

**表示。** 四个alias prefixes对同一input给出相同coarse feature，却有不同raw与严格不同最佳第一refinement；保存RESULT报告16/16 gates和16个正some_row_regret_lower。coarse缺少这些状态的区分信息。但这不证明raw共享115词head能实现全部DP，也不保证16步找到它。名义架构相同，屏蔽四槽仍改变有效函数类。真实selected refinement确实改变raw，内部计算并未产生新目标观测。

**优化。** 固定更新没有最优性门，末步正增量不等于确定可获hard gain。后续原update读回显示32次均未clip，最终参数maxabs为coarse约.804、raw约.679，远小于4；末步保存的两个block梯度范数仍正。不能据此声称优化收敛，也不能把当前差距归因于碰到参数box。没有完整节点logit分布分析，不宣称sigmoid在全图上绝不饱和。

**支持。** 原head在开区间(−.35,1)，eta4，任意动作logit差小于5.4，五动作始终正支持。即使放松为各节点独立logit闭包，单动作质量也不超过exp(5.4)/(exp(5.4)+4)；共享box还有额外限制。full-state DP用动作max，是更大的确定性参照类，每非终端仍收actor费，并保留F逆/refinement费。两个保存context数是逐row精确区间中点经原F64 CE得到的诊断，**不是严格context CE外包**；最大row宽度2^-63不是全IEEE误差证书。DP−learned不能全部解释为优化差距；原alias下界也不是本次所有行实测regret。

**计费与耗散。** learned路径费为P×(warmup+refinement+actor)，P=1/2000。不含warmup的三类现金分别为root Stop 1P、一次refine后Stop 3P、两次refine 4P。fixed `[0]` 不调用actor，只收1P。同单价不等于同实际compute。

同硬终值/同路径律下，仅删最多两个actor费，实数归一CE单调和1-Lipschitz给最多2P=.001变化；将全部learned path控制费对齐单步fixed的1P，最多释放3P=.0015。这是理论费用包络，未执行此新对照，也不是全IEEE证书。因此约.01151的hard gap不能仅归因于actor现金优势。反之，NDU gap仅约7.74e−5，小于actor费尺度，不能全算表示或优化失败。

原NDU continue经过F(y)=1.05y+y³/32的逆，再外扣refinement费；每decision CE后再扣actor费。正值下F逆压低延续值。这层rho/kappa耗散不能算成现金或移根外。协议A=3/16，但当前deterministic duplicate-child中Z=0，tanh风险项不活跃，不能声称已测得非零tanh风险损失。

## Schedule选择和下一验证范围

原程序在48训练行比较全部21个schedule，按**递归NDU**最大、首次出现顺序解tie，再冻结 `[0]`。四个单步schedule在保存训练NDU上精确tie。评价仅执行这个已选schedule，没有利用评价重新选menu。

原distinct-mode两步schedule的训练hard CE为.7530098262199092，递归NDU却为.6654186716781086，低于单步的.6683224854354548。两个指标的偏好不同。不能看到评价负结果后把hard最优menu换成原baseline，也不能补称未选schedule有新评价实测。

16个input bit patterns和96个initial progress rows均已使用；odd-parity48评价行已真实曝光。原预声明分离保留，但不能继续称这些行untouched。下一验证应预先冻结不同的可达progress cohort，并排除原初始状态及其H≤2 reachable closure；input模式仍已见，只能说明新progress状态表现，不能称自然多模态、参与者或新输入分布泛化。

## 下一控制器：保留目标，增加有限接受门

保留eta/rho/kappa、价格、F逆位置、actor/refinement费和policy-only终端图。新增完整路径law的external hard-net CE梯度，将原NDU方向投到可验证的hard非下降方向；最多两个预声明训练候选分别计算完整原NDU与hard floor。没有可接纳候选即HOLD，不放松偏好、不使用评价行选更新、不自动延长训练。

方向可行仅是一阶性质；有限步仍需检查。原F64保存指标非下降与严格区间误差下的实数CE保证分开。具体梯度、有限候选预算与新progress验证隔离在独立控制器建议包，不改变本次负结果。

## 原件定位

- `INPUT_PINS.json`：已读normal、RESULT与source pins。
- `ANALYSIS_VALUES.json`：保存F64的exact Fraction差、全部history和覆盖范围。
- `ALL_384_SAVED_ROW_METRICS.csv`、`PREFIX_GROUP_SUMMARIES.json`：完整行与明确标为算术均值的汇总。
- alias return：record11078，18917B，SHA256 `81ff9df7f7aced87eb49624a8611d4f7dd0bd4181a3d9dcd0401a0078284e889`。
- train DP context：record11080，14381B，SHA256 `808b8d3531e6d5251726b7a5f8fdcc4d9e6e596895f382c0d70037b4c4138869`。
- evaluation DP context：record11082，14381B，SHA256 `b13e7abfc8c5330938ebf8b9ef09deb1682ca2614d83f6b7ea25fa9657eb2c63`。

最后三项原frame/projection现已纳入 `reference_inputs/selected/`；32个update、两份FD和两最终owner原字也已纳入。`REFERENCE_INPUT_PINS.json`列81个追加保存原件，`REFERENCE_ANALYSIS_PROCESS.json`记录唯一普通Fraction/原词比较过程；无全reader或科学重跑。
