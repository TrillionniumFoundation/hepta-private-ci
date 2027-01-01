# 原 R2 ELF 的真实 64 步串行历史：实际结果

## 完成了什么

唯一冻结历史门已正常结束，权威外层 **exit 0**、stdout 374 字节、stderr 0，输出完整且持久；失败文件明确不存在。原执行包含 **1 次 seed、64 次实际原生更新、1 次 T64 后拒绝**，共 **66 次 native / 66 个原子进程**。它生成并保留了 65 个实际成功帧以及 263 份完整捕获缓冲区，总捕获量 2,424,944 字节。

每个更新的状态参数逐字来自上一步原进程退出后捕获的输出。已有 65 份独立 Fraction 前缀只进入期望值和比较，不作为更新输入。最后一次请求直接以实际第 64 步输出为输入；原图返回 10，完整输入状态与预先 marker=1 的整个输出缓冲区保持不变。没有重新生成 oracle、改变模型或观测，也没有重新编译、启动 VM 或采用新代码。

本次保留每个原请求、输入帧、控制字、模型、generation、cursor/sequence、nonce、实际返回帧和父进程单调时钟观察。每条边的意图持久化、原请求捕获、原调用返回、全缓冲区保存和边记录 fsync 都有可复核次序。该审计链是保存件的一致性关系，不是签名、现实观察时间或业务权限。

## 独立原件复核

完整原 ZIP 为 5,135,474 字节，SHA256 `fe0cbc4740b070664d25ca3900e476ea9a2fc8185b2447329cc8474489c6aa0c`，共有 738 成员。737 个 payload 的总长度为 9,620,603 字节，全部原 SHA、完整字节和 ZIP CRC 已读回核对。

[readback_native_history.py](readback_native_history.py) 只读取保存的旧准备 ZIP、本次原 ZIP、原外层终态和原结果；未导入候选、compiler、VM 或 native runner。实际 **2,139 项检查全部通过**，包括 263 份全缓冲区、64 条相邻实际状态关系、66 份原请求和 stdout、全部返回码、原始输入只读关系、旧 marker 拒绝保留、逐边身份与先后次序、全部进程组结束、原源码和输入不变。完整复核结果见 [SAVED_READBACK_RESULT.json](SAVED_READBACK_RESULT.json)。

最终实际帧 SHA256：`3923d900f7626364c021d68177c63d68b6a275f02a42be6e9869ab01cc5bf273`。

## 成本与执行次数

以下数字机械读取原 `RUN_RESULT.json` 和 `COST_OBSERVATIONS.json`，没有重跑取最好值。

| 项目 | 本次实际观察 |
|---|---:|
| 原 native 调用内计时之和 | 64,324,042 ns |
| 66 个完整原子进程 wall 之和 | 5,770,053,169 ns |
| runner 到结果写入前的区间 | 9.795556586001 s |
| 父进程 user / system CPU | 4.178597 / 0.311956 s |
| 子进程累计 user / system CPU | 4.466685 / 0.44195199999999996 s |
| 父进程峰值 RSS | 48,208 KiB |
| 子进程最大 RSS（不是总和） | 41,076 KiB |
| 新编译 / 新 VM / 新 oracle | 0 / 0 / 0 |
| 原 `run_native_batch` 事件 | 66 enter + 66 return |

权威外层 status 没有完整命令时长字段，因此不把结果写入前区间称作总 wall。子进程 wall、native 调用计时、CPU 和归档开销不能互相替代。早期一条人工进度消息误抄 child wall 为 6,581,416,521 ns，已明确更正为原件的 5,770,053,169 ns；两份原 JSON 从未改变。这里没有性能优越性推断。

## 保持的身份与边界

使用原 R2 Core/source/image：source `a43572787cc9d2d1830befbf4603941106e6ce673c6b0947a40eaa91d711a510`，canonical Core `d71b8c398542838e644249282be1e51c214ea1b2d39def5912d8b59351458e44`，ELF `ae8bb3b9e9fb3597aeb64a5063799e50e4d8ca1f030a19a0b942422d9d81d7c1`。6343 个 compiler 源文件及 1072 项运行依赖清单保持前后身份；新门使用原先已经通过的 ABI，而未重验或重发射。源码和输入后验守卫位于归档前；归档后再次核的是原 runtime 产物树。

本次只覆盖 uniform 先验、64 次固定负号观察这一条已冻结序列。它不是 64 个独立任务样本，也不是全部输入字符串或全部先验的证明。原调用 API 为单例完整 buffer capture，因此 66 次调用使用 66 个受限子进程；它没有证明持续业务进程或冷恢复 owner 的连续性。

原 buffer 的内存寿命管理和数值链不能替代 Cell/Agentd 的观察来源、原 journal commit、writer epoch、source frontier、取消与绝对截止。业务 owner、发布/采用和真实任务收益均未由此门赋予。offset 136 是消费当前观察前的预测；T64 后下一次只读 forecast 仍不受本图支持，不能把拒绝请求解释成提供该能力。

## 历史冻结件

[HISTORY_PROTOCOL_R0.json](HISTORY_PROTOCOL_R0.json)、[HISTORY_INPUTS_R0.json](HISTORY_INPUTS_R0.json) 和 [SOURCE_INDEX_R0.json](SOURCE_INDEX_R0.json) 保持执行前原字节。它们的未执行字段描述冻结时点；当前实际状态由本报告及 [PUBLIC_NATIVE_HISTORY_RESULT_R0.json](PUBLIC_NATIVE_HISTORY_RESULT_R0.json) 接续。私密完整原件单独保存，不把账户路径、作业身份或原始进程记录放进公开源码仓。
