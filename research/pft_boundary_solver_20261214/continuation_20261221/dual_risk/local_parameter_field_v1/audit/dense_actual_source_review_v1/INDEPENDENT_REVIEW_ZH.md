# 固定 dense 实际验收：独立源码审阅

## 冻结结论

最终清单 **2e871024b4d64e62014826e27a2dd9b3f2d08c5ffb255006d5395d32a47f6eb7**、run.py **a09d881673e318227441379f990375317d7398f3bf7035b5a80274d43d8e9c73** 已静态审阅通过，未发现剩余阻断问题。已全文核对六份新源、协议和绑定的 runtime/evidence/observations 实现，并复核最终 pending 差异。没有执行测试、抽样、模型、拟合或读取真实候选/未来数组。

入场绑定12份源、7份输入及2份候选归档。原 dense_stored 科学失败保留；唯一归档 dense_mixed 的数组 SHA、缓存门、固定中心/半径、原任务及 G18 有理结果被核验。模型/head不安装新权重；新场使用实际 F32 hidden、完整父logits、F64 gain/vector/add及一次F32输出。通用场仍受已审算术合同限制。

## 抽样、生成和完整词表

固定语料按原字节严格UTF-8解码；长度/SHA/Git blob与tokenizer身份核对。64次 secrets.randbelow(N−128)+128 对合法标签位置均匀有放回；重复、历史重合及支持命中均不筛除或替换。完整有序样本列表由 write_new flush/fsync 后才 load_model。旧六面板仅回归，新64为一次有限面板；不读或拼旧5092，不作新的总体 .01 置信主张。

每行全部50304列父/候选logits、真实标签、hidden、上下文或实际前缀及路由均保留。dense不使用旧28列冻结重建。原28风险与新增完整词表风险分别计算；96行合并权重64/32及half-mean-squared中的因子2正确。真实标签可以在原28列之外。

teacher按固定目标前缀测路径，原门.95保留，.951仅诊断。复用 free_greedy 不接收目标序列，只依实际edited argmax追加输入，到EOS或33步停止后才比目标；info按动态键合并，与dense gain字段兼容。

保护完整logit漂移≤1e-5、最大绝对NLL变化≤2e-5、top1不变；原28及full旧96风险均≤2.5e-5；各旧/新面板mean ΔNLL≤.01。门外位模式、实际振荡≤G18和完整证据另设门。执行结束或退出码0不等于科学通过。

## 计数与异常

旧六面板304行、teacher33行、新64行，基数401。旧批16共19次、teacher33次、新面板逐行64次，模型基数116；输入token基数51856。故模型116+Lb+Lf、行401+Lb+Lf、field8+Lf/401+Lf与两条greedy前缀等差和均正确；固定循环最多182次模型、41次field。540秒软观察/600秒外层、2CPU/2GiB/nice15及512MiB证据限制须由实际平台回执确认。

初版的具体留痕缺口是：sequence成功会清partial，field成功不记failure_arrays，后续metrics/保存失败可能丢失已返回数组。最终run在返回后立即持有pending的hidden/父/候选/标签/上下文或前缀/路由引用，成功保存后才清空。7面板、teacher及两greedy全部覆盖。异常时并入PARTIAL_FAILURE，记录阶段、数组身份、raw_arrays_retained；保存失败仍明记failure_retention_error。helper内部未正常返回的异常继续用原partial/timer/rollout。没有补造不可返回或硬杀前未落盘的数据。

finally分别核对全部父tensor、backbone、路由/梯度元数据；变化时恢复再核对，原失败不转成功。系数/几何及源、输入、候选、模型和已使用语料前后身份均核验。公开输出白名单和已知私有路径清理明确，大数组只声称保留执行主机。

最终修补只改run留痕；其他源/输入/候选、数值门与计数不变。静态接受不预设实际teacher、自由生成、保护、有限面板或成本通过，也不推出历史权重恢复、全模型训练、总体新保证或去中心化速度收益。
