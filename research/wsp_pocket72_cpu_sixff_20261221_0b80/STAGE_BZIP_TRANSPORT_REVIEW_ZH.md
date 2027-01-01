# Stage 压缩封套最小修正

冻结后的实际10文件共810,924B；原 JSON/base64 payload 1,081,657B。原 zlib9 结果407,771B，外层 base64 543,696B，超过原384KiB/512KiB门。原本地准备工具chunk7cf351 exit1/AssertionError，发生在创建 H 请求及任何 dispatch 之前。该负准备记录保留，不能叫stage执行失败或科学失败。

单次本地 BZip2 level9 封套准备将同一 payload 压到375,616B，外层500,824B，均低于原门；本地解压与原payload逐字相等。源只替换stdlib解码器：`BZ2Decompressor.decompress(max_length=1.5MiB+1)`，必须EOF、无unused_data、原payload SHA/长度一致。未达到EOF的截断流/超限展开、额外第二流或垃圾尾都拒绝，全部下游10文件单独SHA/长度/总量/完整回读门原字不变。原one-stream zlib的unconsumed_tail专用字段不适用于bz2；EOF+无unused_data在本单次限长调用下完成对应检查。

CPU3/4秒、AS128MiB、alarm8/H12、压缩384KiB、外层512KiB、展开1.5MiB、10文件总1MiB不变。bz2为Python标准库及其平台扩展，0目标包/Torch/模型。若实际标准库扩展缺失或任何校验失败，按原合同停止保留，不装额外包。Stage尚无H identity，因此仍使用原获准但未派发的stage-v1唯一key；所有科学SOURCE/PROTOCOL/输入原字不变，科学仍0次。请root审此最小源码diff后允许冻结对应control；不是放宽输出或重跑失败stage。
