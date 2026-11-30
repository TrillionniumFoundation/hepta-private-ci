第 45 轮完成。只用末端标签从零写入两层共壁 put 网络，再做逐层有限前向更新，留出准确率从 **65.33% 提至 72.83%**，NLL 从 **0.71673 降至 0.68908**。同图端到端 BP、原始线性岭和调参平滑法的 NLL 均更低。同图 BP 在 **5/6** 个端点更快达到预设开发质量门。

证明并独立复算了固定旧锚在任意标签下的最紧有限步 NLL 增量界。一个更新的割线估计为 **0.03276**，低于 **0.035** 的门槛，完整双层重放却得到 **0.03606**。主续学守门法保护了三折旧锚，但旧新留出双门 **0/3**，利用旧输出响应搜索更新方向的探索性方法通过 **1/3**。冷复跑逐位重现了 **531 个数组**。

新增录音下载失败，本轮复用了已校验的 FSDD 档案，只有六位说话人。下一步最值得验证的是，在独立说话人队列上固定前向计算量和旧锚字节，检验跨层补偿能否稳定改善新任务并保留旧任务。

[研究报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0045/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0045/work/PROOF.zh.md) · [复跑命令](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0045/work/REPRODUCE.zh.md)