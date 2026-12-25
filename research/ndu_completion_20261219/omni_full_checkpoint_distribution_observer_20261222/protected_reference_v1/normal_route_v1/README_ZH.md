# 正常 Colab 资源请求的实际结果

H `1a2a8bf5c22-d253-1dec1` 实际返回 0，完整、持久、终态确认与双 EOF；stdout 931 字节、stderr 0。完整原始输出以私有普通文件保存并全文回读，公开记录保留内容 SHA 和必要业务投影。

正常同账户入口返回 `runtime_ready`，requested/actual 均为 GPU/T4/STANDARD，原研究合同 3600 秒、128 MiB 单件、8 MiB 日志及 9f75cbf3… 摘要相同。但是 **owned_runtime=false、owned_kernel=false、runtime_submit_attempts=0**：入口选择了已有分配，并没有为本新任务分配独立 runtime。

这没有满足已发表的本轮 runtime ownership 门。当前尚未 bind、submit 或 run 模型，也没有修改、取消或释放该既有 runtime。接口 H0 不等于资源准入或科学任务成功。没有把该结果误报成授权失败、T4 不可用或 provider 拒绝分配。

下一步只读核对正常接口所提供的任务归属、空闲/共享语义及未派发记录的正确处理；同一研究的 LP 和 HIA 实现继续推进。原 UNKNOWN 5e 状态保持，本请求不作为重放它的依据。已构建和发表的载荷仍为 203001 字节、6ba463177336373732224602ea2599697942917c3aa0dd9b2f06d27cc2b35d78。

[ACTUAL_CREATE_PUBLIC.json](ACTUAL_CREATE_PUBLIC.json) 保存真实终态与资源观察。
