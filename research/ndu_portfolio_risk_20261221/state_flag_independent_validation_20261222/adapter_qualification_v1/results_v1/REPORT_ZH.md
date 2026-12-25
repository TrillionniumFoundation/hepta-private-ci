# 固定 MNIST 适配器：19例/31检查实际通过

原任务 1a2a25f7117-d253-120a2 实际succeeded/exit0，stdout58B/stderr0B双EOF，完整durable/confirmed。源码发布 93cb514f5422f097367c66ad4426767fc1995593。
格式13例15检查、面积3例5检查、污染3例11检查全部通过；调用read_pinned/area_targets/fixed_corruptions为13/3/4，成功返回2/1/2。源码、适配器及432个选定运行时文件首末一致。
main到RESULT前的elapsed_seconds=0.9596197919454426；这不是模型性能基准。资格包含0模型forward、0训练、0真实MNIST读取；后继真实数据转换另行记录。
参考面积用Fraction预先计算，完整640000个F32输出字一致。两次污染全部10000行的x/id/sigma身份相同，保留第一次完整数组及全部13份合成gzip。重复性与结构检查不等于随机分布证明。
qualification_full_results.tar.gz保存21个原文件，含原manifest、两份运行时身份表、19行原记录、全部几何/污染数组；没有删除拒绝例。公开摘要不含H私有能力值，原完整H记录另存。
