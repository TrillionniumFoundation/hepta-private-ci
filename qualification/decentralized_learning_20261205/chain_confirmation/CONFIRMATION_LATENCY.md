# Chain 原 4 秒 confirmation 的计费与执行路径诊断

**原门仍失败；本分析没有更改截止时间、16 workers、CPU 配额、通过条件或生产状态。**

固定源码：`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`；原 CI run：`43729710156`。三个 ZIP/report 都在计算前重新核对 SHA256。

## 实测结果

| 原 job | 无攻击确认延迟 (秒) | 压力下确认成功 | 压力下已接受 History 页 | 已分离的按时 CPU 小计 (ms) | 剩余页基线 CPU 条件估计 (ms) | 小计加剩余估计 (ms) |
|---|---:|---|---:|---:|---:|---:|
| protocol-contract | 3.208802 | 否 | 1/7 | 730.625 | 474.839 | 1205.464 |
| cross-arch-x64 | 2.799224 | 否 | 2/7 | 721.982 | 349.538 | 1071.519 |
| cross-arch-arm64 | 1.805063 | 否 | 5/7 | 729.306 | 不把已执行的失败页重算 | 不作该推断 |

原父组为 `/sys/fs/cgroup/trnmponpublic.slice`，root 所有，`cpu.max=25000 100000`、`cpu.max.burst=0`。4 秒的名义稳态预算是 1 秒 aggregate CPU；实际窗口需考虑 period 对齐与内核记账，不能把 1 秒当成精确测得的硬上界。原报告没有每个压力阶段首尾完整 cgroup CPU 样本，不能从全任务 before/after 推造它。

小计只包含可分开的实际 CPU 区间：攻击/Head/Submit/History 的调用线程、独立导入、已经返回的 server dispatch、已经结束连接的 reactor I/O。Host CPU 嵌套在 Work/导入中，Work 嵌套在 dispatch 中，均不再次相加。服务 observer 的时钟起点早于测试 epoch，采用其原始 4 秒 cutoff 会保守遗漏一小段开头偏移。未观测开销与失败/跨窗片段不填零来宣称完整 CPU 总账。

两个 x64 的“加剩余估计”假定保留已观测攻击处理量，并让尚未处理的页沿用同一次无攻击基线 CPU 成本。这个条件估计超过名义预算，说明当前调度及成本有明显压力；它不是所有可行调度或所有算法都不可能在 4 秒内完成的证明。改变调度可能改变已完成的攻击工作量，而 16 个客户端提供压力仍可保持。

ARM 的第 6 页已在截止前完成 native Work/执行/commit，约在 3.998230 秒完成 commit，但 epoch close 跨过 4 秒，整页最终返回 `PUBLIC_REQUEST_DEADLINE`。第 7 页尚未尝试。因此不能只修掉 0.838ms 的最终超时便宣称 7 页确认已经完成，也不能把第 6 页当成从未做过的完整验证再累加。

## 1,099 次检查究竟是什么

每页只有一个真实 packet（第一页 49,709 B，其余每页 49,508 B），七页共 346,757 B；这是同一组七个有效工作证明的两次运行。对 N=64、R=8 的正常 noise 序列，一次完整 W1 的回调为：256 次 Noise、328 次 MatrixRow、512 次 TranscriptTile、3 个阶段边界，合计 1,099。它们是一次证明的实际工作边界，不能误称为重放了 1,099 次完整证明。

固定 `history_import::verify_history_work` 在每个边界进行 deadline、当前 Host、实际 CPU 检查；原 main 已移除了部分无工作间隔的相邻重复 Host 读取。完整 Host 检查逐次重开 boot ID、实际 thread cgroup、父目录及五个限制文件，并完整读取到 EOF、验证类型/所有权/权限/最终路径。短内容且无 EINTR 的普通路径约为 37 个文件系统调用/检查，即每页约 40,663 次、七页约 284,641 次；这是由固定代码导出的普通路径计数，不是原 CI 的 strace 观测。

| 原 job | 压力页 Work CPU (ms) | 其中 Host CPU (ms) | Host 比例 | Work 其余 CPU (ms) |
|---|---:|---:|---:|---:|
| protocol-contract / page 1 | 83.253 | 79.284 | 95.23% | 3.969 |
| cross-arch-x64 / page 1 | 62.725 | 59.791 | 95.32% | 2.934 |
| cross-arch-x64 / page 2 | 65.379 | 62.315 | 95.31% | 3.064 |
| cross-arch-arm64 / page 1 | 31.240 | 29.570 | 94.65% | 1.670 |
| cross-arch-arm64 / page 2 | 31.945 | 30.232 | 94.64% | 1.713 |
| cross-arch-arm64 / page 3 | 31.704 | 29.958 | 94.49% | 1.746 |
| cross-arch-arm64 / page 4 | 31.314 | 29.615 | 94.57% | 1.700 |
| cross-arch-arm64 / page 5 | 31.224 | 29.539 | 94.61% | 1.684 |
| cross-arch-arm64 / page 6 | 31.231 | 29.550 | 94.62% | 1.680 |

这些固定 W1 路径本身同步执行，未在 Work 区间启动独立 worker，因此这里可比较嵌套的 Host/Work CPU。其余 CPU 仍含计费、回调与观测开销，不能全部称为纯矩阵运算。即使把它全部消除，收益上限仍远小于完整 Host 成本。

## 调度及可复用事实检查

全部七个诚实 Submit 都已经成功确认接收，之后独立 Node 才开始逐页导入。该 Node 是 `Owner::Exclusive`，没有与 receiver 共享 Node mutex；不能把它的 Work wall 时间归因于 receiver writer-lock 排队。每次第一次导入约 0.4 秒 CPU reserve 等待是真实的冷启动计费行为，后续页的该等待接近零。

三次压力服务的 mutation CPU refusal 都是 0，结束时仍约有 1.99 秒存储 credit。其服务级 CPU 池并未耗尽；所有攻击客户端、receiver 与独立 verifier 仍共同竞争同一个 25% kernel 父组。相互独立的账本与 CPU 池并不能制造更多物理 CPU。这是原场景中的角色与调度成本问题，不是可以提高 refill 或多发 reservation 来解决的余额问题。

原服务已安装有界负证明缓存，重复 Transcript/Product 失败不会简单地每次全量重放。独立 verifier 的空 ledger 没有该七个有效 packet 的本地接收事实；把 receiver 的成功标志直接当作独立验证结果会改变信任边界。Context/owner/commit 检查保护不同阶段的本地状态，不能从名字重复推断它们可以移除。当前未找出能够解释数秒差距、同时保持现合同的安全重复计算删除。

攻击线程全生命周期 CPU 减去其全部 RPC 计时区间，尚有约 60–82ms，包含 packet clone、记录 JSON 与 request digest、循环等。`compact_pressure_call` 在每次调用后重新序列化约 99KB request 并计算诊断 digest。这是已定位的额外观测成本，但该差值不是单独测得的 JSON 成本，也没有把它从原 gate 的真实 CPU 用量中扣除。

## 已执行的短微实验

独立 ai395 路径比较 std Metadata 与 rustix fstat/statat。两臂均 fresh open、完整 EOF，并比较同样的 inode/device/uid/mode 字段；strace 的单迭代总调用数同为 58（含相同进程初始化），只改变 7 次 metadata 的 syscall 类型。三对各 1,100 次观察中 std 为 12.564/12.338/12.615ms CPU，rustix 为 12.181/12.689/11.588ms；存在反向配对，不能解释原 4 秒失败，未采用性能补丁。

首次 release 编译与全部测量总 wall 2.592695 秒、子进程总 CPU 2.000584 秒；测量本体约 73.975ms CPU。0 GPU、0 服务启动、0 cgroup 修改。实际微实验 `cpu.max=max 100000`、kernel `7.0.0-38-generic`；它没有原固定父组，不能把跨主机时间差当算法收益。源码、顺序、全部输出、strace、HOST 与 RESULT 均保留在 `metadata_probe/`。

## 当前结论与下一次可证伪实验

原 4 秒 gate **OPEN / FAILED**；该结论未被 Python 分析或微实验覆盖。下一次 native 对照应在原固定父组上执行同一场景，并增加每阶段 kernel usage/throttle 首尾读数与低频外部 profile；不能用未配置 parent 的普通执行、不同硬件结果或 user cgroup 冒充该 gate。四个已只读检查的可用 host 均无该固定 parent，当前没有已验证可用的原 CI runner/admin scope。

可继续验证的工程方向是减少记录路径的重复序列化、以及为独立验证和网络压力定义不依赖 caller 身份的公平 CPU 调度。但应先证明原输入/认证/每个 native checkpoint/真实 CPU debit/16-worker offered pressure 均保留，再做一次原场景对照。没有把这些设计设想写成已完成修复。

自包含复算：`python3 analyze_confirmation_budget.py`，读取包内三个原 report、原 Host/构建记录并核对冻结 SHA256。完整归档核对：另从 GitHub 下载三个原 ZIP 到 `originals/artifact-{id}.zip` 后执行 `python3 analyze_confirmation_budget.py --verify-zips`；该模式还逐字节验证 ZIP、原 test 与原二进制 SHA256（不执行二进制）。本次两种模式均实际完成。脚本不执行 Rust、模型或网络请求。
