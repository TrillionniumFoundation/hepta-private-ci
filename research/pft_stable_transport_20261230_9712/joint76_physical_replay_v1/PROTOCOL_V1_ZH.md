# 同版本公共乘子的四物理块重放：待审执行合同 V1

状态：仅源码。没有导入、AST 检查、资格执行、实际重放、模型调用、作业派发或权重发布。代码不包含进程/文件/网络入口；根代理审阅后可复用已有有界外层。这里的四块是 128 个特征坐标的固定分区，不是四个运营商、四台已运行机器或四份独立求解。

## 1. 固定数学对象

令 X=[K,F]∈R^(128×76)，列序严格为旧保护32、原 teacher12、已曝光父特征32。P∈R^(3×128) 为原 F32 父行的精确实值。Q=[0_32,Dᵀ,0_32]；D 是原 36 个 wanted_delta_f64 字串所表示的精确 dyadic，不能改成旧存储 Y 的 teacher 位移。原 witness 已保存共同 Λ∈Q^(3×76)、绝对候选 W*=P+ΛXᵀ 和最小半能量。

坐标分区固定为 [0,32)、[32,64)、[64,96)、[96,128)。worker s 仅需共同 Λ、自己的 X_s∈R^(32×76) 与 P_s∈R^(3×32)，生成 U_s=ΛX_sᵀ、W_s=P_s+U_s、C_s=U_sX_s、e_s=||U_s||²_F/2。此处不求 Gram、不求逆、不运行原七次求解。

完整合并检查 ΣC_s=Q 的 228 项精确等式、Σe_s=原 sealed 半能量，以及每块 W_s 的规范有理序列 SHA 等于原候选相应块。merger 从 W_s−P_s 独立重算 C_s/e_s，不能只信回复中的数值。块内生成函数另检查自己由 Λ 构造的 W_s 与 sealed 块相同。

同一 Λ 给出 U=ΛXᵀ。若 UX=Q，则对任意可行 U+N 有 NX=0，因而 <U,N>=<Λ,NX>=0；||U+N||²=||U||²+||N||²。这说明唯一 Euclidean 最小更新。坐标分区使能量逐块相加；约束列分片没有这个独立能量结论。该证明针对精确有理候选，不能套到逐块 F32 舍入后的数。

## 2. 原件及 API

执行时只提供四份已经存在的完整 bytes，身份硬编码于源码 PINS：

- prepared/AFFINE_INPUT_V1.json：86463 B，1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316；
- SCHUR_WITNESS.private.json：2778927 B，7dabb75f9ca4d16675b3b6fda055dc914668eedbdc5d1797c8dcabed1d4b3031；
- SCHUR_SUMMARY.json：8293 B，a1436bcc61852f468775cde188afd1c1f2a6388b8cf695fae5bbb7d3f2550c21；
- OUTER_RUN_RECEIPT.json：6414 B，bc8f378e67c796da6ed0e6e8f3f494b57178e38fd8817d6021535c9c9f08fd0a。

四文件合计 2880097 B 是纯 API 的输入 bytes 总量；实际文件读取、传输、解包、源文件核验的额外字节及成本由外层记录，不能把此数冒充全部 I/O。直接使用已取回的 INPUT 原件即可，不必再次解包旧归档。archive efad138... 的身份作为原 lineage 保留；本 API 不宣称重新读取或核验整份 archive。原 checkpoint、NPZ、old Y 数值均不读取。

1. prepare(input_raw,witness_raw,summary_raw,terminal_raw,source_freeze_sha256,trace={})：核四原件全 SHA、原终态/链接、原 228 零残差及共同能量；只组装 common 与四个 packet，不生成新权重。
2. 根代理在任何 worker 使用前保存 common/packet 全字节和 context_sha256；它是本轮唯一准入的版本承诺。
3. generate(common,packet,expected_context_sha256,trace={})：每个 block 各调用一次，返回 reply bytes。四个 worker 可在一个进程顺序调用；若后来拆分进程，需另据真实终态计四个进程，不得把准备稿称为已多机。
4. merge(common,packets,replies,expected_context_sha256,trace={})：一次，必须 4/4 不重不漏。拒绝不同 context、父/数据/列序/乘子来源、重复块、错误坐标、篡改回复、不完整集合和非规范有理数。

实际研究数据目前只通过旧公开 metadata 与源码核对接口；本轮没有解析真实 witness 数组。以上四原件必须在未来调用中真正通过硬 SHA 门才产生实际 packet 身份。禁止预先填造 common/packet/reply SHA 或成功回执。

## 3. 规范 wire 与版本门

外层须在导入两个模块前按新 SOURCE_FREEZE_V1.json 逐字核验，向prepare传入该真实freeze的SHA；源码不自行读文件，不能验证调用方谎报的源身份。common绑定此replay_source_freeze_sha256，所有worker使用相同source冻结；本模块不是恶意Python调用方的安全隔离。

common 绑定旧 source commit、source freeze、四原件完整身份、原 original_context、父完整 head SHA、capsule SHA、三行 ID、76 列角色/顺序、四个坐标区间、共同 dual、Q、sealed 能量、四个 packet SHA 和 sealed 候选块 SHA。original_context 的 stored_f32 字段仅保留旧问题来源，不能把 old Y 变成可行 equality target。

packet 只携带 block/range、本块 feature 与父行的 little-endian F32 bytes（小写 hex）；features 的顺序是 76 个连续 32 维列向量。每包 feature 9728 B，父行384 B，原始数值 payload 共10112 B；wire 是 JSON/hex，必须计实际编码字节。

所有输出与跨节点输入为 ASCII、排序键、无空格、末尾一个 LF 的 JSON。有理数用规范 numerator_hex/denominator_hex；分母正、gcd=1、零必须0/1。SHA 覆盖矩阵轴/序列所在的完整规范字节，不只覆盖无序数值集合。common 的预期 SHA 必须由可信调用方固定，不可由 worker 用自己提交的 common 临时替代。

函数不维护真实参数 owner 的 generation/epoch、持久 reservation 或生产 CAS。expected_context 只完成这次数据重放的版本拒绝；跨调用者的活动版本切换仍须真正 owner 准入。不得把传入一个自称 current 的字串当成外部 CAS 已通过。

## 4. 上限与成本

canonical Fraction 输入/返回值最大32768 bit；这是规范分子/分母的门，不是所有 Python 临时整数的门。受检 add/sub 可产生至多65537 bit 的临时整数；Fraction 约分、JSON、hash、切片和解释器指令不等于 arithmetic ledger。

每个 generate 正常路径29473个受检有理 add/sub/mul：U 的14592、绝对候选96、C 的14592、半能量193。四块合计117892。merge 正常路径60668，包括384次 W−P、完整回复重算、四块汇总与228个最终残差。计划合计178560；逐入口硬cap为 prepare1000、generate31000、merge65000。prepare 的数据解析/有理验证也单独计数，但没有 solver 调用。数值 F32 解码每个 generate2528字、merge10112字，完整计划20224字；准备阶段只切 bytes。旧Y的1536 B随整 capsule 被 hash，但不数值解码。

每次调用的 caller-owned trace 记录 attempted/returned/validated、最大规范位宽、每次 hash字节、JSON 编解码、负零、F32 解码以及普通异常类型。失败不重置 trace；不捕造没有进程终态证据的零成本。代码不计 wall/CPU，外层必须对科学 child 完整 wait4；若句柄/终态未知，则保留 UNKNOWN，不换key重放。

wire硬cap：common4 MiB；每packet32 KiB；每reply8 MiB；merged8 MiB。这五类数值 wire 的唯一留存上界44.125 MiB；四原输入另计2880097 B，并给trace合计1 MiB、源/协议/终态合计512 KiB，因此整批产物硬上界取50 MiB，不依赖压缩率。相同common的四次网络单播计四份流量，落盘去重不能冲减通信账。若只记录回复摘要而不保存原 wire，不能声称完整通信审计。prepare 返回实际 common 唯一字节数、四次单播共用字节数、四个包长度；merge返回实收common/packets/replies的字节数。真实worker开始/结束、发送/接收、失败/重复拒绝、源/输出hash、持久化与归档成本仍由外层分别记录。

建议单机首次 replay 采用已有正常有界外层：单核，256 MiB，CPU120/125 s，wall150 s及独立有界cleanup，总产物≤50 MiB。此预算尚未获本轮执行准入，不能把它当运行结果。若改成四子进程，不能继续使用一子进程 wait4 覆盖声明，须先修订准入；本文件不增加新wrapper。

## 5. 最小区分性检查与发布界线

未执行的有限检查建议：有效四块重放；缺块；重复块；旧 common SHA；替换某块的父/feature bytes；相同 context 下篡改回复 response/energy；错位矩阵坐标；未完整合并时要求发布。负控制应进到对应 binding/数学门，不以修改生产 pin 或从生产核生成 expected 来伪造通过。不要重跑原 solver、旧 RNE22控制、模型112/152调用或旧 suite。

任何单块 reply 都写 global_feasibility_verified=false。完整 merge 最多写固定特征的精确 228 等式与 sealed 候选相等；owner、F32、native、质量、多机执行一律仍 false。F32/native 边界复用既有独立存储后处理或已保存结果，不在这里再cast，不用 exact 能量替代存储能量，不把新增32已曝光点称 fresh holdout。

未来cohort identity接线必须明确：code_sha256绑定本轮执行代码closure，tensor_map_sha256绑定tensor名/dtype/行ID/物理坐标，data_manifest_sha256绑定完整特征和来源，objective_sha256绑定固定Q/metric，dependency_manifest_sha256绑定spec及任何实际native依赖。该映射目前只是待准入方案，未提交cohort请求。

未来真正发布必须先具备与此父版本一致的已封存F32参数对象、受支持的 owner/API、真实完整合并结果和独立存储/原生验收。四个坐标块属于同一 lm_head tensor；runtime cohort目前拒绝把同一tensor拆成多个member，因此应在coordinator完整合并后一次提交最多384项精确字节编辑，不能分四次部分发布。
