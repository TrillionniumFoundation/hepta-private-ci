# 可变 N Gate V2：独立 Core / ABI 静态审阅

结论：未发现必须修改的源码、数学或接口阻断。此结论只涉及冻结文本及其显式调用合同；没有执行 Core、VM、HIA、native、模型、真实 query 或资格。新入口仍是 SOURCE_ONLY，不把旧 indexed13 的观察当成本 V2 已准入。

## 阅读与身份

完整读取 TrillionniumFoundation/hepta-private-ci 未引用 tree bf7262afb0b003f4ed349ec3377bb8bb923b0e00 的 8 件文本，包括新 Core 33359 B，blob f619eaf7537157478fdc7f97fe95be4dcb4eb3b9，SHA256 85f21fd7b72cf0617585d5d551ef32c2bf2026b4c56027f8e7b7c84c932785aa。

新 Core 的 4 函数、27 blocks、195 source ops 已逐字段阅读。另全文读 codec_v2_gate.py（blob 1b6c793712e52a477d7d789bd3141764e8055788，3391 B）及保留的 hia_native_byte_abi.py.txt（blob 1c5e935b9544f824b1f589c36d34c8bf8a3aadce，6602 B）。旧 fixed12 Core 495c92af20601c5ebf97877857eeb9e5b05f09c6 只用于三 helper 的规范片段身份比较；没有重跑旧资格。

独立元数据比较确认：freeze 的 6 个成员全部匹配；三 helper 与旧 source 的相应规范 JSON 逐字相同，摘要分别为 c729a290…、326f46ae…、eeb6540a…。这只是元数据检查，不是执行已安装 whole-program verifier。

## 1. Header、完整 generation 与长度

入口先检查 query 恰为 512 B，再检查 body 至少 32 B，因此 header loader 的八个 u32 均在范围内。magic 两半是 PFTG 和 IV2-NUL 的 little-endian 常量；版本 2、维数 128、reserved 0 与 N∈[1,64] 全部先检查。

N 通过后才做 usize 转换及 32+520N 的精确长度计算。最大为 33312 B，乘加不会回绕。generation 的低、高 u32 分别比较再 bool.and，等价于全部 u64 位相同；没有把完整 generation 变为 JS Number。调用者仍须保证两个 scalar 是 exact u32，且给定 generation 是所需代际，而不是仅能通过数字比较的任意声明。

priority 与 API 一致：query 长度 → body 最小长度 → header/count → 精确 extent → generation → 全 body 数值域 → allocation → 全 query → ordered distance。不能描述为“所有 query 错误都优先于 body 错误”，但任何低码结果都必须经过完整域检查。

## 2. 32+520N 与旧 codec 的接线

codec encoder 的 header、每条 128 个 packed-u32 center 和末尾 u64 radius，与 Core 完全对应：

- center 的逻辑 u32 索引是 8+130i+j。
- paired-u64 loader 先对索引除 2，再乘 8；取低/高 32 位，没有交换奇偶坐标。
- radius 在 544+520i，即 32+520i+512。
- N=64 的最后中心 pair 读取 [33296,33304)，最后 radius 读取 [33304,33312)，恰止于 body 末端。
- query 最后 pair 为 [504,512)，cache 最后 u64 为 [1016,1024)。

Core 与 encode_gate_body 都要求 R≤2^55，R=0 合法。较外层 factor codec 的 R≤2^57 不能迁移为此 Gate 的准入域；较大半径必须拒绝，不 clip。body 并不携带或验证展开 patch 的内容；index→patch、context、roster、parent、hash 和 generation 都由 caller 独立绑定。

## 3. 量化、符号与整数安全

f32_q16_rne_bits 对 raw magnitude 先判 finite 且 abs≤256，非法 magnitude 在调用量化 helper 前替换成零。helper 的右移被限制到 25，合法域左移最多 1；正常/次正规/±0 和 ties-to-even 的路径与已审原 helper 相同。这里的断言针对主入口的受限调用，不把内部 magnitude helper 当成对所有 u32 都不 trap 的独立总函数。

合法 Q16 处于 [-2^24,2^24]，不会与 0x80000000 sentinel 冲突。quant_store 先在 u32 作 wrap 加 2^24，再 widen 到 u64，恰得 [0,2^25] 的 biased 坐标。若先 widen 负数再加 bias 才会错误；源码没有这样做。

全部中心也先通过 <=2^25。distance_word 先 select 高低再相减，因此差非负且 ≤2^25；平方≤2^50；128 项和≤2^57。u64 的 wrap 加/乘在这些合法路径上与精确整数相同。N、coordinate、record 和 cache 索引的递增均先有明确上界；checked cast/shift 的有效值处于目标范围内。

## 4. 闭球早停、全部校验与 owner

body_record_header / body_center_header / body_radius 会完整检查 N×128 中心和 N 个半径；直到循环结束才进入 allocation。量化循环会完成全部 128 个 query 词，才进入第一个球。故即使第一个球可命中，后续非法 body 或 query 尾词也不能被提前低码返回掩盖。

距离部分和单调。仅 compare.gt(partial,R) 时拒该球；等号没有被拒绝。完成 128 个坐标才返回 center+1；固定中心顺序与全距离 first-hit 语义相同。重叠时返回最低 index 是确定行为，不是几何分离或 append 事务的证明。

只有一个 1024 B buffer.try_new。owner 随每条分配后路径传递；每次 borrow.mut / borrow.read 都在 jump/branch 前 loan.end。invalid_query_owned、allocation_failed、hit、miss 都有一次 owner.drop；header/body/generation 错误尚未分配，无须 drop。只读外部 buffer 不被写入或 drop。该检查依赖原 Core 对 try_new 失败返回可 drop owner 的既有语义，不替代未来真实 verifier 的所有权准入。

## 5. ABI 与真实执行剩余边界

保留的 borrowed-byte reference 源允许 loans 与 scalar 混合。两 readbuf 展开为四个 pointer/length words，再加两个 u32，总共六个 SysV words。max_buffer_bytes=33312 可涵盖 body；query 更严格的 512 B 由 Core 检查。wrapper 返回 u64 上半是 ABI status，下半才是 Core u32；caller 必须先拒绝非零上半，再区分 miss、1..N 和四个高位 Core error，不能把 error 当 parent miss。

这份 ABI 模块还允许 selected_byte_wrapper 路径；本审阅只读了所列 reference/selection 接口，没有读取或认证当前部署中的 selected image。任意 native pointer 的真实存活和正确大小也不能由数值 guard 认证。两外部 buffer 必须在整个调用中稳定且只读；body 在校验后会再次读取，没有针对外部并发篡改作内存快照。

新 module 尚未发生正常 whole-program admission、code emission、VM/native 或故障注入。195 source ops 不是执行 opcode、CPU、时延或 machine instruction 计数。64-op 独立 scalar refinement 范围不能套用于这个 borrowed/loop 程序。

## 6. 保留的运输缺口与有限覆盖范围

合法 N64 body 为 33312 B，其 bytes_hex 单字段就是 66624 字符，超过当前 65536 inline gate。完整 header/roster 不能用整件 fill_byte 表示；仍需受支持且正常授权的 capture 或其它正式运输入口。本次没有猜 capture 路径、改变 profile 或启动作业。小 N 的潜在可派发性不能写成 N64 已执行。

未来的独立字面例应继续区分：N1/N64、R0、末 index、generation 高半差异/全64位最大值、末 record 非法但首 record 原本可命中、query 最后一词非法和返回码优先级。这是冻结稿已经列出的未来准入义务，不是本审阅新增或执行的 suite。

本审阅无必须修改项。源码保持不变；0 Core interpreter / 0 VM / 0 HIA / 0 native / 0 model / 0 actual-hidden / 0 old-suite / 0 commit / 0 ref。
