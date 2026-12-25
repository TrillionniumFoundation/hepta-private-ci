# 七列保存表：固定 NPZ 到原始字节提取

## 交付状态

本包是供 Root 审阅、物化和单次派发的源码，尚未执行。没有新模型、NumPy、Torch、AD、exp、log、CE、LP、训练或候选选择。Python 源只使用标准库；后继 JS 只消费已提取的字节，不要求 DecompressionStream、TextDecoder 或 Node。

旧提取父源 blob `38f94a493af0a76f40ab94616b791fdcb5249acf` 明确绑定上游 source_v3/run_v1，保持未执行。Root 已报告上游 v3 在 before snapshot 的文件集合帽处失败、未评分；这不是可用七列表。执行后继 v2 固定为同上游根的 source_v4/run_v4、revision 4、3017 B 的 freeze；精确 pins 见本包 SOURCE_BINDINGS，不把旧失败转成成功，也不允许任意 producer。

## 固定科学接口

七列依次为 initial_baseline、mean600、full_root600、raw_selected600、cv_n1_600、cv_n2_600、same_mu600。每列读取 P1078 和 C512 两个 NPZ，全部八成员都要完整解压、EOF、CRC、形状和 dtype 验收。不得只读 LP 使用的三个成员而跳过其余五个。

| 成员 | dtype | P/C shape |
| --- | --- | --- |
| id | <i8 | (1078,) / (512,) |
| metrics | <f8 | (1078,4) / (512,4) |
| root_moment_eta5、quality、pixel、macs、utility | <f8 | (1078,) / (512,) |
| route_mass | <f8 | (1078,5) / (512,5) |

每个 NPY 必须是版本 1.0 或 2.0、显式小端、严格 bool 的 fortran_order=False，且只有 descr/fortran_order/shape 三个 header 键。这里消费 producer 已输出的 C-order 数组；不替代 producer 对旧输入 C/F reshape 后 C-copy 的解码合同。所有保存 F64 先逐字检查有限性，moment 严格正；不经 float 重新编码。

P IDs 与 C IDs 分别固定为原 8,624 / 4,096 字节 SHA。七列顺序逐字相同；P 首两 ID 为 1059、205；C 是按真实 ID 接合的 P 前 512 行。八成员各自都逐字检查此 prefix 关系。metrics 的 M、pixel 必须与相应独立成员逐字相等；−Q 用 quality 原 word 的符号位翻转核对。保存 normalized MAC 与 raw MAC 分开保留，绝不将前者冒充精确 raw/18000。

## 来源与关闭条件

Root 在实际上游 H 完整关闭并核收 RESULT/MANIFEST 后，创建 ACTUAL_PLAN.json。待填模板 ready=false、未来 pins/H 均为 null，因此不能派发。Root 必须填入精确 RESULT、MANIFEST、十四 NPZ pins、十字段原 H 投影，然后对完整 plan 字节取 SHA；脚本用该 SHA 读入。

脚本独立接合固定 producer freeze、完整 RESULT 的 source/input 首末身份、两个 current_epoch 快照、各快照 maps 首末、七列完整状态、十八参数及三个 buffer 首末身份、两个内置资格结果，以及完整原输出清单。十四原 NPZ pins 必须同时来自 plan、RESULT 和 MANIFEST。该读取范围是十四表和必要元数据；其余八个旧/新字段比较 NPZ 仅保留原清单 pin，不宣称本轮读过。

原 H 是 Root 认证的关闭投影；脚本不调用状态 API。Root 还须另外核本次提取 H 的真实终态及双 EOF。原评分 H 和提取 H 是两个不同事实。未知物理 dispatcher 保持 null，保存表目录不能据此变成实际完整策略调度实现。

Root 常规 create-only 物化本包 source 目录及 MATERIALIZATION_MAP 指定的输出父目录，保存目录操作回执；脚本不调用 parents=True，result_v1 必须尚不存在。尚未发生的目录创建回执仍为 null。

原件使用固定 path、O_NOFOLLOW、单链接普通文件、fd/path metadata 相等和完整 SHA；每个成功首读输入最后再读一次，必须仍是本轮首读 metadata 与原 SHA，不能重置首照。首错、部分读/解压费、最终复核失败均保存；任何最终失败均非零退出。没有自动重试或换 key。

## 输出与后继消费

正常输出恰四件：

1. PAYLOADS.bin：按七列 × P/C × id/metrics/macs 固定顺序连续拼接，42 段，534,240 字节。
2. OFFSETS.json：每段 offset/bytes/SHA、全部 112 个成员的 CRC/NPY/payload 收据，以及原 LP packet_plan 的来源、真实 IDs 和列 pins。
3. RESULT.json：完整成功/首错/末错、成员记录和部分工作账。其 accounting_scope 明示是在 RESULT 自身序列化前截取；终端 stdout 给出最终计数。
4. MANIFEST.json：前三件的实际 bytes/SHA。输出逐件 create-only、fsync、完整回读；晚期失败尽可能另外保存 FINALIZATION_FAILED.json，不能沿用 passed=true 当 H 成功。

OFFSETS 的 epoch_sha256 是对完整 current_epoch 用 Python 的排序紧凑 JSON 加 LF 所得 UTF-8 字节取 SHA；它是明确的规范化投影身份，不是原 RESULT 子串 SHA。原完整 RESULT 的 bytes/SHA 同时保留；Python JSON 整数无 JS Number 精度损失。

Root 先认证四输出与提取 H，再将 PAYLOADS 的原始字节 Uint8Array、OFFSETS 全文和两输出 pins 传给 packSevenExtracted。该 45 行 adapter 只检查连续段与 pins，然后调用已冻结的 packSevenDecodedTables；返回的 plan.payload_sha256 取本次实际 packet SHA。原七列 LP admission、浮点候选、精确全约束/对偶验收原字节复用。解压/transport 成功不是最优性或正步证明。

## 固定预算与失败边界

BUDGET.json 给出全部硬帽。显式原件/回读为 64 opens、64 read calls、40 MiB 请求预约；正常 20 个输入各两遍加四个输出回读，共 44 读。即使 plan/source/freeze 均取 64 KiB、RESULT 6 MiB、MANIFEST 128 KiB、每个 NPZ 256 KiB、解释器也保守取 8 MiB，加全部正常输出及哨兵，双读全式 2×(3×65,536 + 8,388,608 + 6,291,456 + 131,072 + 14×262,144) + (2,097,152−65,536) + 44 = 39,387,180 字节，小于 40 MiB。用当前固定解释器实际 7,477,160 B 代入则为 37,564,284 B。不能只改 RESULT 单件门而沿用旧 32 MiB 总式。

全部 member 原 payload 为 1,335,600 字节。按 112 个最大 header，NPY 总量最多 1,451,632 字节；正常每 member 两次请求含 EOF，共 224 次、预约最多 1,451,856 字节。执行帽为 448 次、2 MiB，逐次请求前预约。ID/float/interface-ID/quality-join 四类解码合计 200,340 个 word；C-prefix 字节比较 430,080；输出选择 534,240 字节。所有新调用均进入本包计数，不挪用旧 LP12 资格充当本提取器通过。

Root 已通过当前 h_file_info 复核 /usr/bin/python3.14 的 7,477,160 B / 52e0a13e… 完整 SHA（完整值与 version 记于 BUDGET）。Python 固定该解释器的完整 7,477,160 字节 SHA，-I -S -B，并首末核该解释器和源。没有声明 158 个 stdlib 文件已逐项认证；标准库 import 的隐含 IO 不计作上述显式 reader IO。硬 H 限制是 30 秒、256 MiB、CPU100，脚本工作/收尾截止 20/27 秒；没有声称所有异常输入都能在截止前写成完整结果。明确的 late/partial 记录与实际 H 非零、未完成状态保留。

## 发布与复用

源码仅 immutable blob，宿主文件、ref、H 仍由 Root 独占。每组实际新增行数在 DELIVERY_INDEX 列明，均小于 500。待填 plan/request 保持未就绪；完成后的实际 plan、真实结果和 dispatcher 身份须另行保存。此前 LP12 只覆盖原 LP/packet 核，不覆盖本包新 ZIP 读取、来源接合或 adapter。
