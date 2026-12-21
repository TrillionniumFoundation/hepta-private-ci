# 独立接收器 v3：修复 canonical 名称覆盖

v2 接收作业 `1a29843e8c7-d253-33d2` 已正常产生确定失败终态 exit 1，非未知执行。stderr 在最终 RESULT 出版时报告 `TypeError: 'list' object is not callable`。原 source 的顶层行281把 `canonical` 绑定为节点列表，覆盖行31的 JSON 序列化函数；不仅 finally 出版受影响，下一 context 的 reference 规范化也受影响。由于报告未成功写出，不能从 stderr 推断此前检查已经完整通过。

本修复只将行281、283、292的该列表及其两个引用改名 `canonical_ids`。源码增加12B，全部数值公式、标签、断言、容差、循环菜单、工作20CPU/35wall、累计24CPU/43wall和外层45wall均保持。科学模型、原科学37件产物、105输入和原生终态完全不变；原F32的13项失败继续保留。

新根目录为 `/home/qian-qi/HeptaRuntimeTasks/ndu-joint-f64-adjoint-reception-v3`，三个新文件119460B。新的INPUT仍56750B，只更新自身输出/源码/模板副本路径和新源码pin。251正常读取的文件字节相应增加12B至99878776；加stdin99935526B。旧根和日志不修改。v3是有明确源码修复的固定数据重新接收，不生成科学候选、不调用VJP、模型或优化器。

旧静态peer未发现这个名称覆盖错误，其原文保留。新peer须明确核三行差分及余下module级名称绑定；静态检查不是运行结果。修正版每次实际终态与产物仍独立接收，尚未运行时不预填成功。此前af9a5a5e7841fd8fce1489138de6f404383d6c43 PROCESS中菜单/预算pin仍指父包，现按修正版元数据重新绑定；旧草稿仅作历史保留。
