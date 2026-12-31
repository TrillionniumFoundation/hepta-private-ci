# PinnedSliceReader R2 有限资格冻结协议

候选固定为8636B / d03a306535a53fdeefa999fdb7126a12210b41717b5495e80caaddecfa789812。状态为未执行；只有根对最终计划SHA和Library原件明确批准一次运行后，才可启动。失败保留，未知不换目录重派。

独立参考只用标准库struct/ast/zipfile，不导入NumPy或候选。small64/span6000/cold128预期载荷是固定二进制有理数的F32字节，原writer仅封装1024B上限chunk。完整独立预期不由候选输出产生。

八组依次验证：①零fetch初始化、选中块可用、cache命中、返回值/统计副本、只读身份和关闭；②跨块/全slice/空末端slice与1024B LRU；③错误manifest pin/重复键及7个非法范围/名称；④missing、short、long、wrong bytes、bytearray及失败成本；⑤头、finite、nonzero拒绝，另明确partial成功但full聚合摘要拒绝；⑥第二块失败保留第一块及显式修复后的单缺块读取；⑦同/跨线程回调read/statistics/close立即拒绝；⑧两份原NPZ的readout-only投影和旧块混入新manifest拒绝。

计划直接调用数见CALL_SCHEDULE_R2.json：20构造尝试/18返回、35 read尝试/15返回、66本地软件fetch。3原writer、1原reader构造、1显式full负控。仅一个daemon线程，join各最多1秒；未回收不得success。各场景成功计数不在执行前写成PASS。

两原NPZ各156744B，MODEL0 SHA04574b932add5c475461c54cb873df410a9cf73c3c6962adcb1e61ad13601d05，MODEL1 SHA759766690b83bbfb42032e7a2cb7a406ad1a47ee7eacfa1a455ac80cb2b5b4b2。仅readout F32(28,71)作投影，[8,70]由0变1/16。19 F32+2 F64、其余20参数数组完整保留；不降精度、不称全模型转换或新模型收益。

原_open_regular仅在一次constructor观察中计read()返回字节并finally恢复；不是disk/wire或TPS。R2每次扫描该tensor全部m个chunk描述符，包括空slice，元数据CPU仍O(m)。cache/result上限不涵盖Python对象、NumPy临时buffer和provider分配，不是整个进程RAM限额。

根提供run_once_r2.py。固定7输入、单进程、无子进程/网络/模型；单CPU、BLAS1、AS1GiB、CPU15软18硬、默认SIGALRM30秒。FSIZE16MiB与总产物16MiB后验验收不称磁盘配额。硬超时可能只有部分原件，真实tool终态另取。Python3.12.16/NumPy2.3.5观察与原解释器pin保留，不称机器执行测量。

成功须7输入前后相同、8组完成、固定调用闭集符合、全部检查通过、无剩余线程/cleanup错误、原tool退出0。保留CALLS.jsonl/JSON、每次返回READ_NNN.bin、SUMMARY、原输入守卫、stdout/stderr、runner终态与完整输出清单。partial读取不替代full可用性、授权、当前租约、采用、自然收益或普通Owner接线。
