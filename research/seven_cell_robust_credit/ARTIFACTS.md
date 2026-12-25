# 同一套 HIA 构建物从源码走到已加载字节

[入口](README.md) · [构建与加载程序](artifact_set.py) · [固定清单](artifact_lock.json) · [两个新进程](artifact_runs.json) · [失败检查](test_artifact_set.py)

**结果限定在 Linux x86-64 的离线研究宿主。** 从空目录重建九个模块，合计 129,992 字节 ELF。两个新进程各自载入九份不可改写的映像，把实际加载的 23,553 字节 `.text` 与构建记录逐模块核对，十三个导出全部执行。每个进程在记录的功能对照中调用 318,638 次，此外单列删一核 6,832 组边界和拒绝检查。两进程记录逐字节相同。

[初版八模块集合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ffffab944e5502228936b7e573f48756a874f981/research/seven_cell_robust_credit/artifact_runs.json)在两次完整重建中得到相同记录。本版只追加一个 VERIFY 删一算子。合入前核对旧清单的八项及对应导出完全相同，随后重新构建、冷载和复验。

## 构建边界

1. 固定 [Hepta 62649f3](https://github.com/TrillionniumFoundation/Hepta/tree/62649f3b05e84ef1309837de52958ca6df8fb923/hepta) 的包树，重算路径下 309 个文件的 Git 对象号，检查是否缺文件或多出其他文件。复算时保持该目录干净，用 `python3 -B` 避免字节码缓存。
2. 每份源码分别通过 `check-assembly`、`verify`、直接机器码目标构建。三次取得的 Core 摘要相等。每个 ELF 的完整摘要要与各自先前的实验记录相同。核对导出、参数数目、目标代码、链接后的代码段和共享库。系统链接器单独执行。
3. 工作进程按受信项目清单检查源码和已交付库的摘要，再把已验证的字节放进当前进程拥有的内存文件，禁止缩小、增长、写入和后续改封。使用同一文件描述符加载并保留到进程结束。以受信导出的相对位置复核本进程映射的代码段。
4. 先前已经执行的 [Rust 种群程序](combined.json)提供冷读结果。每次重启重新算 256 份 A/B 选择，从廉价输入重新算 27,520 个 PERC 组，按 Rust 的返回值重算标量和批量订单。两者均选择 8,522 行。这里复用已固定的 Rust 输出。实际从发单到交付和预测见[单机全流程](REPRODUCE.md)和[批量执行](BATCH.md)。

| 代码 | 导出 | 在本次加载里实际验证的内容 |
|---|---|---|
| [roles](roles.hepta) | perceive、remember、predict、control、verify | 可见查询重分组，按 A 的充分统计量构造同计数的事件重算，候选与 B 判定一致。重构事件不保留原始事件顺序 |
| [credit](local_credit.hepta) | local_credit | 每组一次错标的 A 提案 |
| [read](read_gate.hepta) | read_gate | 实际 Rust 冷读路径的订单 |
| [read_batch](read_special.hepta) | read_batch | 完整十二行展开和短尾循环，逐个行号对照 |
| [temporal](temporal_q24.hepta) | temporal_q24 | 961 种权重，各自 48 步正负输入，与无界整数核对 |
| [eligibility](eligibility_q24.hepta) | eligibility_q24 | 同一输入的单次取整敏感度 |
| [shared_credit](shared_credit.hepta) | shared_credit | 检查三种错标价格的正收益，仅旁路计算 |
| [held_out](held_out.hepta) | held_out | 同一批 B 决策的复用分为 786，删一分为 193。仅作[诊断](CROSS.md)，不改选定动作 |
| [online_cdf](online_cdf.hepta) | online_cdf | 非线性旧累积分布、均匀经验频率、四档先验。33,892 组合法输入与 5 组非法输入，检查单调性、范围、舍入 |

online_cdf 原样取自本仓 [c4a725f](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c4a725f413005279d25cc169e6db5d6e3368d19b/tools/hcsn/hx_strip_20261224/online_cdf.hepta)，保留其 v6 Core，其余八个使用 v8。只在同一构建器和标量 ABI 上分别核对，未把两种 Core 版本混为一种。CDF 是一个累计概率坐标，尚需保证整个词表的归一性、最小正概率、上下文选择及流式读写时序。

[测试](test_artifact_set.py)覆盖缺失模块、清单变更、库与名称错配、已封映像被截断。加载检查前提是本项目受信版本、加载宿主与工具链本身可信。这里没有鉴定整个系统运行时和链接器，也没有检查任意第三方 ELF。程序未声明自举、编译后端形式证明、系统级隔离、跨进程原子采用或生产授权。常规 Agentd 请求尚未通过生产清单接入本研究集合。

## 复算

先按[构建与复核](REPRODUCE.md)取得带 `--population` 的完整工作目录。此步骤使用 Linux 内存文件、文件封印、GNU binutils、SysV AMD64 和本机动态加载器，不能直接当作跨平台安装命令。

```sh
python3 -B "$lab/artifact_set.py" qualify "$work/Hepta" "$work/complete" "$work/set" \
  > "$work/runs.json"
cmp "$work/runs.json" "$lab/artifact_runs.json"
HIA_SET="$work/set" python3 -B "$lab/test_artifact_set.py"
```

## 更新后的全仓交集与邻近工作

[复扫](refresh_late.json)截面为本分支 [80d0eb4](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/80d0eb47d87100f47af9eec1b8ee145e2159006a)。相对初次全仓扫描新增 4 个分支，4 个尖端前移，没有移除。5,910 个尖端，5,885 个不同提交，5,849 个不同根树。主干仍是 c85ff8b。按[十个精确路径](coexist.py)，类型化时间核与记忆信用同树仍仅本候选一处。学习交接、记忆信用、类型化核这三项与顶层 HIA 联合清单分别都没有交集。本地新集合严格保留在研究目录。其他分支名或同名文件不足以证明生产集成。

这次另外核对了新前移版本中的原始报告和核源码。下列数值归原作者试验，未将其算成本候选的独立重跑。

- [HCSN 在线历史](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c4a725f413005279d25cc169e6db5d6e3368d19b/tools/hcsn/hx_strip_20261224/RESTART_ONLINE.md)的 1,024 字节片段，Shakespeare 静态 2.690884 位，八阶在线计数 2.438640，双通道混合 2.421317。Austen 分别为 1.846959、1.903779、1.842146。写入相同机制可以让第二项退步。四格替换价格曲线为局部切线的平均损失差均小于 0.000012 位。MEM 下步应把写入、读出比例、非线性曲线和跨段持久化分别干预。
- [九位新说话人](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16a12491f37261108af3e5d79e2d9041f7ea194a/experiments/multimodal_output_portfolio/joint_feedback_20261224/NINE_ZH.md)有 8,878 条录制。两条采用规则均保持关闭交换。D−S 在九人均为正，Holm 调整后 0.039063，但比较涉及不同训练模型。对同一网络的交换干预不足以支持升级。合法元组均匀分布的文字 NLL 仍低于两种学习方案。PRED 要逐头给出概率质量，CTRL 和 VERIFY 要分开同模型干预与重训。
- [NDU 完成控制 V33](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5ecc8e324b8d3631f5fc49f568f766dbf5f9b2d9/research/ndu_completion_20261219/CURRENT_RESEARCH_STATUS_ZH.md)记录三个种子的九门筛选首次接受。其下界约在 $10^{-11}$ 至 $10^{-10}$，若干单情境指标下降。小的正下界可以说明约束可行，尚缺可支付通信、验证、训练和保留成本的实际增益。
