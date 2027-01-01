# Variable24 V2 独立静态审阅

## 结论与证据范围

结论：**对固定准备树 d66872719ddb52f9d1c928893af7752807c2fe24，未发现必须修正的源码、字面预期或准入接线问题。** 本结论供 Root 决定是否按既定协议运行；它不是 HIA 准入回执、实际资格结果、机器代码全输入证明或执行授权。

审阅仓库为公开的 TrillionniumFoundation/hepta-private-ci，目录 hia_variable24_v2_prepared_v1/。26 件文件均按 Git blob 取得完整文本并核 bytes/SHA256。完整阅读新 RUN、CHECK、字节 fixture builder、协议/请求/来源说明、24 个 oracle 对象及本包契约依据；对 workload 读取全部字段，独立展开其字节描述符、检查完整 SHA，并按 header/record/原始词分组检查全部字节，没有运行被审 builder 或 gate。Core 及 byte ABI 与此前已全文审阅的固定原件逐字一致；本次又核 ABI 原文、关键入口与新用例的对应关系。

本轮只做 Git 只读、文本/JSON/字节身份比较及报告作者化。RUN、CHECK、PREPARE builder、Core、VM、native、HIA、模型、云资格的执行次数均为 0。未修改作者源码、commit 或 ref。“核对通过”仅指静态阅读与元数据一致。

26 件源身份见 REVIEW_IDENTITIES_V2.json；冻结核对、继承段身份和 24 项字节元数据摘要见 REVIEW_BYTE_CHECKS_V2.json。原完整 source/workload 位于上述固定树，本报告不重复复制。

## 1. 冻结与来源

SOURCE_FREEZE_V2.json 的 24 项 bytes/SHA256 全部对应；DELIVERY_MANIFEST_V2.json 的 25 项（另含 freeze）全部对应。当前 Core：

- blob f619eaf7537157478fdc7f97fe95be4dcb4eb3b9，33359 B，SHA256 85f21fd7b72cf0617585d5d551ef32c2bf2026b4c56027f8e7b7c84c932785aa。
- 只去原末尾 LF 后为 33358 B，canonical SHA256 a3c8e04cf089c5278dfa853b4efb9dbf2726b2ee63ff2736ad920885972b9936，与请求一致。
- 未替换算法；4 函数、27 blocks、195 source ops 的原准备身份保留。

RUN blob 66b12c06062899a83a16d27e71cbe5249a6fffe3、CHECK blob 0483f006f5b02a07aedcbac88bd3028b3265ad1a 与各自 freeze 一致。请求 canonical JSON 与 workload 紧凑 JSON 的末尾 LF 序列化也恰与 CHECK 固定哈希一致，不会仅因键序/换行导致必败。

backend、validation、artifact 三份本地契约的原字节哈希与请求 profile 相同。当前性仍须由未来 context/proof/build 和 installation 锁定；历史成功 profile 及一次新 discovery timeout 不能自行证明服务此刻仍可用。包中正确保留这一区别。

## 2. 24 项字面预期

下表采用 oracle 的 0-based index。每个 query/body 的原字节长度、SHA、两个 generation 参数、returned u32 和两份 readbuf 期望均逐项相同；总外部 snapshot 字节为 31752 B。未调用 gate 来产生 expected 值。

| 项 | 字面条件 | 应返回 |
|---|---|---|
| 0 | N=1、零中心、generation 全 64 bits 为 1、两半匹配 | 1 |
| 1 | N=2，第二中心命中；高半 0x80000001、低半 1 | 2 |
| 2 | N=12，仅最后中心命中；非零高半 | 12 |
| 3 | 两中心都命中，固定顺序优先第一 | 1 |
| 4 | N=1、零 query 与偏置 0 的中心不相交 | 0 |
| 5 | query 全 -128、中心全 +128，距离恰为 2^55 | 1 |
| 6 | 同上，R=2^55-1 | 0 |
| 7 | header 高 generation 半不匹配 | 0x80000003 |
| 8 | 最大 generation 的低半不匹配 | 0x80000003 |
| 9 | 第一球原可命中，但最后中心坐标超 2^25 | 0x80000001 |
| 10 | 第一球原可命中，但最后 R 超 2^55 | 0x80000001 |
| 11 | body 合法，最后 query 词 NaN | 0x80000000 |
| 12 | 首 query 词有限但绝对值略大于 256 | 0x80000000 |
| 13 | query/body 均长 0，query 长度优先 | 0x80000000 |
| 14 | body 只有 31 B | 0x80000001 |
| 15–16 | magic 错 / version=1 | 0x80000001 |
| 17–18 | N=0 / N=65，均只有 header | 0x80000001 |
| 19–20 | dimension=127 / reserved=1 | 0x80000001 |
| 21 | N=1 body 多一个尾字节 | 0x80000001 |
| 22 | 最后 query NaN，同时最后 R 非法；body 检查优先 | 0x80000001 |
| 23 | record 非法且 generation 不符；generation 优先 | 0x80000003 |

第 5/6 项手算：Q16 坐标差为 256·2^16=2^24，128 项平方和为 2^7·2^48=2^55。闭球比较必须允许相等，第 6 项也确实要走完全部 128 坐标才拒绝。第 0/1/2 项覆盖全 64-bit 最大 generation 和高半符号位为 1；全过程不将完整 u64 转成 JavaScript Number。

第 9/10/11 项分别区分先验完整 body 域、先验完整 query 域与错误的先命中即返回。第 22/23 项检验错误优先顺序。它们是可区分的有限控制，未穷举全部坏格式或全部 generation。

## 3. ABI 与状态空间

主函数参数为 readbuf、readbuf、u32、u32。borrowed-byte ABI 将两份 readbuf 各扩展为 pointer/length，再加两个 scalar，共六个 SysV 参数字。本包 hia_native_byte_abi.py.txt 原文先按声明类型保存输入，generation 两半分别规范化为 u32；不必也不应在外部合成为不精确的 JavaScript u64 Number。

必须分开三种状态：

1. Core 返回的低 32-bit 值：0、1..N，或者 0x80000000..0x80000003。
2. borrowed-byte wrapper 的高 32-bit ABI 状态：extent/null/address/alias 等拒绝不进入 Core。
3. native worker 进程的 return_code/终态：正常有限测试须成功退出并完整留存。

合法观察到 Core 的高位错误码仍是 returned u32，不能误当 native 进程退出非零，也不能将 ABI 错误的高 32-bit 状态截去后冒充 Core route。CHECK 要求 normal native 终态、return_code=0、无 traps，并逐条核 expected values/buffers，未发现混淆。两只读外部 buffer 由 adapter 以不同 live allocation/root 提供；它们的 31752 B 全 workload backing 不计成 Core 私有 heap。

零长度 descriptor 在 wire 允许；wrapper 在长度 0 时不要求非空 pointer；Core 的 query 长度门决定第 13 项。extent cap 33312 B 是每个借用 buffer 的协议上限，不代表本次执行了 N=64。

布局仍是 32+520N。N=64 合法 body 为 33312 B，纯 hex 长 66624 字符，超过现有 inline_utf8_characters=65536；这是尚未解决的运输边界。当前 workload 55423 B、Core 33359 B 都在门以内。本包没有猜测 administrator capture root，没有更改 profile 或缩减规则来绕过 N64 缺口。

## 4. 继承生命周期的精确差分

独立读取 indexed13 原实际树 fecf105656ed916f422fa9f8fb5a99c4871de535 的 RUN/CHECK，核其完整 source 身份。RUN 以下段与旧源逐字相同：

| 段 | 新/旧行号 | 段 SHA256 |
|---|---|---|
| rpc | 55–80 | 37f4b20563eea9b7fecb1db04602f8522ad582b7a29084b3c7dd74baea7e9295 |
| operation | 81–117 | 7480a420831b72bb94c3e19bae6ba25e31cdf79c68de653f99f1f30b3ef50e3f |
| readCritical | 118–146 | ed4ab145094e238142b612680a82e9d8f4bf6122c40507beda3a84d326209b6e |
| resolve | 147–160 | e5a3cc9988b13669460bfe4d437e757f040bbf112f21fc87d7638bd1be054311 |
| verifyCheck | 161–174 | 8ccf3ec7ef854a5f278edd556f8b35ccd01ea4fbd68907d81c4c2cd6aead6dfd |

新差异集中于独立 namespace/state key、固定新 pin、24 个 byte fixture/generation/计数、主函数名及返回范围。CHECK 的 proof/measurement/native 终态链没有被削弱。

RUN 在首个 context 新操作之前启动 300 s 新调用窗口，最多 80 次工具尝试。8 个 mutation 步骤唯一且有序：两次 artifact registration、context、candidate、verify_core、emit、verify_encoding、evaluate。accepted 情况仅以相同 key/原参数协调，再观察原 host/job，随后原 key 收取；不会新建替代任务补 unknown。rejected、身份不符或 transport unknown 保留已观察结果并停止。到预算后不允许新操作；对已返回 durable identity 的终态观察不被伪装成取消成功。

critical read 只用返回的 artifact ref/cursor，最多每件 4 页、每页 65536 B、总 12 页/786432 B，完成全文 SHA 后才解析。80 尝试门覆盖本协议 8 个操作与 12 个 critical read 各至多 4 次 RPC 的既定上界。它不是整个服务器全进程墙钟保证；客户端计时、传输未知和服务端终态须分别保留。

CHECK 保留相同 context/candidate/canonical source/profile/installation/claims/assumptions/evidence 绑定。encoding_check 的含义是同实现重导 object/ELF 后一致性，不能升格为独立 native 语义证明；其成本属于这次操作，不应漏计。

## 5. 计数、成本与部分失败

源路径手算的每个角色合计为：

- 24 次顶层调用，9 次 owned allocation/drop，1804 次 local loan 开始/结束。
- 1025 次内部 quantizer 调用，781 个距离坐标。
- 已分配路径峰值 heap 为 1024 B，终态 owner/heap/local-loan/chain/chain-node 全归零。

两 VM 角色合计 48 次调用、18 次 allocation/drop、3608 对 loan；两 native 角色合计另 48 次顶层调用。四个角色的源路径量为 4100 次 quantizer、3124 个距离坐标。native allocation 18 只是按程序路径的预计，未称实际 allocator instrumentation。两角色使用同一 ELF，是固定功能观察，不是优化性能对照。

CHECK 在每条 VM ledger 核 steps 正且不超过固定 10,000,000、完整返回值/外部 bytes、owned cleanup 和两个 external roots。预期 allocation/loan 数独立于返回 ledger，没有取自身输出当 expected。部分检查失败时已有 counts/checks 会留下，不能提升成完整 48+48 通过。

RUN 成功返回也仅标 CHAIN_COMPLETED_PENDING_RETAINED_RESULTS_AUDIT、fully_verified_success=false。CHECK 完成全部限定核验后才标 FIXED_VARIABLE24_FUNCTIONAL_OBSERVATIONS_VERIFIED。后者仍要求另行保全 object/ELF 完整字节和成本归属。server CPU/RSS 为 null 不是 0；global ledger 只核完整 digest、保留在授权私有存储，不进入公共 peer。当前没有新性能结论。

## 6. 准入后仍需实证的边界

本包准备的是新 Core 对 24 个固定字面输入的普通服务链，不重跑旧 indexed13/gate140。静态无必修不等于预先写入实际通过。未来若 profile/installation 不符、任何一例失败、unknown、输出不全或原始工件未收齐，应保留真实结果并停止，不自动换 profile、重试新任务或修改 oracle。

有限方案明确未覆盖：合法 N=64 的实际运输/运行、分配失败码 0x80000002 的注入、全部输入 native refinement、真实模型/hidden 路由和生产 owner adoption。readbuf 的真实 lifetime/pointer 契约及可选已安装 byte-wrapper 选择依赖已冻结服务安装；源码原始参考路径不是对当前部署的单独认证。

就 Root 指定的本轮有限方案而言，没有额外修改要求，不建议为形式重复旧资格或增加无关控制。

## 7. 固定资料入口

- 本轮准备树：https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/trees/d66872719ddb52f9d1c928893af7752807c2fe24?recursive=1
- 原生命周期来源树：https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/trees/fecf105656ed916f422fa9f8fb5a99c4871de535?recursive=1
- Core 上一独立 peer 树：3f02d29ce81680e014d7977426d26dc1384eb24c；报告 blob 1623ac43b9b1dd8836b416cdf21f9b4d41f8fbf9。

这些树/blob 是固定源码身份引用，不表示发生了本轮服务执行。
