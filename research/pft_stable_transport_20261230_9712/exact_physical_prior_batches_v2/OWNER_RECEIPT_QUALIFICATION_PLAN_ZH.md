# 必要接口资格

只做原正常 producer 与新 consumer 的标准库互通和拒绝核对，不重跑 q40、真实 B、矩阵或模型。使用固定1c300b...模块的 attestation() 生成输入before/after，resource字段用明确标识的fixture构造并先通过原 verify_resource_receipt；这些字段不算实际云资源观测。

检查完整五输入匹配、八个实质绑定/资源错误的拒绝、正常after唯一字段转移及异常after拒绝、真实文件读取和symlink/hardlink拒绝，以及缺预先冻结runtime的拒绝。源/协议在执行前固定，CPU5/6秒、AS128MiB、wall10秒、单核nice15，零NumPy/Torch导入。资格只覆盖该范围，PID/starttime与真实rlimit链没有由人工fixture证明；实际科学入口必须先通过其真实进程核对，否则在Gram开始前拒绝。

内部成功不授予科学完成，正常allocation、外层normal terminal、原输入after、resource/source/router contract仍需独立复核。四个真实批次没有因此启动。
