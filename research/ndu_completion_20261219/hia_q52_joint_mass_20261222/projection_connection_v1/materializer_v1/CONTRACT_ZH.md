# Q52 桥接材料化：source 与 qualification AUTH 分阶段

## 先后依赖

原 qualification AUTH 模板要求 materialization_complete=true，因此不能在 source 尚未落地前把该模板标为已完成。本包只有一个固定 stdlib 材料化器，提供两个独立、一次性支持阶段：

A（source）先消费 Root 对固定源码的批准。qualification_AUTH 段必须是原字节 null。它只建立31件固定 source 与 transport_v1/SOURCE_RECEIPT.json，绝不建立 AUTH_v1.json 或 run_v1。Root 必须收齐原 A H0、complete/durable/terminal、双流 EOF、最终 summary、receipt 和31完整pins，才可进入B。

B（authority）接收这个已接受的 A receipt 全pin、原 H 身份/终态及 Root review pin，并接收 Root 真正批准的 qualification AUTH 原始UTF8。它先重新编译8个Python语法（不exec）、逐件全读当前source并与A的全部pin/metadata匹配，随后仅O_EXCL写 AUTH_v1.json 和新的 AUTH_RECEIPT.json。A receipt和31source均只读。B最后再次全读source、旧A receipt和新AUTH；只有B的H0/最终summary/receipt也接受后，Root才可发原qualification H。

preparation中的H/Root_review字段是Root对其已实读原件的接受声明；材料化器不调用H服务或伪造远端查验。它独立验证本地A receipt完整bytes及其中的source记录。任何未知/非零/晚期失败的A均不能作为B前件。B失败不能用已有AUTH里的true覆盖。

两个阶段的source_publication必须是同一个已普通发布的桥接源码commit。A actual接受记录的后续commit单列在accepted_source.Root_review.publication，不能混填成另一source epoch。

## 原始stdin组成

固定原bundle为e9f45a13dcc94e815361fb6adb3bba7a5ceac0e3，1007743B，SHA256 1368c782943ec7f6f5407906de05280d2a37f687c131241039eabc2c8a91e53e。

stdin是一个合法JSON对象，组成严格是：
prefix[phase] + 原bundle全文（含末LF） + ,"qualification_AUTH": + AUTH原段 + ,"preparation": + preparation JSON + }\n。

不要把bundle全文再次JSON.stringify成字符串。A的AUTH原段恰为4字节null；B是实际Root批准的小AUTH文件原字节。命令行另传phase、AUTH段字节长度和整个stdin的SHA256。材料化器按固定bundle长度定位、分别核whole stdin和bundle SHA，再用拒绝重复key/NaN/Infinity的parser检查整个JSON与各原段一致。

每次stdin真实UTF8编码后必须<=1048576B。旧65536B AUTH cap只是单段上限，不能由此推断最大AUTH能和bundle共同传入。模板保留approved=false、source_publication/accepted_source=null，不能直接派发。INPUT_LAYOUT给出准确分隔符，REQUESTS给出Root唯一填槽。

## 写入与失败

固定payload31件共936872B，包括13728B实际ELF；ELF仅base64严格解码后按原SHA写字节，绝不load/execute。全部内容、freeze、AUTH变更域和8个Python compile-only先过完，才发生第一项payload写入。没有Rust编译、Owner、HIA、模型、网络、subprocess、训练或旧资格重跑。

复用a49453f原NOFOLLOW/dir_fd、O_EXCL、完整write循环、fsync、全文件readback、首错优先和显式close机制。新根/目录0700，文件0600。源集合flat固定，source第一/第二遍完整pin与metadata相等。B还要求每个源与已接受A的metadata全等。既有根中不属于此次固定目标的普通顶层项保留、metadata不得变化；这不是对其它并发writer的排他性证明。

失败保留已经发生的有限prefix，不删除/覆盖/重试。B只有在整个原source准入完成后才允许写AUTH或自己的失败receipt；此前失败只通过最终stdout/H保留。receipt写在最后目录close之前，因此其phase_complete不是独立充分条件。晚期close、fsync、deadline或stdout错误必须令H失败，Root须同时取完整最终summary。run_v1在两个阶段始终不存在。

## 有界工作

每阶段H120秒、工作90秒、收尾110秒、256MiB/CPU100。原4MiB请求读帽保留；写帽仅从父512KiB提高到1MiB。A写936872B source+最多65536B receipt=1002408B；B写最多65536B AUTH+65536B receipt=131072B。

正常无短读/短写路径A最多102 opens、67 fsync、157 read calls；B最多78 opens、4 fsync、169 read calls；正常峰值5个owned fd，硬帽16。保守请求读上界A3053519B、B3446747B，均<4MiB。短读/短写仍受实际请求/调用/时间硬帽约束，可能保留失败，不扩大或重试。每阶段8次compile只做语法，不执行payload；A+B合计16次语法编译，不是重跑数值资格。

物理I/O、实际可用空间及执行耗时没有被静态次数证明。此交付未运行材料化器，没有填任何未来成功或新AUTH实际pin。
