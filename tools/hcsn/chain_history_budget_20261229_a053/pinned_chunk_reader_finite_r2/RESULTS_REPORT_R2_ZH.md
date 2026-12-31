# PinnedSliceReader R2：首次有限资格结果

**唯一原运行通过，普通产品与全模型采用仍开放。** 原工具退出0，工具观察0.539496004秒；runner最后落盘后0.400328804秒。8组、138项检查全部通过；7输入前后同，清理错误与剩余Python线程均为空，最终native task数为1。实际创建并回收1个daemon测试线程，0子进程、0网络、0模型调用。该时间是此固定软件资格的耗时，不是生产吞吐基准。

候选固定8636B/SHA256 d03a306535a53fdeefa999fdb7126a12210b41717b5495e80caaddecfa789812；最终计划4802B/SHA256 708d68d1cc70943752c7fadf392f2908b0a8d2276e6e6410379a37e81f0f3be6。根在执行前独立40项核对通过并批准一次；没有重试或更换实际目录。

## 实际功能证据

实际完成20次构造尝试（18次成功）、35次读取尝试（15次返回）、66次本地软件fetch；另有23次statistics、20次close（包含有意的重入拒绝），3次原writer、1次原CheckpointReader构造与1次显式full负控。计数包含拒绝控制，不是20/35次模型调用。

有效切片覆盖初始化零fetch、未选中块缺席、跨块/全范围/空末端、LRU缓存、返回值和统计副本、只读manifest身份。错误pin/重复JSON/非法范围、缺失或错误正文、bytearray、NPY头/finite/nonzero均按冻结预期拒绝。第二块失败后保留第一块缓存，显式修复提供器后只读取缺块。同线程和跨线程回调read/statistics/close均立即拒绝，线程完整回收。

标准库参考用struct生成固定F32字节并独立解析NPY，不导入候选或NumPy。完整NPZ均保留；仅F32 readout(28,71)生成原格式投影，[8,70]由0变为1/16。其余20个参数数组保持，包含两个F64；没有精度转换、全模型迁移或新自然收益。旧readout块混入新manifest被拒绝。

## 按需读取的实际范围

固定synthetic共有29块，物理chunk28480B，manifest8804B。原CheckpointReader构造的Python read()总返回40996B，其中含头部重复读取；这不是磁盘或网络wire计量。R2首次返回64B切片，只fetch一个384B块；第二次同64B切片fetch0、命中384B。晚失败后的显式修复读取40B结果，只新增一个1024B块并命中另一个1024B块。

结果支持选中内容按需获取和缓存行为，不支持Chain TPS、全模型可用性或分布式带宽结论。R2每次仍遍历该tensor全部m个chunk描述符，包含空slice，因此元数据CPU为O(m)。cache上限只计保留body，不覆盖Python对象、NumPy临时buffer与provider内部分配。

partial成功与full验证分开：资格保留了选中块正确、总体payload摘要错误的控制，R2切片可返回而原full verifier拒绝。发布者权限、CURRENT/租约epoch、撤销、模型采用、自然收益、长期稳定性及普通Owner消费均须另行验证。

## 完整保存与复核

完整136件原件ZIP为291730B，SHA256 42cf54d0960ebd918634bbd31b49e9b180ad136934f5c0c8f0d66891fef6894c；已保存Library版本0，ID libfile_fde3_f-3dc2c0ffda508191b10b700b9e479a34_8da960a3c0b48191a74898256d846263。原实际目录114文件356408B，另有冻结源、根批准与工具终态。发布的分块base64可逐字恢复完整ZIP；还原器只验证并写回ZIP，不解包执行、导入候选或复跑资格。

实际source、协议、计划与完整结果不回填为后续主分支运行；既有R0/R1问题与修订历史保留。此次只闭合固定R2的有限软件功能资格。
