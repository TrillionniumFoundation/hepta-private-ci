# Q16 固定 12×128 距离门：整数证明与真实 Core 接口 V1

## 1. 本次交付和已成立的边界

本次只生成 Core JSON 与静态说明，没有调用 HIA verify、emit、encoding verification、evaluate，也没有执行 VM、native、模型、旧 64-word 资格或 140 条早停查询。状态是 source-only。新程序是 `hepta.hia.program.v9`，入口 `q16_distance_gate12x128(readbuf, readbuf) -> u32`。

原 V2 已实际执行的两个 Q16 函数按原函数对象完整复用：`q16_bounded_magnitude` 30 个操作、`f32_q16_rne_bits` 12 个操作。完整新模块新增 11 操作的 F32 字读取 helper，以及 82 操作的门函数，共 4 函数、21 块、135 个静态操作。这里没有把新模块称为原 5120-byte 模块；schema、模块、函数集合和外部 ABI 都已改变。两旧函数 canonical fragment 的身份另在作者元数据表中逐字核对。

原 unsigned scalar 独立 checker 不覆盖本程序的循环、外部 readbuf、分配和 word memory。正常 Core verifier 和 borrowed-byte VM/native 路径具备相应语法及 ABI；这来自实际已取得的 backend/workload 契约和固定 Hepta 源码。尚未提交新程序，不能预写 admission 或一般机器精化通过。

## 2. 两份只读输入与返回码

第一参数恰为 512 bytes，按 little-endian 顺序包含 128 个原始 binary32 位字。输入不是宿主 float，也不是从 Q16 值反构出来的浮点数。

第二参数恰为 12384 bytes。前 12288 bytes 是 12×128 个 little-endian u64，按原 center 0..11、coordinate 0..127 的行优先顺序存
$$
b_{j,i}=c_{j,i}+2^{24},\qquad -2^{24}\le c_{j,i}\le2^{24}.
$$
最后 96 bytes 是同顺序的 12 个 u64 半径平方，要求 $0\le R_j\le2^{55}$。坐标的偏移表示不是另一种量化；它只是已冻结有符号 Q16 的无损编码。

| Core 返回值 | 含义 |
|---|---|
| 0 | 全部 12 个球均未命中 |
| 1 | 某一个完整球命中 |
| 2 | query 长度错误或任一 F32 字非法 |
| 3 | body 长度错误或任一坐标/半径超出接口范围 |
| 4 | 1024-byte 私有缓存的 try-allocation 失败 |

2、3、4 都不是“安全路由到父模型”的成功证据。调用方必须按错误处理。native borrowed wrapper 另有高 32 位 ABI status；只有 wrapper status=0 时低 32 位才是这个表的 Core 结果。不得将两个错误命名空间混在一起。

长度检查、body 全扫描、query 全扫描依序完成后，才进入任何距离判定。即使第一个坐标已足以拒绝所有球，也不能漏掉 query 最后一个词的 NaN/Inf/超域；即使第一个球会命中，也不能跳过 body 最后一个坐标或半径的范围检查。

## 3. 原 Q16 数学和原字读取

令 $\mathcal Q(w)=\operatorname{RNE}_{\mathbb Z}(2^{16}x(w))$。本接口允许的 F32 恰为有限且 $|x|\le256$，故 $|\mathcal Q|\le2^{24}$。正负零都变为整数零。非有限值和任何超域字返回 sentinel 0x80000000；合法有符号 Q16 的 u32 二补码不会等于它。

原 helper 在调用所有 eager shift 之前将非法 magnitude 置零；最终再返回 sentinel。因此新 gate 没有用“最后 select 会丢弃坏分支”代替 shift 安全性。原函数的 ties-even、次正规和 ±256 边界保持原字节。

新 `load_f32_word_le(view,index)` 在 gate 所证明的 $0\le i<128$ 下读取
$$
p=\lfloor i/2\rfloor,\quad o=8p,\quad
w=\operatorname{u32}\left(\operatorname{load64le}(view,o)\gg32(i\bmod2)\right).
$$
因此 offset 最大 504，8-byte 读取最远到 511；移位仅为 0 或 32。u64→u32 的 wrap cast 正好取选中半字的低 32 位，无宿主浮点转换。相邻两词会读取同一 8-byte pair 两次；该重复读取是真实成本。

合法 signed-word 加 0x01000000，按 u32 wrap 后得到 $q+2^{24}\in[0,2^{25}]$，随后 checked widen 到 u64。gate 不先用 u32 做平方。128 个结果写入单个 1024-byte 私有缓存，后面的所有球复用该缓存，每个原始 F32 只量化一次。

## 4. u64 范围与完全整数的距离

对 query 和 center 的偏移表示 $a,b\in[0,2^{25}]$，先比较，再取 max−min：
$$
d=\max(a,b)-\min(a,b)=|q-c|\le2^{25}.
$$
u64 的 `int.sub.wrap` 在这里实际上没有借位，$d^2\le2^{50}$。对每个球的非负前缀
$$
s_n=\sum_{i=0}^{n-1}(q_i-c_i)^2,\quad0\le n\le128,
$$
有 $0\le s_n\le128\cdot2^{50}=2^{57}<2^{64}$。因此现有 u64 wrap 乘法/加法在准入域内与精确非负整数运算相同。全域界是“≤2^57”，不是无条件“<2^57”；两个全为相反端点的合法向量可以达到等号。

半径上界 $2^{55}$ 等于最大允许距离平方的四分之一，匹配原 $R_j=\lfloor D_j/4\rfloor$ 构造的范围；本门只验证并消费冻结半径，不重算 D、不再选择阈值。所有 Core JSON 常量均为安全 JS 整数字面值。较大的 $2^{55}$ 由 u64 的 $2^{25}\ll30$ 形成，避免经 JSON Number 把大整数写成邻值。此移位 count=30，值与结果都在 u64 范围内。

地址计算同样无 wrap：center 坐标最多 $(11\cdot128+127)8=12280$，半径最大 offset=12376，scratch 最大 offset=1016。分别加 7 后严格落在 12384 或 1024 的已检查长度内。

## 5. 早停的等价性及完整命中条件

固定 center 顺序 0..11，coordinate 顺序 0..127，不按任何结果调序。每次加入一个非负平方后，只要 $s_n>R_j$ 就拒绝该球。因为余项非负，
$$
s_{128}\ge s_n>R_j,
$$
该拒绝不可能丢掉命中。

相反，$s_n\le R_j$ 且 $n<128$ 不能证明命中；程序继续。只有已处理完整 128 个坐标且总和仍不超过半径，才返回 1。任意完整球命中即返回 1，其余球无需计算。全 12 球都被拒绝才返回 0。每次换球，坐标和累积和都重置为零。这个有限循环与原 $\bigvee_j[\sum_i(q_i-c_{j,i})^2\le R_j]$ 在上述完整输入域上严格相同。

Root 已另行完成的 140 条旧输入计数是独立的已存证据：31916 个坐标平方步骤、1590 个提前拒球、12 个完整球，全部等于原完整距离/路由。此包只读取该计数器的 6034-byte 源码和根线程提供的结果身份，没有重读其数组或重新跑这 140 条。新 HIA 全门还增加了完整 body 校验、128 次量化、scratch 和 ABI 成本，所以不能把原 85.1581% 的平方步骤减少直接称为 HIA walltime 加速。

## 6. 资源、CFG 和所有正常退出

gate 只有一次 `buffer.try_new(1024)`。分配失败仍返回一个可 drop 的 owner，沿 allocation_failed 显式 drop 后返回 4。成功后每次写缓存都在同一块内 borrow.mut→store→loan.end；每次读取缓存都在同一块内 borrow.read→load→loan.end。没有本地 loan 跨 CFG 边。

每条需要跨块的 owner 都作为唯一显式 block 参数移动。两个外部 readbuf 是同步调用方的只读 loan；它们没有被 drop、写入或返回。本地 owner 在 hit、miss、非法 query、分配失败的每一个正常路径恰好 drop 一次。长度/body 错误发生在分配之前。常规成功或 error-as-value 正常返回因此没有剩余本地 owner/loan。进程强制终止、VM budget stop、native trap 或硬件故障不是正常返回，不能凭这份源码宣称已经执行 cleanup。

作者仅做了 JSON 名字/闭合 SSA/edge arity/types/可达块的静态账目检查，不是运行正式 Core verifier。调用方仍必须取得真实 whole-program verifier 的返回，且保持其拒绝和费用。正常借入 wrapper 的 native 指针有效性来自 disposable child 创建的真实 live allocations；Core 数字长度检查不能鉴别任意恶意 native 指针。

## 7. 可复核的工作上界

对 body/query 全合法且 allocation 成功的一次调用，令 $N\le12$ 为实际访问球数，$P\le1536$ 为实际距离坐标步骤。静态展开已登记的 Core operations 为
$$
30651+9N+22P\le64551.
$$
它包括 body 1548 字完整验证、query 128 次量化、原量化 helper 的内部操作、scratch 操作和最终 drop。对应已登记 terminators 为
$$
3871+2N+2P\le6967.
$$
两者合计上界 71518。这个式子由块频数得出，并非实际执行计数；也不包含服务解析、verifier、原生链接、wrapper、allocator、复制、hash、JSON 编码、VM 各宿主实现细节或进程管理。不能拿它直接当硬件指令数或 CPU 时间。

具体正常路径另外有：128 次 raw-word loader 调用、128 次 Q16 入口调用、128 次其 magnitude helper 调用；1 次 gate 外部调用；1 次本地 allocation attempt；128+P 次显式 scratch borrow/end。source stack-frame 仍由真实 emitter 校验，未以此手算代替 stack admission。

完整外部快照只有 512+12384=12896 bytes，但源码逻辑读取是：body 预扫描 12384 bytes、query paired loads 1024 bytes、访问球的 radius $8N$ bytes、center 距离读取 $8P$ bytes、scratch 读取 $8P$ bytes，另有 scratch 写 1024 bytes。外部 buffer snapshots 在 Agent 中不计入 Core heap ledger，必须另列。跨多个 workload cases 的重复 body 字节也不能视为一次免费缓存。

## 8. 固定 body 的责任边界

当前已知原 gate body SHA 为 61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744；原 rule SHA 为 4d408add4bf6764dd6daeea5272c6fe1ca68f3900f3ee6f39b815ea152acad01。它们从已读 root 计数器的硬门得到。这两个身份不等于本新 12384-byte binary pack 的 SHA；后者尚未构造/读取，明确 pending。

未来 byte-only pack 必须从该同一 sealed body 按原顺序取出精确 Q16 centers/radii，做无损 little-endian 编码，并记录 source digest、完整 pack digest、逐段长度和 range checks。不允许训练、再量化 center、改变半径或按新64结果调序。parent/model 的非编辑 body 身份还需沿用原实验已经检查的 lineage；这个纯门不加载、比较或执行模型权重。

每个 workload case 固定 query 和 body 的完整 bytes_hex；context 绑定不可变 workload artifact，expected.buffers 必须包含两份大小与 SHA，reference/native 每次都从相同原 bytes 创建快照。Core range pass 不能替代来源 digest，encoded pack digest 也不能自行证明其来自原 parent/body/rule。正式数据 workload 尚未就绪：原早停 input 的前76点仅带旧 Q16 字，不能从这些量化值反推原 raw F32 再冒称相同原输入；必须恢复原来已封存的 raw F32 bytes 或明确测试的是另一个代理输入。

本门只解决量化距离/路由，不实现 F32 矩阵乘加，也不证明更换模型 head 后的 native logits、margin 或新的知识保持。

## 9. 主要来源与未读范围

- [固定 schema registry](https://github.com/TrillionniumFoundation/Hepta/blob/2c9b23acfc4d25293797acc22221b1cf0e3e443c/hepta/hia_schema.py)：v9 在 v8 基础上增加 fixed-width byte memory；schema 名称不是验证回执。
- [固定 borrowed-byte ABI](https://github.com/TrillionniumFoundation/Hepta/blob/2c9b23acfc4d25293797acc22221b1cf0e3e443c/hepta/hia_native_byte_abi.py)：export manifest、native packed status、外部指针假设。
- [固定 Agent buffer adapter](https://github.com/TrillionniumFoundation/Hepta/blob/2c9b23acfc4d25293797acc22221b1cf0e3e443c/hepta/hia_agent_buffers.py)：immutable snapshots、external roots、正常返回与停止资源观察。
- [固定 Core verifier](https://github.com/TrillionniumFoundation/Hepta/blob/2c9b23acfc4d25293797acc22221b1cf0e3e443c/hepta/hia_program.py)：本次仅阅读 manifest 所列范围，不声称整仓或完整已部署 selected-owner 闭包全读。
- 此包内 contracts 三原件来自既有真实 HIA discovery 留存；不是本次 fresh discovery。它们的 bytes/SHA、完整阅读与局部阅读覆盖都在 SOURCE_READING_IDENTITIES_V1.json 中。
