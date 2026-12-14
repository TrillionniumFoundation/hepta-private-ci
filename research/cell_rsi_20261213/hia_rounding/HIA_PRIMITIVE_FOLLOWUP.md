# 固定 HIA profile 的内存与算术后续静态审阅

## 结论与范围

固定 compiler 没有可直接把缓冲中的八字节读成或写成一个 u64 的公开原语，也没有通用 inline / fastcall 注解。当前已资格通过的八次 checked u8 读写不能仅换一个既有 opcode 就变成单次 checked u64 访问。源码支持两项独立、无需修改 compiler 的下一候选：消除 `rounded` 的常量除法/余数；缓存塑性入口不变头部。是否提速仍须分别冻结和测量。

本次只读已发布 README、PRIMITIVE_EVIDENCE、COMPILER_PROVENANCE、实际 profile/authoring/source 和已资格通过 candidate；只计算源码摘要。没有编译、执行、benchmark 或修改任何候选、compiler、root worktree。下述既有时延全部来自已发布包，不是本轮新结果。

## 身份与可追溯来源

以下摘要在本次静态检查中重新核对：

| 对象 | SHA-256 |
|---|---|
| compiler executable | b1c851a0896fa6071f800e1146c3c27d0c6cf85059e9a6281b46d42908a3f59f |
| compiler authoring | 27ca2a8a6da366214cd4d611f0c1aeffff993f325db87b158ca67f2916f96cfa |
| compiler generated HIA source | f76f619d5011f06d2503fff6c6f5433cd60f29931ba3541cc41d8f2a22832e73 |
| stack profile | c09ea156d0c5f52c4e71ed2dd8d5457acb34339575b174fcb8ca993d633bbcd3 |
| 已资格通过 plasticity candidate | 22d9961785d2065f71bf177cca455c5e94c180e68ecdfa92922a414178c3fd98 |

实际路径：

- compiler、authoring、generated source 位于 `/workspace/scratch/7806b6816f33/deps/toolchain-v2/hepta-stack-budget/`，分别为 `native/stack-module-compiler`、`sources/compiler/authoring.txt`、`sources/compiler/source.hepta`。
- profile 为 `/workspace/scratch/7806b6816f33/HeptaTorch/tools/stack_budget/profile.json`；同目录 `CONTRACT.md` 解释 slot ABI 和 stack-budget metadata。
- 固定 upstream 为 `f33d8da316de8fdf27b504371f1a5310997ff548`，本地 `/workspace/scratch/7806b6816f33/deps/hepta/`。
- 发布证据为 `/workspace/scratch/0a09960735c7/hepta-audit/research/cell_rsi_20261213/hia_performance/` 下 `README.md`、`PRIMITIVE_EVIDENCE.json`、`candidate.hepta`；编译器来源链在兄弟目录 `hia/COMPILER_PROVENANCE.json`。

profile 哈希匹配不能替代独立的 upstream cold rebuild；本次没有作该声明。

## 既有 primitive 的真实边界

1. upstream `hepta/hia_opcodes.py` 的 `_table`（186–194 行）将 `buffer.load(view,usize)` 结果限定为 u8，将 `buffer.store` 值限定为 u8。bulk copy/fill/move 是缓冲间字节操作，不能把内存解释为供算术使用的 u64。
2. **实际编译过的** `authoring.txt::operation`（527–556 行）再次强制 load 的结果类型代码为 u8、store 的第三参数为 u8；每次比较索引与 extent，超界陷阱；发出 `0f b6 00` 字节加载或 `88 10` 字节写入。未发现 profile 注入的宽标量内存操作。
3. `instruction`（404–460 行）、`copy_argument`（853–859）、`function_start`（810–848）、`call_results`（2261–2294）表明普通内部 call 需要调用方 slot 拷贝、callee frame/prologue、参数再次落槽、结果区到 SSA 槽的拷贝。现有 direct self-tail-call 可跳回 entry，但要求 self 调用紧接 ret；`word`、`put`、`rounded` 的普通调用不能套用。
4. `edge`（310–349）对 block 参数逐项经临时槽再写目标槽，普通操作通常也在 `instruction` 尾部写 SSA 槽。因此传递更多缓存值或展开更多代码会增加 stack movement；源码更短/调用更少并不自动等于运行更快。
5. `operation`（623–652）已有 64-bit AND 和 checked shift；u64 的右移发 SHR，有符号整数右移发 SAR；均先检查 shift count 小于类型宽度。两操作的整数参数必须同类型。

已发布的 bare slot-call 1.65 ns 并未覆盖上述每个真实 call-site 的完整参数/结果搬运。已发布 `word` 17.75 ns、`put` 24.82 ns 及整体仍为 Rust 的 11.79–18.91 倍支持继续定位成本；不能把这些分项简单相加作为精确归因。

## 候选一：保持两次 ties-even，替换常量 div/rem

`candidate.hepta::rounded`（144–176 行）先调用 `abs64`，随后用除数 Q=2^24 分别求商、余数；恰好半格时再求 q%2。`raw_delta`（188–195）每组调用该函数两次，保持“先 round(rate*modulator/Q)，再 round(first*eligibility/Q)”的既有语义。

实际 `authoring.txt::signed_integer`（2358–2405）对 div/rem 均采用通用 signed division lowering，无常量折叠、商余合并；其中发出的五字节整数常量 1073595586888 对应 `48 99 48 f7 f9`（CQO、IDIV RCX）。因此每组至少四次 IDIV，恰好半格路径至多再加两次 parity IDIV。

保留当前 `abs64` 及其 i64::MIN 陷阱语义；对其成功返回的非负 a：

- q = a >> 24；
- r = a & (Q - 1)；
- odd = (q & 1) != 0；
- 当 2r>Q，或 2r=Q 且 odd 时，加一；最后按原输入符号恢复正负。

可直接在非负 i64 上用已有 checked SAR；其结果与逻辑右移一致。也可显式转 u64 后 SHR，但这会增加转换/SSA 槽，需测量。所有成功输入 a≤2^63−1，故 q≤2^39−1、加一≤2^39，0≤r<Q、2r<2Q；不引入新溢出、不收缩原 helper 成功域。对有效塑性输入，第一次乘积绝对值≤2^48，第二次≤2^50，界更紧。**不能将两次 ties-even 合成一次，也不能改变最终全局投影中的一般除法。**

独立检验目标：仅改变 `rounded` 的 div/rem 表达，保留其余函数和语义；在固定 compiler 下先检查既有完整资格语料、原失败帧不变性和整数 tie 边界，再在相同测量协议下看完整 kernel 与该 helper。预期减少 IDIV 是静态可验证事实，实际速度改进尚未观测。

## 候选二：缓存验证过的不变头部，减少七次 word 调用

`plasticity_step`（207–383）有以下头部读取次数：offset 0 一次；offset 8 三次（下界、上界、长度）；offset 16 两次（验证、计算）；offset 24 三次（上下界、计算）；offset 32 三次（上下界、计算）；offset 40 一次。总计 13 次。头部六个逻辑字段可各读一次并保留值。

在排他 mutbuf 假设下，开始已有 len≥64 guard，至所有输入检查完成之前无任何写入；之后只写每组输出及 offset 48/56，六个输入字段均不改变。因而可传递已读取且验证的 count/rate/caps，保持同一验证顺序和 status=1 时整帧不变，令无投影的 word 调用计数由 `13+4n` 变为 `6+4n`；put 数量不变，投影新增的 n 次读/写不变。这一具体优化同时减少逐字节边界检查与普通内部调用。

该变化必然节省七次源级 word 调用，却不保证总时延下降：更多 block 参数会按当前编译器路径搬运。应独立冻结此一修改，核对 block 参数/frame 限额及代码大小后复用原资格、计时协议。收益若存在主要可能体现在小 n；n=256 时只减少 1037 次预投影读取中的七次，不能把它描述为闭合大尺寸性能差距的方案。

## Head 偏移商余分解：数学与现有类型支持通过

设 Q=2^24、C=2^54。有效 head 输入已满足 |x|,|w|≤8Q，故 p=xw∈[−C,C]，可在 i64 中精确 checked multiply。令 u=p+C，则 0≤u≤2^55<2^63；加法安全。

因为 C=(2^30)Q，取

q = floor(u/Q) − 2^30，r = u mod Q，

直接得到 p=qQ+r 且 0≤r<Q。因此 u 的 u64 logical shift/mask 精确实现 Euclidean quotient/remainder，不依赖负数右移或 signed division 的约定。

具体类型顺序：

1. p、C 均为 i64，checked add 得非负结果，再 checked cast 至 u64。
2. 以 **u64 类型的** 24 做 `int.shr.checked`；结果 t∈[0,2^31]。
3. 先将 t checked cast 回 i64，再减 i64 的 2^30。不要直接在 u64 上 checked subtract 2^30；p<0 时那样会下溢。
4. 以 u64 的 Q−1 做 `bit.and`，r≤Q−1，可安全转回 i64。

边界 p=−C、0、+C 分别给 (q,r)=(−2^30,0)、(0,0)、(+2^30,0)；p=−1 给 (−1,Q−1)。既有后续 remainder carry、最后一次趋零修正与输出域校验均需保留；该替代只改变每项的精确 Euclidean 分解，不授权重建可能超出 i64 的 qQ。

实际 compiler `operation` 的 u64 SHR / AND 支持与上列类型约束吻合；24<64，输入与输出 cast 均在范围内。结论是静态恒等式及 primitive 适配通过，**不是新候选 native parity 或性能通过**。
