# 真实 decoder 共享路径预算：一次冻结验证结果

科学源固定为 `fd41e5ea767427efa7aa35f2142b5c1f0226b216`，执行请求与根审阅固定为 `9afa63dabdfba8d12478efb33f35a97cfea3f728`。2026-12-18 11:51:14.272073–11:51:35.949293 UTC，仅执行了一次 HeptaRuntime desktop 请求 `ndu81f0-real-owner-fd41e5ea-v1`，job `1a288fdec12-774e-52b7`。原生请求摘要为 `088182c9dfd4e9df9417bf808af2c38a4bb17920923ab4e8c1e2b8c88727be3b`。最终原生状态为 succeeded、exit 0、输出完整且持久化；科学结果 complete=true、failures=[]。证据分别见 [原生最终状态](execution_v1/NATIVE_STATUS_FINAL.json)、[外层结束回执](execution_v1/END.json) 和 [科学结果](results_v1/RESULT.json)。

## 实际闭合的接口缺陷

原来单个 TerminalAction 实例的 closed 状态不能独立约束同一逻辑路径的新 wrapper 或恢复 cursor。此次把两个不同恢复 cursor/wrapper 接到同一进程内共享 owner，再在原始 decoder 入口接到独立 LinearMeter。三个注册情景符合预期，三个实际路由的 owner entered/completed 与独立 meter 均一致。

| 注册情景 | 继承旧前缀调用 | 本次实际进入/完成 | owner 终态 | 实际输出 |
|---|---:|---:|---|---|
| paid_terminal，prefix 7 | 14 | 2 / 2 | closed | 与冻结旧终端输出逐字节相同 |
| post_validation_failure，prefix 7 | 14 | 2 / 2 | failed | 已复制且保留的实际输出与旧输出逐字节相同；随后触发预注册验证异常 |
| identity_terminal，prefix 25 | 50 | 0 / 0 | closed | 与原 endpoint 张量逐字节相同 |

第二行是协议规定的验证失败情景，完整异常栈保留在结果中。其 legacy terminal 已完成，而共享 owner 保留原状态标识、把 revision 推进至 2 并关闭为 failed；已进入且完成的两次调用仍占预算，没有退款。该情景检验的是**模型成功返回后的提交验证失败**，没有声称模拟了 decoder 内部错误、进程崩溃或任意异步中断。

十项边界拒绝均没有新增 decoder 调用：初始 terminal reserve 不足一次；每个情景结束后的 alias finish、再次 restore 与同路径重新注册各一次。原始 forward 已恢复，权重与 RNG 均未改变。[完整入口账本](results_v1/EXECUTED_LEDGER.json) 保留原始 branch trace、Linear 调用和实际工作量；[模型及输入绑定](results_v1/MODEL_BINDING.json) 保留本次使用的旧资产身份。

## 实际成本与原样保全

此次新增物理工作量为 **4 batch NFE、32 sample NFE、2,195,718,144 Linear MAC**。表中的 14/14/50 是各独立注册路径从既有资产继承的历史预算账目，不是本次重新执行的调用，不能与 4 相加后当作新增工作量。科学进程 wall 20.727283 秒、CPU 17.885935 秒、peak RSS 716,873,728 bytes；外层 wall 21.671545 秒。运行采用注册的原 Linux CPython 3.12.3 / CPU Torch 2.14.1+cpu venv、单线程与 4 GiB 上限。这里只报告一次运行，没有横向吞吐或速度改进结论。

[OUTPUTS.npz](results_v1/OUTPUTS.npz) 为完整取回的 69,110 bytes，文件 SHA256 `797e54f3c0f52b0943c746b87e660698f47d1e9f4b6f7d20bbe782ae79a6c190`。三个数组均为 float32、形状 [8,768]；本地只读取回审计重算全部数组摘要，分别匹配注册旧输出，包括预期失败路径。该审计不调用 decoder、不拟合、不重复实验，见 [取回审计](execution_v1/RETRIEVAL_AUDIT.json)。

五个新科学源与六个旧 equal-NFE 源的执行前后身份相同；旧协议确为最终 `63c8b045b4478c9899cd1198a450214af02670c4` 下的 `8202689a0e242e1503a00399369aca77b9e52fa9`，没有使用此前被审查纠正的草稿。[SOURCE_BINDING](execution_v1/SOURCE_BINDING.json) 和 END 保存身份。原始 stdout/stderr、START、DISPATCH、原生 start/status/read 及读取分块版本均已保全。一次原生 status 和一次 NPZ 尾块读取遇到连接关闭；之后只查询原 job、按同一文件版本续读，没有再次 start 或重跑科学，见 [读取日志](execution_v1/RETRIEVAL_LOG.json)。

## 本结果的边界与接续工作

本次闭合的是**同进程、同原模型、串行 decoder 路由**的终端共享预算接口，以及恢复 wrapper 的重复消费、终端关闭和提交失败不退款。它没有实现跨进程持久 journal、崩溃恢复或不可信 Python 隔离，也没有把任意恢复文件认作预算权威。已继承的旧前缀资产仍按冻结 admission 的身份验证；本次没有重算这些前缀。

本次训练、encoder、CLIP 和新噪声调用均为零，未计算内容质量，未训练全模态大模型，也未把单路径 terminal adapter 说成多路同时 Merton allocation。后续仍需把共享 owner 接到受控 continuation 与 controller 的真正决策路径，在动作发生前保持 terminal reserve，并验证多个合法 continuation 后的状态版本、实际预算、物理时间和终端输出一致性；跨进程保障需要独立实现和故障证据。
