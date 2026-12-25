# Dec12 HCSN 研究线的限定独立复算

日期：2026-12-13（America/New_York）。源码固定在 `1936e7e39c4f7ad82e2cb064086b5a04b290747d`，研究子树为 `c814ec0d9aee13857def29b6d1fee9a07595e677`。运行目录为 `latest-source/experiments/hcsn_rollover_flow`。这份记录补充本轮仓库审计，**只覆盖以下四项检查**。

**四项均退出 0，stderr 均为空，运行前后该研究目录的 tracked/untracked 状态均为空。** 其中两项重新进行数值/有理数计算，两项核验旧 GPU 日志和重新生成的源码；没有重新执行 GPU 训练，没有运行全量 `verify.py`，没有把旧面板再用一次当成新的泛化证据。完整 stdout/stderr、精确命令、开始/结束时间、运行环境、源码 SHA 和日志哈希保存在 [latest_recheck_receipt.json](latest_recheck_receipt.json)。

## 1. 执行口径

实际解释器为 `/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python`，版本 3.12.16；NumPy 2.3.5、SciPy 1.17.0、mpmath 1.3.0。四项均带 `-B`、保留断言，不带 `--write`。BLAS/OpenMP 线程变量设为 1。命令独立并发，因此耗时仅表示本次核验成本，不是模型速度或独占 CPU 基准。

| 命令 | 退出码 | 实际墙钟秒 | 证据类型 |
|---|---:|---:|---|
| `python -B -m flow.check` | 0 | 1.6714 | 重新生成通道、计算逆映射、重新计算前反向数值方向导数 |
| `python -B -m sequence.panel_check` | 0 | 4.4205 | 重新生成 launcher/表/源码并核验归档分数、清单和汇总 |
| `python -B -m sequence.repeat_check` | 0 | 6.8037 | 重新生成源码哈希并核验归档重复训练比较 |
| `python -B -m events.feedback` | 0 | 16.1043 | 重新进行有理数表证书、根隔离、数值回放和有限差分，最后与归档比较 |

## 2. 这次真正重算了什么

### 连续双通道、逆映射与 BPTT

`flow.check` 重新调用双贴合解析通道，生成 Hermite 插值表，并在随机固定种子的 30,001 个位置比较表值和导数。随后对 HX、去 Call、去风险、leak、poly 五种模式重算指定轨迹的逆映射，并对 stats/flat 两种池化分别做输入、两个隐层矩阵、输出矩阵及联合扰动的五点方向检查，共 50 组。[核验源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/flow/check.py)

本次实测：

| 量 | 最大误差 |
|---|---:|
| K 表值 | 8.9569e-11 |
| R 表值 | 5.2347e-11 |
| K 的状态导数 | 7.0400e-8 |
| R 的状态导数 | 4.1222e-8 |
| 五种模式的轨迹逆映射 | 8.0491e-16 |
| HX、stats 池化的 BPTT 方向检查 | 4.6075e-11 |
| HX、flat 池化的 BPTT 方向检查 | 4.6646e-12 |
| 所有模式和池化中的最大 BPTT 方向检查误差 | 2.3887e-8，来自 poly/stats |

最后一类按脚本使用 `abs(numerical-analytic)/max(1,abs(analytic))` 归一化；表值/导数和逆映射是绝对误差。这些结果确认了当前固定模型、固定样本范围的插值、局部逆映射与输入/权重反向实现。解析函数同时用于表生成与采样参考，因此前四项是**插值一致性检查**，不能额外包装成对 HX 公式的独立推导证明。该检查也没有优化任务损失，没有求全部金融物理参数的梯度，没有验证任意长时间稳定性或证明比 BP 更快。

### 零延迟反馈的多解反例与条件修复

`events.feedback` 没有只读旧 JSON：它重新从解析构造与归档训练表哈希生成拼接表，针对 4,096 个分片以精确有理数检查节点接合、Bernstein 系数和增益界；重新隔离未限幅系统的四个根、平滑限幅系统的五个根；再用浮点前向求解器与偏置有限差分交叉核对，实际做 20,000 次反馈映射迭代，核验二周期、折叠点和两个半步的条件唯一性，最后才与归档摘要比较。[核验源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/events/feedback.py)

本次输出为：

```text
Verified critical gains, 4 raw roots, 5 bounded roots, and a period-two iteration.
```

这次通过应当强化的是：**连续、光滑与限幅并不足以保证任意同拍反馈单值或收敛**。在该指定协议下，减少时间步并满足增益界才有条件修复。不能把这项通过写成“任意连续反馈网络全局正则 blocker 已消失”。

精确有理数证书的对象是由浮点节点拼接成的具体多项式表；数值回放使用该表的求解器。它不是对所有金融参数、原始无近似 HX 连续解析函数或任意连续时间反馈系统的全局定理。此次默认入口只打印通过摘要，receipt 没有冒充保存未输出的完整新根数组。

## 3. 哪些只是历史证据一致性检查

### 同一检查点评价两个文件面板

`sequence.panel_check` 重新生成训练 launcher 的文本，检查 AST，重建表与 C++/CUDA 源码 payload 哈希；用有理数重算归档分数的排名、配对均值和 CSV。核验范围是历史 **92 个检查点标识、3,128 个模块分数、165 个记录的梯度方向（一个不活动）**。[源码说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/sequence/panel_check.py#L1)

本次重新统计得到：transfer 组按文件等权有 12 对严格排名逆转、按字节计权有 5 对；quote 组分别为 3 对和 2 对。该结果与旧面板敏感性结论一致。没有重训、没有重新读取完整 checkpoint 参数，也没有再次运行模型计算 3,128 个分数。

本次没有传 `--stdlib`，因此只验证窗口 manifest，**没有从匹配的 CPython 3.12.3 原始标准库重新生成字节语料**。当前执行器是 CPython 3.12.16；不能把本机版本与原语料视为相同。日志中的 FNV 标识只是归档标识，没有参数原始字节就不能重新计算其身份。

### 固定归约的可重复性

`sequence.repeat_check` 重新生成 atomic/fixed 两套 CUDA 源码，检查源哈希、日志结构与统计，重算 **64 次历史 fits、32 对历史 checkpoint 比较、660 个历史方向检查（四个控制方向）**，并确认生成的 `repeat.csv` 与仓库文件逐字一致。[核验源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/sequence/repeat_check.py)

该脚本没有启动 CUDA，也没有重新执行 `memcmp` 比较真实参数。历史日志里“固定归约 16/16 完全一致、原子加 16/16 不同”的统计在此次审查中自洽；**本次没有独立复现这个 GPU 训练实验**。同机确定性、跨设备确定性、吞吐与泛化仍需分别测量。

## 4. 仍存在的模型身份缺口

这四项通过不能自动连成“同一个模型从数学证明一直通到训练”的完整证据链：

- `flow.check` 使用 `flow/kernel.py` 的显式递推，`DT=0.45, EPS=0.12, CENTER=0.10`。
- `events.feedback` 使用拼接后的隐式表与 `implicit/cell.py`，`EPS=0.0135`、报价中心 0.05，并固定反馈观测协议。
- 两项 sequence 检查审查的是其历史生成器和日志，不是上述 CPU 检查模型在本轮获得的新训练结果。

这些分支设计可以各自有效，但迁移一个证明、数值界或任务收益时，必须同时固定模型版本、中心、时间尺度、积分器、表与观测协议。[显式参数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/flow/kernel.py#L5)，[隐式表与求解器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/implicit/cell.py#L40)。

## 5. 对 blocker 状态的实际影响

本次可以收紧的证据缺口有三项：固定双贴合显式模型的逆映射/BPTT 在当前环境可重新运行；零延迟反馈反例与限定步长修复能从当前源码重新计算；归档面板与确定性统计同生成器哈希及汇总文件保持一致。

随后追加了一项不同范围的实际复算：重新编译并运行固定 `theory/proof.cpp`，17 行整数区间输出与原 `proof.jsonl` 逐字节一致。独立回执、来源身份和固定外环与本轮原生核的域关系见 [INTERVAL_PROOF_REPLAY_ZH.md](INTERVAL_PROOF_REPLAY_ZH.md)。它没有改写本文件最初四项命令的回执，也没有新增 GPU 训练结论。

未被此次检查闭合的目标包括：完整新模型与原生运行时身份一致、实际 GPU 参数级复跑、原始语料字节复核、全物理参数/任意反馈的数学推广、全网免 BP、未见任务泛化、大模型与全模态预训练、云端执行闭环及能耗优势。这里没有出现需要继续扩大同一旧面板试验的具体新失败，因此完成这四项后即停止该核验范围。
