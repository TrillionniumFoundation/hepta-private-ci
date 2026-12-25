# NumPy 整数 JSON 边界的六例固定回归

本回归仅解决已经实际发生的序列化错误，不重复31/71区间资格、不导入完整候选、不运行Torch、模型、NPZ、q+或提案。固定ROG原CPU解释器、NumPy2.3.5；H直接拥有单进程，30秒/CPU100%/512MiB/nice10。原失败source/run保持不动；仅新建v2/json_regression_v1输出。

执行前按源码中PINS核v1 law_validation、interval_math、cache_io原字节及补丁新SHA。只AST提取float_evidence、exact_record和原Journal；layout提供相同精确输入转换的显式fixture，interval为[0,0]fixture。这不检查完整树布局、CE或曲率正确性，也不把fixture结果当新完整科学资格。

固定6例/30命名检查：四条精确law分别为(1/2,1/2)、(1−2^-1100,2^-1100)、(0,1/2,1/2)、(1−2·2^-1200,2^-1200,2^-1200)，期望计数0/1/0/2。每例核旧np.int64、旧严格JSON拒绝、新原生int、新精确计数、其余字段全同、严格JSON往返，共24检查。

第5例给metric NaN，旧/新均须ValueError，2检查；第6例用原Journal，np.int64与NaN仍分别TypeError/ValueError、拒绝行不落盘、合法原生int行逐字正确，4检查。没有default=str或宽松encoder，也不合并非有限值。

原源首末SHA相同；完整6记录与首失败/部分记录、runtime版本和成本保存。mkdir/导入/最终IO本身可能失败，真实H退出/stderr负责这些边界，不能承诺任意失败都有RESULT。仅一次固定功能回归，不自动扩例或改阈值重跑。完整scalar v2科学仍由root另行发布和执行。
