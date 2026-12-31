# 实际 feature probe 的恢复谱系

executor reset 后，13 份公开探测文件和六份私有投影/context/stat 工件曾完整恢复并逐历史 SHA 核对；原公开白名单为 PUBLIC_FILES_ACTUAL_FEATURE_PROBE.json，2803 bytes，SHA256 f4213145c210ce5c32126b121952dfb3c75d7802ff01f6fd479cfa6889dd193e。13 份原公开文件随后随 stage7 发布；它们没有被改写成“已通过”。

原实际探测结果为 actual_feature_probe_v2/RESULT.json，17035 bytes，SHA256 c5ecd29c3142af4c8fb5c4ddad1007bcfe1356a446f51bcd6eb83c8e4705c439。它保留 4.772144927999761 s entry wall、Typed 4096-bit 拒绝，以及旧数值误差。原预检失败 RESULT 也保持历史 SHA cdda5245896060c50e0204e1efd013f96f0aaf7752928279b74f05b2f6a40f4e。

为恢复丢失的私有原始投影文件，只执行过一次明确分开的受限重建，目录为 actual_feature_probe_rebuild_r1。它复用了同一冻结 98-forward 特征，没有重新加载模型或执行 forward。六份新生成内容全部与对应历史完整 SHA 相等后，才作为内容恢复放回历史路径。新重建自身的时间没有填进原运行记录：新 RESULT 为 17035 bytes / 36b0e05fbd3019c592e37794f012777b2a630302e64c4cb65d04ad919d2cedb3，entry wall 为 5.986984815997857 s，entry CPU 为 5.88553457 s，process CPU 为 6.289409 s。

旧 RESULT 的稳定内容结合先前已观测的原时间字段，可恢复到整个文件的历史 SHA；这属于字节内容恢复，不把重建运行伪称为原运行。

**原历史完整 TRACE 未恢复。** 其已知身份是 28040 bytes / 4fdd2f08a5637fb02333b86102f4b49579f16fa96bcda96ea31836eeb0da2ecf。本次新重建 TRACE 为 28023 bytes / 9811796571abdd7b444f6f09d03cfe444daa246e50d58d3948ef7ee2c250f4a7；它保持独立路径和来源说明。原报告中的旧 TRACE 引用是历史引用，不代表该原件现在可取回。原私有 manifest 同样没有被伪造复原。

随后又一次临时目录重建时，已经完成的 numeric_reduction_v2 的源码、协议、manifest、RESULT 和 TRACE 六件从独立 V8 快照按原 bytes/SHA 恢复到持久工作目录。其 RESULT 为 15034 bytes / 735c010e417b80880fd819ba174c93bd5539f2022b231ebf203f607dc29721e6，TRACE 为 5231 bytes / e71417010d5b7afb4d404af2ccdd63d2abca9c9f3ff602c8c20a81726308fc93。这个恢复步骤没有重跑数值科学计算；两份后写报告也从保存文本恢复。

所有恢复/重新计算的谱系分别记录。原失败、位数限制、原物理误差、新重建成本和真实数值修复结果都保留，不以“恢复”覆盖失败事实。

