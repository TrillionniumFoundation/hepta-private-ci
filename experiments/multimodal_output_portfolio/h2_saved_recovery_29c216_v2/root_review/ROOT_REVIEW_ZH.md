# H2 R2：根源码审阅与流式格式验证

已完整读取本版13份 source 模块及安装器，对照新旧 normal 归属、请求准备、逐片 journal、完整 ZIP、原文件库存和最终 join 逻辑。本次根核查全部130 payload 的大小与 SHA、131 ZIP成员的完整 CRC/EOF/字节、38份 Python AST，以及75份原 R1 payload 的逐字继承。原 R1 的全部语义不由本次字节比较重新证明。

修改针对保存字节的读取方式：CAS 按64 KiB块累计压缩及原始 SHA，要求单个完整 zlib成员、EOF、无 trailing 或串接数据。图读取保留原typed/alias校验，使用16 MiB原始字节 LRU；这个缓存限额不代表完整工作集上界。

根对流式格式实现实际运行21个有界检查：8种长度/内容各测 retain=false/true，共16次合法调用；截断头、截断尾、尾随字节、串接成员和错误原始内容5次拒绝。长度包括65535、65536、65537及更大跨块输入。所有检查符合预期，未导入NumPy；不读取历史科学slice，不调用模型、native、CE、FD或目标。

这一源级和格式结论允许继续准备所声明的 ROG 保存数据恢复。旧CAS0–29不重放；旧CAS30的正式未知终态继续保留，新CAS30只独立读取它对应的保存数据。130个新normal必须分别取得真实终态并在最终join闭合，不能把源码审阅、格式测试或其他profile的PASS充作该执行结果。

每阶段的内存/PSI门是运行前实际观察，不保证共享机器不会随后出现资源压力。实际Python/NumPy、源安装、当前资源、实际耗时、每片证据以及最终join仍由后续真实执行回答。该版本没有修改SSH、主机设置或其他任务。

证据：SOURCE_BYTES.json、STREAM_FORMAT_TESTS.json、同目录源码工具原返回及源清单。完整源码固定于 SOURCE_MANIFEST SHA256 `95fdca8edc75e7a366ce4ab482c8df6457343a8f8ec13b8ae73eb8dbb5d40697`。
