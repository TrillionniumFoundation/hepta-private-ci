# 额外四种子 GPU 分配结果

[调度记录](resources.json) 中 eval7 至 inspectG8 对应[同斜率曲线对照](OPTION_RESULTS_ZH.md)的独立 T4 计划，源文件摘要 f36bf506b6c22ab06551d28c9a4435a38a654cbcb4937d82da51da231df43232。三项 Kaggle 观察均未满足提交条件，Colab 候选通过预检后，实际分配状态未知。沿同一请求核对八次，最后在美东时间 05:26:43 返回 REJECTED 及 ALLOCATION_ABSENCE_RECONCILED，明确禁止重放。没有获得实例和 GPU 计算结果。表中的 20 个主机模型独立使用冻结的主机种子。此前[首轮 T4](BYTE_ZH.md)和[原生 CUDA](FUSED_ZH.md)有各自的产物与设备凭据，不能用来填补本次空白。
