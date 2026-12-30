# V1执行前接口修正记录

V1 的七文件及 SOURCE_CANDIDATE_V1.json (412757ae030743416fae5d537776839c6d775616caee9c8b7375d361d5031c29) 保留在同父 progress_tail_cold_table_source_v1，0fmt/compile/solver。资格设计实际读取旧 tail_codec.py 后发现：旧 decoder 强制 center_point_calls=所有非线性 backups、geometric_nodes=旧逐状态递归计数。cold table 的真实统计不同，V1“旧ABI兼容”措辞不成立。

V2：
1. 新结果首行 HEPTA_PROGRESS_TAIL_TABLE_NDU_RESULT_V1，并输出 TABLE 真实统计；原 NUMERIC 不伪造为旧公式。旧输入不变。后续独立 decoder 源审前禁止 caller 接线。
2. 同一 counter 在完整冷建构造前后记录实际 cold 设置开始/完成量；失败未完成保持 None，总消费仍保留。此仪表不增加/重置counter或调用原核。
3. 修订理论/协议/集成文字，比较复用已资格的旧三 holding 图唯一新结果，不重复运行它们。
4. 数值文件 progress_tail_table_numeric.rs 逐字不变，7bb8f124e16bbeac29d165d0a1eb69d52325787fb5886f1e31fc7d93b9121497；原profile、h=1/64、1e−10、30s/1e7、root1e−8均不变。

本修订不说明数值或费用已经通过；0新执行，独立 tests/qualifier 继续 source only。
