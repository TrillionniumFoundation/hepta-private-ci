# HIA 26-limb 精确 F32 投影：56 项实际资格报告

## 实际结论

独立研究内核已经完成一次冻结的 **56 项原生功能资格，56/56 通过**。40 个语义例返回与独立整数参考和事先固定的区间字面量一致；16 个输入拒绝例返回正确状态，输入、output、workspace 及整页外围字节全部保持预期。56 次原生调用的完整原始页流与参考页流逐字相同。

这闭合了一个具体工程组件：在明确容量内，以 26 个 u64 整数肢读取精确有符号有理阈值，投影到有限 F32 数值 rank 的半线交集。该内核不选择模型参数、不修改权重、不运行模型或 NDU，也没有把此前 scalar52 的通过记录代替本次新资格。本次没有梯度训练、Actor、DP、旧52重跑或 live provider 更新。

资格依据是固定输入的独立数值/完整字节对照，**不是全输入机器 refinement 证明**。当前 installed HIA 的 scalar/64ops无环合同也没有因此扩展到这个有循环、借用缓冲区的研究 profile。

## 1. 唯一执行与原件身份

科学 key：`wsp601614-hia-project26-56-20261221-v1`。冻结协议 SHA256 为 `47853e70d9e05bb2f10ed70c923bb0835bd091c3c75d64e28d705f02a941afd2`；冻结请求 SHA256 为 `94a09db506cd6a774040253ad7da54405da7dfac09a77cedae51ac06f42b3c87`。

根节点先完成全部 149 项输入的 20,561,427 字节原字/权限核查，再唯一派发该请求。原工具为 chunk981488、session69023；只读轮询 chunk059261 收到 exit0。不存在第二次 target、reference 或编译执行。

关键实际原件如下；完整正文和所有二进制原件随实际私包保全。

| 原件 | 字节数 | SHA256 |
|---|---:|---|
| RESULT.json | 4,139 | `6be7f91472945af0b2b48c7a09d36becf46f815888e6c3497957730f8275789f` |
| LAUNCH_RESULT.json | 1,792 | `561c82c34cca394c5f71e6cc5062ffab181ca5b3b73380c173ac9c4d64abf677` |
| COMPLETION.json | 417 | `8fd4a0e037e70f3c0941796c76508596a8eeb2c59bbbe99d071e5ca292efebc9` |
| PROJECT26.so | 51,136 | `2df0373df30cf3a77daf711ff43aec0b25f4f2445455f8a7a9743a4e1caf613d` |
| NATIVE_FRAMES.bin | 691,712 | `2af97bd3daca12e62793969885e5467d3ea1724a691861c6d82c9788ebca5867` |
| REFERENCE_FRAMES.bin | 691,712 | `2af97bd3daca12e62793969885e5467d3ea1724a691861c6d82c9788ebca5867` |

原执行目录实际共有 22 个文件、2,612,288 字节；独立 claim 为 651 字节。completion 所列19个/2,606,851字节是三个父终态 metadata 写入前的集合，不能误当整个目录字节数。22原件加claim合计2,612,939字节，未依赖压缩率。

后置只读复核没有调用目标、参考、case factory 或编译器。其原报告 `SAVED_ORIGINAL_BYTE_REVIEW.json` 为20,815字节，SHA256 `f603e02fabf533cf80dedcad5ce2617ec613ab88b4b23738130794195b7ae7bd`，包括全部56帧的绑定、149输入原字不变、完整事件和40个实际导入 Hepta 模块来源核对。

## 2. 数学域与原生 ABI

输入精确表示 `(-1)^negative N/D`，其中 `0 <= N < 2^1617`、`0 < D <= 2^1075`。D 的上界是包含端点的，可能需要1076位。N/D 的两个 magnitude 均使用26个little-endian u64，共1664位；符号独立，没有把过宽输入静默截断，也没有将大整数或阈值转换成 F64/F32。

结果是给定有限 F32 数值 rank 区间与 GE/GT 或 LE/LT 的交集。`K=0x7f7fffff`，`M=0xfefffffe`；两个浮点零字在数值排序中合并成 rank K。该合同不决定将来参数文件中的正零或负零字。空交集是成功算术结果，使用 canonical packed word1。

新 HIA 文本47,101字节，11个函数、103个块、504个类型化操作。范围检查先于 N<<149，避免把输入容量和中间量容量混为一谈。小商使用k24..0共25个比较位置，bit24用于拒绝超出24位商的内部状态；余数和sticky使用全部26肢。LE由有符号阈值的精确数值反射得到，并在无符号减法前处理past-end边界。

实际使用研究 profile `hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1`。三借用缓冲区展开为六个原生参数；返回值是完整u64，高32位是wrapper status，低32位在wrapper=0时才是Core状态。本次所有56个wrapper状态均为0，Core返回逐原字比较，没有用u32截去拒绝信息。

全部动态导出恰为 `ip_bitlen64`、`ip_pack_positive_grid`、`wsp_f32_project26`。两个scalar helper按编译器默认规则导出，但本次外部直接调用为0；唯一外部目标为最后一项。ELF imports 恰为abort和memset；普通libc、loader和caller分配活性依然是明确的受信边界。

## 3. 实际用例与拒绝行为

| 组别 | 个数 | 实际结果 |
|---|---:|---|
| 跨 limb 借位比值 | 16 | 全部投影到事先固定的正确有限区间 |
| 宽端点、正负、严格/非严格、零与子域 | 24 | 全部完整输出及workspace匹配 |
| 输入长度、header、control、domain及容量拒绝 | 16 | 全部正确返回且无写 |

语义例包含正负1的四种方向/严格性、半个最小subnormal、最大有限F32及其外侧、包含D=2^1075端点、跨完整分母的sticky、最大准入N以及数值负零。拒绝例包含N容量越界、D上界+1/额外高位、D=0，以及header、rank域和实际长度不符。

Core1–7的拒绝全部发生在output和workspace写入之前。这里实际覆盖的是冻结的16种输入，不将其扩大成全部非法输入组合的证明；合法域内的内部status8没有故意触发，也没有故障或进程异常注入。

每次调用都保留三张完整4096字节页：input只读，output/workspace初始填充值固定，body从offset32开始。完整外围区域一并核对。56次共168个映射、56次只读保护调用、168次正常关闭，关闭错误为0。Input页、两个输出body、workspace全部1040字节以及页内其他所有字节均相符。

三个原始帧流合计2,075,136字节。参考与原生两个流整体SHA相等只是摘要证据；本次验收实际读取并比较了全部字节。父进程和后置只读复核也分别核对了全部56个帧序号/长度/返回码/字面区间，不只信任worker的passed布尔。

## 4. 参考独立性与完整次数

参考采用完整有限F32 rank的二分查找和整数交叉乘积，没有复制原生的binade/小商算法。Workspace期望由闭式bigint量生成，而非模拟limb移位或借位。

实际操作为：1次assembly、3次primitive Core verify、2次机器发射、1次共享编译；原链接器version查询和真正shared link各1次。固定case factory1次，reference56次、target56次。参考累计1,273次rank比较、30次bigint divmod，均在冻结的1,280/40上限内。完整180条事件中的逐项intent和return顺序与最终计数一致。

所有执行过的40个Hepta模块均来自原99文件闭包，所有149输入在实际执行结束后仍逐字相同。编译器固定到Hepta `a2bc7dd6d479ca667098b83bc4c9fcce87e92580`；本次没有更改shared compiler、live provider、选择器、机器计划或当前运行模型。

## 5. 实际成本及解释限制

| 计量范围 | 实际观察 |
|---|---:|
| wait4完整child CPU | 0.850455秒 |
| 父监督/收集CPU | 0.100749174秒 |
| 上述聚合CPU | 约0.951204174秒 |
| 执行wall | 0.857876369秒 |
| 后置收集wall | 约0.064037123秒 |
| 三个终态metadata写入前wall | 0.921913492秒 |
| wait4 maxrss | 48,984KiB |
| 采样最大live RSS | 50,028,544字节 |
| 普通清理信号 | 0 |

原worker记录assembly CPU43,818,562ns、显式emit CPU91,989,982ns、包含内部emit的compile CPU74,022,120ns。编译阶段的wall包含普通链接子进程，不能把这些阶段与整体worker/wait4成本重复相加。

参考累计wall2,134,174ns，target累计wall2,283,786ns。参考CPU和case factory CPU返回0，target累计CPU为4,122,950ns。短调用的process_time计量存在分辨率/量化影响，甚至不能据此要求每个聚合CPU读数小于所测wall；保留原字数值，不解释为零成本，不计算速度比，也不声称原生快于bigint参考。这是功能资格，未新增benchmark。

45/46CPU、55秒worker alarm、60秒wall接受门、AS1GiB和完整8MiB封套均保持原冻结值。此次没有超时、重试、未回收子进程、poison输出或unknown前缀。上述运行成本不包含此前源码写作、数学推导、元数据准备与后续Library/Git保全，不冒充全部Agent总成本。

## 6. 已闭合范围与下一接口

已闭合的是这一个有界宽整数投影组件的实际编译、明确ABI、完整返回、拒绝无写和固定56项功能对照。实际输入的容量判断会明确拒绝过宽N/D，绝不通过截位或浮点近似制造可接受结果。

接续真实all147数据仍需独立绑定原数学producer的N/D、符号、开闭端点、family域、原检查点和allowed-set身份；应复用本ELF而不重跑本56项。全量前缀/后缀逆像编译、真实模型行为、NDU/样本外质量、一般机器证明和live MCP可调用性没有因本次有限资格自动完成。

本次没有选择新权重点，因此也没有模型质量提升或回滚收益可报告。该组件提供的是后续权重级规划所需的精确边界操作，以及在输入/容量不符合合同时可靠拒绝的研究基础。
