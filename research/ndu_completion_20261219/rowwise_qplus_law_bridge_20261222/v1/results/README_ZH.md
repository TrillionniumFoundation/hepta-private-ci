# Row-wise q+ 完整有限律桥接 v2：实际完成与保留的负结果

## 结论与实际来源

固定三个 STEP600 模型及各自 V3 提案 c，本次在原 512 个训练输入上完成了真实逐行算子的完整有限律审计。
三个 seed 的严格转移下界均保持正值；30 条定向实际路径与完整审计中的对应结果逐字一致。
这是所声明双输出生成器、固定输入和既有参数提案的实现桥接；平均质量下降与像素误差上升仍然存在，没有建立四模态部署或新样本收益。

- 新源及冻结：[a10a5506](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a10a55064b6d37ef92f18e2956ec3f0d1670b9f1/research/ndu_completion_20261219/rowwise_qplus_law_bridge_20261222/v1)。
- 原 V3 参数提案来源固定为 `9fdf7a06df0ba109d00be58aca43f67100677512`；每 seed 的原文件路径、SHA、c_hex 和原八门保留在 SEED_* 原始汇总。
- Sink 唯一文件接口修复：[ee5e6a2a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ee5e6a2a654061650d0025b0747bf638e1247510)；实际 3/27 IO 资格结果：[89f8e197](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/89f8e19716a1955492af99bbf66c1700a7455576)。
- 唯一 H 作业 `1a2a40e4c89-d253-14c24` 实际 succeeded/0，科学子进程实际 wait 为 0；最终 ECHILD、observed=[]。
- H stdout 336 B、stderr 0 B，双 EOF；complete、durable、terminal_confirmed 均为 true，无超时或自动重试。

## 三个独立门

| seed | 固定 c_hex | 转移后严格下界（显示值） | 新 q+ 配对 CE 均值（显示值） |
| --- | --- | ---: | ---: |
| 7103 | -0x1.a588bc2868952p-1 | 0.0004280816601080895 | 0.0007696940726823761 |
| 8207 | -0x1.9758540a79b68p-1 | 0.0003625900475392318 | 0.0006449125417440735 |
| 9301 | -0x1.9f23b7b4f91c1p-1 | 0.00041214276122245616 | 0.0007432004471846919 |

显示数经过 binary64 舍入；严格值见每个 SEED 文件中的十六进制 Fraction 和分母为 2^160 的完整区间，不能把显示端点相同视为零宽区间。
统计对象是 512 个条件 CE 差的平均，不是混合世界 CE；三个 seed 分别接受，不以 pooled 结果替代。
旧严格 LB 向下截断余量已核小于 2^-160；本次完整同语义历史律与回报漂移的扣减分别约 1.07286e-13、1.03112e-13、1.10359e-13。
每个端点使用精确二进制回报差的 sup 上界，加 (728/5)×完整 320 历史叶的 TV；两端误差相加后从旧严格 LB 扣除。
独立保存汇总复核用 BigInt 有理运算重新核此等式以及新区间与旧区间转移范围相交；没有重跑模型，也没有另重解全部原始 trace。

## 资源与质量分开报告

| seed | 平均 Δquality | 平均 Δpixel_error | 平均 Δregistered_MAC | quality 下降行数 | pixel_error 上升行数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 7103 | -9.506008278293285e-8 | 3.994153458877935e-6 | -4.318984533389725 | 437 | 409 |
| 8207 | -1.3805812809095084e-7 | 3.472174277874690e-6 | -3.5932367186358043 | 440 | 409 |
| 9301 | -1.600664009919708e-7 | 4.166667850223381e-6 | -4.4596849059822885 | 437 | 415 |

三个 seed 的期望 correctness 差为精确 0；完整 1536 行的 CE 下界均正，reward 下降、MAC 增加或 correctness 下降行数均为 0。
这不构成质量改进：quality 和 pixel_error 的全部负项索引保留在 SEED_*，全部逐行值保留于原 48 卷。
MAC 差是固定策略输出历史上的期望注册成本差，不是实测墙钟提速；审计自身支付的所有反事实前向另记。
没有新增训练。后继若要求质量不退步，必须把固定质量约束纳入接受门，并验证真实权重更新或新的受限策略；本轮结果不能代替该验收。

## 实际工作量与窗口

- 定向路径 30 条：246 次 Dense、335616 MAC、102 次 q+ 编表与独立节点核对；它们不是随机抽样成功率估计。
- 完整逐行审计 1536 行：每行两个端点、共同 320 历史叶；774144 次 Dense、1046003712 MAC。
- 合计 774390 次 Dense、1046339328 MAC、400998 次 q+ 编表、801894 次 Fraction 节点核对；与原计划逐项一致。
- 原输入 NPZ 打开 59 次、58 个唯一 NPZ，消费旧批量保存成员 1344 项；没有重放旧 batch body、没有 model.tree、backward、optimizer 或 Hepta FFI 调用。
- Torch/NumPy CPU 原生库实际执行存在；仅源内采样 RNG 为 0，不宣称初始化没有内部 RNG。
- 全部模型参数/缓冲与 observer 已恢复；外层/driver 的首末来源、运行时、上游身份四套完全相同。
- witness 阶段约 0.06876 s；完整 audit 阶段约 213.01748 s。外层含最终 RESULT/MANIFEST 写入及最终 hash inventory 的区间为 227.448384758 s。
- 上述区间彼此包含，不能相加。外层 CPU 10.454468837 s 是父进程 CPU，不是总模型 CPU；driver 保存其自身独立 CPU/墙钟。
- 900 s 科学、960 s Owner、1010 s 最终返回、1020 s H；CPU200%、2 GiB、输出1 GiB 门未修改。Owner 两个 5 s 字段沿原实际等待/排空语义。

## 原件与审计范围

ROG 原根为 `/home/qian-qi/.cache/ndu-rowwise-qplus-law-bridge-282018167c22-v2/run_v2`。
完整 119 件为 417116723 B，内层科学 113 件；OUTER_MANIFEST 和 SCIENCE_MANIFEST 给出全部大文件逐件 bytes/SHA256。
本公开投影只复制原汇总、双层结果/清单、Owner 事件及退出事实；不把 417 MB trace/NPZ 重复塞入 Git。
当前输出 atom 的推送质量有记录，但旧图像 payload 不存在，因此没有旧/新输出 atom TV 结论；严格转移采用共同 320 历史语义。
本轮不是新 holdout，不能消除参数提案使用原 512 输入的范围限制；也未接通原 UNKNOWN HIA 或真实四模态生产模型。

原 v1 的 failed/1、17 件/1072531 B、30 个已完成 witness 和 335616 已付 MAC 全部保留；根因为 NumPy 将缺 read 方法的 Sink 当路径。
v2 只增加明确拒读的 read 接口，原 v1 源、输出与失败身份没有覆盖。
