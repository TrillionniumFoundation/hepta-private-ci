# Readout-transfer V1：已观察的成功测试

实际 detached 基线316a1cec / tree42c6e4c2，冻结16源码与测试后逐SHA相同；完整原源码包6c24a4e7已保留。

- worker-host新增3项首次PASS，183 skipped，含编译221.570724601秒，Nextest7.170秒。
- neuron受共享genesis hook影响的Temporal3项首次PASS，394 skipped，含编译11.988029294秒，Nextest0.014秒。
- 8次实际affine/FinalUse执行，11类目标拒绝，完整状态继续、双时钟、source cold fence、sequence1、acknowledged loss及完成retry均有实际断言和输出。
- 原provider4+5和旧HCSN数值未重跑。

TEST_RESULTS保留完整已读执行记录；PREFLIGHT保留协议、baseline和16源身份。raw_receipts保留实际H launch/read返回，未拿计划替代执行。

LOG_COVERAGE明确逐日志覆盖：Temporal stderr完整2657B已按原SHA验证；worker新3项仅取回末12000字符，含全部新测试输出，不是56553B完整编译stderr。缺失原日志未被重建。完整原件仍在ROG的cont3-readout-transfer-v1-evidence目录。

规范化原job1a2cac5ae9b-13a23-20cd已启动但终态UNKNOWN；H MCP通信超时后没有换key、重启或重跑。必须读取原作业及既有输出才能确认fix/fmt和最终源码，不能用当前资料补成PASS。

范围为W=4、1层，手工readout、测试issuer/校准、真实provider与文件owner。cold不是新进程。genesis可克隆，不是全局一次性owner许可。Agentd生产消费者、live readiness/route CAS、learned-head收益、HIA ELF provider接线和RSI均未因此闭合。provider latency/RSS不是全请求总成本。
