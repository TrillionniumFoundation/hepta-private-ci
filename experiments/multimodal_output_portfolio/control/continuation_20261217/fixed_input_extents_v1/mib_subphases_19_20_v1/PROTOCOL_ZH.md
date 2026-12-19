# 19/20 两原计划的四个固定一 MiB 子阶段

本包仅静态准备。源码 b6a3d12f5ab4b08c7f5980ae82b023eee6f7a8c1，377行/22424B，SHA256 663a81c365ff24c030e9d46a9d026f6d306873af7c632d8278324b7fb43962f8。
ROOT已明确批准四个新阶段各900秒，累计外层3600秒；不声称沿用原两个阶段合计1800秒。
原8e79固定计划及16完整视频不变，旧19/20原8MiB或2MiB请求均不重放；新增输出和schema不伪造旧phase success。
每次只绑定(19,1)、(19,2)、(20,1)、(20,2)之一。独占新目录，程序不启动下一子阶段。

| 子阶段 | 原canonical IDs | 个数 | GET数 | body B | 新存储 B |
|---|---|---:|---:|---:|---:|
| 19/1 | e277…e284 | 8 | 62 | 64782738 | 129565476 |
| 19/2 | e285…e292 | 8 | 64 | 67108864 | 134217728 |
| 20/1 | e293…e300 | 8 | 64 | 67108864 | 134217728 |
| 20/2 | e301…e305 | 5 | 40 | 41100078 | 82200156 |

原两phase的29 canonical精确无重叠并集，230个新GET，总body240100544B；旧2MiB方法为115个GET，同body。
每段≤1048576B，严格连续Range，canonical最后一段可短；完成后仍拼回同一完整canonical并全SHA/stat核。
来源固定为原正常匿名HTTPS Bris URL及强ETag/Last-Modified；206/Content-Range/Content-Length/identity和单次GET规则不变。
不改正常urllib代理/TLS/凭据，不HEAD、不retry、不200回退、不读旧partial，不拆文件规避完整视频FSIZE。
transfer_part和assemble_extent全文直接复用已审fc27的一MiB函数；其余四基础函数全文保持原630996。
唯一新增科学无关选择逻辑：原phase列表按位置切最多8项，再核每子阶段固定(count,body,requests)三元组。
原selected_phase.json保完整原计划；新增selected_subphase.json存此次切片；subrange_plan.json存完整新Range集合。
新receipt hepta.fixed-inputs.mib-subphase.v1只表示该子阶段；complete_original_phase_here永远false，不能单独称原phase全部完成。
新part仍_q0…q7，新canonical schema fragmented-extent.v3；记录真实ordered_parts与完整磁盘身份，不声明publisher extent摘要。
输出分别为TASK/fragmented_phase_19_subphase_01_mib_v1等四个新目录；exclusive mkdir在任何GET前。
正常执行前后只检查对应原phase_NN与旧fragmented_phase_NN_v1目录缺失；该观察不证明历史未执行。
ROOT正常H串行调度，已知全主机本任务网络并发≤2；每个子进程内也最多2线程。脚本不建立跨任务新锁。

每阶段900s H、840s共享checkpoint、1GiB MemoryMax、CPU100%、nice5、socket20s；不增加这些单阶段限额。
四阶段累计checkpoint3360s，元数据最多4×1MiB；增加来自明确拆分，不隐藏累计成本。
每份receipt保持≤262144B、source/stdin≤65536、单目录metadata总1MiB，任何超限失败并保留已写原件。
完整成功产物件数（含receipt）分别80/82/82/55；最多64part+8canonical，和旧64part的receipt规模相近。
这是形状比较，不保证未来异常headers/字段必小于cap；真正准入仍由原字节门控制，不截断或扩cap冒充通过。
单个成功part独立fsync/hash持久保留，某part失败不清其他成功块；最终canonical仅在该组全部part成功后产生。
840只是checkpoint，阻塞/最后出版仍依实际900外层；未执行时不声称终态或进程组清空。
未来真实完整收件与统一typed assembler/P适配另验；当前 all_epic16_verified / encoder_accepted / model_loaded均false。
所有CREATE仅4支持字段host/path/data_base64/expected_version，不传mode。normal binary_write create-only后ROOT核实际source bytes/SHA。
本包0候选AST/import/执行、0H mutation、0Git ref；只保全源、精确计划与正常待执行请求。
