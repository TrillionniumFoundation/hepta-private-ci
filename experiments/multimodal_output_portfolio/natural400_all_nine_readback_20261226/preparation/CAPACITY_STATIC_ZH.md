# 固定九候选只读集成的记录容量静态核算

绑定源码 packet ae77b4bd9bc17708c11e3f96b29b38f95e838b6e；source manifest 6a6937968359e8470d6469b93bbb06dae3ca19891bd316291d612dede7d54d8c；executor manifest 4bb4a12084cab8883011749b0ad1b69a6ef7dda2f0467343c00434793b192ddf。本说明只核已冻结源码、固定原件描述符和记录结构，不执行四组夹具、不打开六个原 NPZ、不运行选择器。

## 1. 成功路径的事件数

Reader.take 共 84 次：独立 binding 1；META 12；原 source 的 58 成员及 executor 的 5 成员共 63；outer receipt 1；不可变 normal handoff 1；原 NPZ 6。每次请求与返回各保存一次，因此 168 个事件。原 source/executor 的文件内容只作为哈希核验输入，json_value=False；仍保存每次读请求和返回身份。

集成另有 checkpoint 请求/返回 12；word difference 返回 1；selector 请求/返回 2；normal evidence 返回 1；callable 完整集成返回 1；最外 integration 请求/返回 2，共 19。集成合计 187。

四组纯资格：P01 两次 parser 请求/返回及组返回 5；R01、R02、R03 各请求、拒绝原返回、组返回各 3，合计 9；纯资格完整返回 1；wrapper qualification 请求/返回 2，共 17。总计 204，低于冻结的 512 事件门。原八组 selector 资格不重复。

每条事件路径含单调 ordinal 和 label；同一 label 可出现多次，但每次事件文件名唯一。原始 bytes 内容可按 SHA 共用，事件请求、返回和顺序不去重。

## 2. 完整原字节

四个合成 NPZ 请求分别为正零、负零、错 shape、非有限原字，全部在 parser 调用前交给 retainer。每个固定 825327 参数字加 32 kernel 字，四份 NPY data 合计 26411488 B，另有有限头和 ZIP 元数据；这是布局算术，不是实际夹具测量。使用每份 8 MiB 的既定准入界，保守上界为 33554432 B；未借压缩或略写请求减小此值。

另复制的原 JSON 字节为 12 META 共 222685 B、binding 3466 B、outer receipt 81381 B、normal handoff 7360 B，共 314892 B。四份合成 NPZ 之外，六个真实 NPZ 和 63 个来源文件不会复制到新 records/raw，只有路径、长度、SHA 和完整 parser 返回；原 NPZ 原件保持原位且完整读入验证。所有实际字节读取仍计入 96 MiB input 门。

因此 records/raw 的保守上界为 33869324 B。内容地址复用只能进一步降低实际写入，不用于上述证明。

## 3. Typed event 静态上界

以下为固定输入身份和完整成功分支的结构界，不是给任意未知 JSON 的无条件保证：

* 除两条 selector 事件和两条完整 integration 返回外的 200 条事件，每条保守取 64 KiB。Reader 事件只有固定路径、标签、两个 64-hex/长度描述符及累计字节；raw 已替换成文件描述符。单个 checkpoint 返回只有 19 个固定 array 描述符、shape、原 data/NPY SHA 和少量 seal。P01 原字 hex 仅 fusion_b 的 40 B；原 normal handoff 的固定全文仅 7360 B。
* selector request/return 各取 128 KiB：请求源自 17498 B 的固定 CHOICE 子树，九行报告及六个固定门返回；F64/Q 标签和差值的表示均有限，未夹带参数数组、payload 或 frames。
* 两条完整 integration 返回各取 1 MiB：至多 9 份 checkpoint report（六份完整 reports 加三个命名副本，每份仅 19 array 描述符）、84 个 input read 描述符、一份 selector 结果、固定 normal/来源认证字段。按每个 array 描述符 1 KiB、每个 read 描述符 1 KiB、selector 128 KiB 和其余字段 64 KiB 的宽界，总和仍小于 1 MiB。

故 typed records 不超过 200*65536 + 2*131072 + 2*1048576 = 15466496 B；records 总计不超过 49335820 B，低于 48 MiB = 50331648 B，保守余量 995828 B。每事件 2 MiB 门也覆盖上述结构。

该核算仅回答固定源和原件身份的存储覆盖问题。实际 writer 仍逐次执行原 48 MiB/512 门，不提前写 PASS；有限失败、错误输入、短写或系统 I/O 故障必须保留真实前缀并以非零退出，不能用静态核算宣称实际完整持久化。新大 ZIP 的 64/128 MiB 门仍是归档后运输门，不是 OS 永远成功的保证。

## 4. 实际状态

已完成的唯一作业是 source-only materialization/AST：normal h job 1a2b1c23909-d253-2e462，exit 0，25 文件、16 Python AST/compile，候选 import/资格/选择器/银行/模型调用均为 0。本说明没有把 204 事件或四个合成 NPZ 写入量称作实测；四组和一次实际只读集成仍待 root 发布、绑定和首次执行。
