# 冻结 v1：完整确认与冷复核

审查日期：2026-12-19。结果属于既定的合成持续学习实验，不是七类真实任务或递归自我改进的完成判据。

## 结果

预先冻结的主比较是 **joint − strong sequential 的 seed 等权确认 NLL**，越低越好。8 个独立 seed 组、每组 3 个相关性设置，共 24 个完整案例：joint 的平均 NLL 为 **0.7780546429549203**，strong sequential 为 **0.7613222063043676**，差为 **+0.016732436650552546**。joint 在 5 组较差、3 组较好。这一结果不支持 all-or-none joint 优于已有的强顺序基线。

| Seed | Frozen | Strong sequential | Joint | Joint − sequential |
|---|---:|---:|---:|---:|
| 2026121921 | 1.334247442 | 0.677807647 | 0.671329437 | −0.006478210 |
| 2026121922 | 1.107916173 | 0.733065894 | 0.711446638 | −0.021619256 |
| 2026121923 | 0.837109009 | 0.679837952 | 0.702579261 | +0.022741309 |
| 2026121924 | 1.653272675 | 0.742299515 | 0.751386512 | +0.009086997 |
| 2026121925 | 1.438122121 | 0.765388080 | 0.781370161 | +0.015982081 |
| 2026121926 | 1.128986184 | 0.755762083 | 0.752771099 | −0.002990983 |
| 2026121927 | 1.514797991 | 0.903783511 | 1.000306628 | +0.096523117 |
| 2026121928 | 1.251008351 | 0.832632969 | 0.853247406 | +0.020614437 |

表格只为显示而舍入；[完整精度结果](results/joint_continual_confirmation_v1.json)保留原始数值。Frozen 的等权平均为 1.2831824933264757。两个自适应 arm 都低于该冻结模型，但这不能辨别收益是否来自细胞分化，也不能将普通参数更新写成新 agent 范式的优势。

本协议只报告描述性结果。相关性、phase、task、输入 family 以及四种组合都不是额外独立 seed；未报告显著性、置信区间或 raw NLL 的概率保证。

## 冻结条件与实际执行

实际执行源码固定在 [`8e3d0e266002b10f5a90b70102658429974dfb17`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8e3d0e266002b10f5a90b70102658429974dfb17)。75 个嵌入源码文件的 Git blob 已逐项与该提交匹配。后续 formatter 和 verifier 提交没有改写该次云端源码或结果。

| 项目 | 固定值或实测值 |
|---|---|
| 协议 | `hepta.joint-continual-protocol.v1` |
| 协议 SHA-256 | `50ea4363fcfb9e059dfb97b38608e7b234e1615d89547257a9aec09e0ea423d4` |
| Job source SHA-256 | `9dd2d605250a2d17e48e4285a3f74c0051fd2da2662160bf1565228707221938` |
| 嵌入源码 payload SHA-256 | `d55493bedd1ac73956c364656ebddc82798a0b39125e7a0bd3a64042e92e9553` |
| 执行资源 | HeptaRuntime 调度的 Colab CPU |
| Job adapter ID | `e15d2977-6094-46fa-821f-4b1089e09bd4` |
| 科学案例并发 | 2 个线程；案例内操作顺序不变 |
| Runner wall time | 387.50147271 s |
| 科学 study wall time | 374.13595858699995 s |
| Study aggregate process CPU | 261.036302234 s |
| Runner 中单元测试 | 8 项通过，8.049999955 s |
| 冷复核 wall time | 10.337636047974229 s |
| 最终状态 | 实验完成；原始产物已收集，Colab 资源释放已确认 |

同一 seed 的任务序列为 A、B、C、A；每阶段 3 批，反馈延迟 2 批，末尾 2 批不补训。MEM 使用已有线性 head，PRED 使用已有 GRU。每个 released batch 为每个自适应 arm 从同一 source 提出各一个候选；强顺序策略不会在第一次采用后重训第二个候选。两 arm 都计算相同的四组合 gate，并使用同一绝对旧任务 guard。强顺序的每一步重新检查联合 gate，不是只检查各 cell 局部损失的弱对照。

全部 24 个 fitting 轨迹封存完成后，才生成确认标签。确认输入包含声明的 Gaussian 与 shifted Laplace 两种 family；后者未供训练或选择使用。主均值按 phase、该 phase 已引入任务、family、rho、seed 的协议层次等权汇总。

每个自适应 arm、每个案例有 80 次 MEM 更新和 80 次 GRU 更新，实际训练数据为每类 240 行。对应训练 dense MAC 为 6,214,080，gate dense MAC 为 1,617,920。这是两个运算分类；观测执行、优化器标量工作、I/O、启动及确认评价不因此消失。Dense MAC 不等于 FLOP、总物理成本或能耗。两个线程的 per-case process-clock 区间可以重叠，不能将它们相加冒充总 CPU。

## 冷复核覆盖

`joint_continual_verify.py` 从冻结源码恢复完整 MEM/GRU 参数和 Adam 状态，核对保存的模型身份、实际 owner 观测、重置、消费、采用及 epoch，重算保存标签上的逐面板风险和最终 seed 主比较。

`joint_continual_interaction_verify.py` 在此基础上恢复每个原始 source/candidate 对，重算 **960 个四组合交互面板**的风险、交互残差和解析上界。完整 24 案例、8 seed 组均通过，且原始输入没有被改写。

| 复核项 | SHA-256 |
|---|---|
| 格式化后的 primary verifier | `473c8086097d8e2ecfab764c670a2472149d971c13ccb0400504f10c98e7a1b9` |
| Interaction verifier | `0ef276b7535bac622cc57b0899f37963ee0c37b44f2213f3cb56e6c94906f84c` |
| 完整冷复核 receipt | `156cd68d11adc06f4a7543d581ce49a6395213930eb3910c14166f0fd8ecf276` |
| 原 Colab `artifact.tar.gz` | `a33eac729a423d8d07372c4fb19fe38e52b9efa9cb2e6984babf41c47c51dc60` |
| 原 Colab `result.json` | `964c38c175a4045c30f0a74424438203412253500198d724c618ff7ba2d2a1dd` |
| 原文件无损重压缩及冷复核包 | `c1a43c76665c1046b6e10d3639e18ad60916347e553b4dc9c581cd19fa9fe30b` |

原 gzip 为 31,825,895 bytes，包含 75 个源码文件和 2,797 个 evidence 清单条目；无损 xz 包为 14,334,260 bytes。压缩容器字节不同，内部原始文件保持不变；原 gzip 仍保留。`verify_collected_artifact.py` 提供完整校验、冷复核和重压缩入口。

另一个实际文件级反例检查使用原 development 产物：未修改 control 通过；分别将已保存 NLL、交互量、上界单独增加 0.125，三者均被对应字段检查拒绝。先前因工作区连接中断而未完成的检查目录也保留，未计入通过数。

v1 没有保留全部 gate 与 prequential 标签，所以冷复核没有重训候选，也不能重算当时未保留的这些分数。源码身份、结果重算和日志一致性没有提供外部标签保管或物理总成本证明。

## 方法论决定

1. 保留 v1 的主比较、全部不利 seed 和原始输入，不能用小型 development 的微弱正结果替换完整确认结果。
2. 已单独推导[普通四组合基线](FOUR_COMBINATION_BASELINE_THEORY.md)：共同 source、候选、gate、guard 下，枚举可行组合的有限 gate 不劣于 joint/强顺序，但不保证 held-out 或长期轨迹不劣。
3. 下一协议是独立 v2：新增 enumeration arm；development seed 为 2026121931/32，confirmation seed 为 2026121941–48，主比较为 joint − enumeration。其数值超参保持 v1；新增面板和时钟留存以便重算采用决定。v1 结果不被覆写。
4. 分开 selection policy 与 adoption mode。双成员 joint/枚举采用走真实 group transaction；强顺序保留两次满足中间门槛的 single transaction。版本一致性和原子性是执行要求，学习优劣由实验另行判断。

v2 实现和运行结果须另行记录；此文不将其未来结果视为已有证据。当前确认解决了“完整冻结实验能否跑完并重算”的问题，也明确了“joint 必然更优”不能作为下一步架构前提。
