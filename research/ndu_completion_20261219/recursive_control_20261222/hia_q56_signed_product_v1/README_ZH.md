# Q56 HIA 整数叶与实际精确参考

本目录保存完整原 Core 源码、全域整数证明、原始执行入口及实际参考结果。源包中的 source_only/未执行描述是参考运行前的原始快照；当前结果以 ACTUAL_RESULT.json 为准。

一次入口完成319个乘积、42个区间、1737项检查，全部通过；记录33123次计数操作、最高128位、18ms参考耗时。漏掉任一符号修正各有114个反例，错误合并中间进位有21个溢出反例。这里的操作计数和耗时仅属于JavaScript整数参考。

Core文件是两个 (u64,u64)->u64 显式出口，共45个Core操作。实际原生接入需取得两个出口的完整返回并绑定同一输入/构建身份；原仿射seed、point、checked累加、outward舍入、同Episode账户等门保持不变。

Core admission、机器码生成/验证、原生差分及生产采用均未执行。现有受限Safe Core profile不覆盖这个完整主体，不能继承旧资格。浮点Head VJP和全模态模型训练没有因此完成。

SOURCE_MEMBERS.json.part00、part01按INDEX.json顺序无分隔拼接，还原25件完整成员及原pins。ACTUAL_RESULT.json与518177字节的原始pretty结果是同一JSON对象的紧凑存储；原始blob/pin在PUBLICATION_RECEIPT.json中保留。平台缓存重置发生在本参考进入前；已经完成的旧参考没有重跑。
