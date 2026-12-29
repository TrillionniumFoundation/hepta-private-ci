# 有界 HIA 权重投影核

实际源码见 inputs/canonical.core.json：1 函数、1 块、11 操作，ABI 为 cell_projected_edit_u32(u64,u64,u64,u64)->u64。

它计算 clip(weight+positive-negative,0,upper)。四个 checked subtraction 先限定 0<=weight<=upper<=2^32-1，正负步长各不超过 2^32-1。合法和小于 2^64；先减 min(weight+positive,negative)，最后才做上界投影，所以大幅正负更新可正确抵消。

本次四项实际检查均返回 proved：Core admission、同一 Core 的自反行为等价、完整编码重推、independent_safe_core_machine_validation。最后一项绑定实际 Core/object/ELF，在声明的 unsigned scalar acyclic profile 及调用者、loader、检查器假设下建立全输入返回/终止对应。它不扩展 signed/borrowed-buffer/loop profile。HIA direct codegen 使用已记录的 linker，没有 LLVM codegen 或外部 assembler。

冻结 workload 有 500 条合法返回、12 条越域 trap，共 506 组唯一参数。baseline 与 candidate 使用同一个 ELF，原 evaluation_receipt.json 确认完整计划、报告和进程终止；outcome=unchanged，net_optimization_benefit_proved=false。结果不证明加速、全 stem 或 RSI 收益。未执行 slot adoption，外部模型与发现成本保留 unknown。

Core SHA256：fc9ccc742cee8bd12e4f962d8eba7f1add1d078647e76afbd748ce3899ad9d27。
native.so：13728 bytes，6538729a9b496df07653e073ff16a0f86d7e2c6c5b576be528321457baf03cc6。
native.o：1368 bytes，9838ea55100463cbff6b18386706e79becf56c4f473901a7e300c66e47b86fdb。

同一整数尺度上，对宽度 b-a<=2^32-1 的区间 [a,b] 使用 weight=theta-a、upper=b-a，即得到 clip(theta+positive-negative,a,b)。完整 i32 区间可表示；宽度为 2^32 的对称闭区间不可。资格迹、调制信号、信用分配、浮点量化和生产采用不在此原语中。

本地执行环境离线后，本组17文件从完整保留的工具响应恢复到 ROG 独立目录；原 SHA256 与 Git blob 身份均核验，未重跑科学实验。详见 RECOVERY_MANIFEST.json。完整 measurements/cost-ledger 的保留身份在 evaluation_receipt.json；薄消费者及后续文件按各次提交记录范围。
