# 原生 Q147 唯一末点：RN32 与原始 46,686 条件接口

## 1. 当前状态与目标

这是新的独立单末点诊断合同。当前只有源码准备，尚未运行端点绑定、参数舍入、候选写入或精确门。原生 sweep 的实际完整末点、实际收集终态和 HIA shared admission 尚未绑定，入口保留不可运行占位值。

共同编译已经真实完成一次，使用同一原协议、13 输入和入口。其实际 RESULT SHA256 是 `f24225b238e6da3090b650c099c5d6b2f91d7fb76a3fa2fb460403a212d63167`。本接口使用那次输出的完整八个 shared 文件，原字复用 Neuron 的 loader、整数 RN32、独立邻点检验和 exact_final；不再次编译比较、不生成标签、不重新选择 witness。

该接口把唯一原生 proposer 末点接到原始精确检查，使后续可以与同问题固定 Adam 末点比较。它不证明优化收敛，不把数学可行性等同于 Actor、交易收益、NDU 根价值或新 OOS 表现。

## 2. 唯一端点与来源

原生程序初始化 `x = v`，v 是原 R3 的绝对 Q147 参数，之后更新仍在绝对坐标进行。末点直接舍入，绝不能再加一次 q0。固定布局为前三个 Q 头各 48 权重和 1 bias，连续共 147 字；原 B49 后接组成 196 字完整头。

只接受原一次 27 调用、13,459 行 sweep 的 `native_outputs/26.bin`。它长 129,224 字节；384 字节 header 后的 1,176 字节是唯一 x。最后批次起点 13,312、长度 147、下一游标为第 1 sweep 的第 0 行。代码检查原完整 RESULT、POSTCHECK、CALL_RESULTS、PACK_MANIFEST、source/data binding 和全部 27 调用链，不接受早期输出、文件存在推断、另一 key 或替换初始点。

原 29,003,840 字节输出流无压缩分七片。完整保全原件后，独立只读字节抽取步骤核完整源片 SHA、按原 PACK_MANIFEST 段提取第 26 号输出，生成明确标注为新抽取记录的 receipt。consumer 逐字核末点、原对象 pin 与源片 pin；不会把局部 range hash 当成完整源片核验。七片原字仍须保全。

实际 carrier 终态字段只在原始回执出现后冻结。模板要求从完整原 JSON 字段检查 child exit 0、parent exit 0、timeout false、collection complete true。字段路径及语义由根审实际来源，不能从没有日志或单独 controller exit 0 推断科学成功。端点证据 ZIP 的所有成员以完整字节和 SHA 绑定。

## 3. 原 native 内域与新诊断分开

原生程序已有一次 exact projection postcheck，覆盖 13,459 条 F64 系数半空间，并另算完整 196 字到原 parent 的 R4。本接口只引用保存结果，不重做它。其 `rounded_F32_candidate_created=false` 和 `same_linear_domain_and_radius_admitted` 保持原意，永不修改原 RESULT。

原 native postcheck 若完整执行但内域 false，本接口仍可对同一唯一末点做新协议授权的 RN32 和原门检查，用于报告真正保存后的原约束结果。此举不替原 planning 放宽成功条件。非有限输入、F32 溢出、转换/存储不一致或来源不完整会中止并保留前缀，不能换早期点、投影、裁剪、缩步或重解。

## 4. RN32、实际提升与唯一候选

每个有限 binary64 原字由已审整数算法直接舍入为 binary32，采用 round-to-nearest ties-to-even，保留有符号零。另一路相邻有限 F32 点和最大有限数溢出中点检查每个结果，再用整数位运算精确提升为 binary64。没有 F64→F32 先行浮点转换或双舍入。

真实 `np.frombuffer(raw32, dtype='<f4').astype('<f8')` 的 147 个实际字必须全部等于整数提升结果，包括 ±0 和 subnormal。FE_TONEAREST 观察不能替代此项。

只替换原 R3 模型前三个 w2 行及对应 b2。全部非 Q 字段在规范 JSON 意义上完全相同，包括 body、Belief B49 和 law 数据。B49 保持原 binary64 字，不假定它原本是 F32，更不再次量化。

唯一候选写入隔离目录 `QUARANTINED_CANDIDATE_MODEL.json.gz` 后，真正读回文件、完整比字、解析并核 196 字等于 147 个精确提升词加原 B49。候选失败也保留，不写生产权重或部署指针。创建意图与完成分别计数，失败保留部分输出。

## 5. 参数域诊断

每坐标报告四项：原 x 是否在精确 inner interval、是否在 directed F64 inner interval、实际 RN32 误差是否小于已保存原 delta，以及舍入后是否在以原 parent 为中心的原 outer box。

inner 与保存的统一 delta 是构造充分内域的依据，不是所有原约束的必要条件；失败不能跳过新原门检查或替换候选。RN-even 正确性独立证明。outer box 单列，并与原 46,686 条件合取报告。

完整 196 字平方距离相对共同编译绑定的原 parent 计算，不相对 native 初始 q0、历史 939b 或刚量化的点。半径平方仍为 16。

## 6. 原 46,686 条件复用

固定 Q 精确有理式为

\[
Q_a(h)=\sum_{j=0}^{48}h_j q_{a,j},\qquad a\in\{1,2,3\}.
\]

每个 active 行检查保存的 `Q_w-Q_u-rhs >= 0`。STOP/terminal 对 Q 的零贡献与固定 Belief 部分已在原 rhs 中处理；不重算 sigmoid、tanh、log 或新误差界。原 active positive margin 已包括对应 tie 处理，不能改成另一排序合同。

计数为旧 active 8,865、新 active 4,300，合计 13,165；旧常量 11,094、新常量 6,022；固定 B trust 16,404；完整 R4 1 条，共 46,686。固定常量/trust 从原保存的 exact rational 值重做标量比较，复用前提是所有非 Q 字段保持原值。不重做 8,202 个 B dot。

active Q 线性型用共享保存 H 的原 binary64 字对应精确有理数求值，缓存最多 26,330 个 Q 型、1,290,170 项，必须报告实际数。这里有新的参数依赖线性求值成本，不能把“无 Actor/body forward”说成“没有任何前向数值工作”。

输出分开记录原 native 连续内域、本次 RN32/domain、本次原 46,686/R4、原 outer box 及两者合取。任何结果都不自动获得 Actor、NDU、根收益、OOS 或部署资格。Adam 比较也须使用同源同数据和同最终检查，并分别列出训练、native sweep、共同编译、RN32 与原门成本。

## 7. 输入、资源、失败及不可运行模板

预计 11 个正常 private inputs：原八 shared、端点证据 ZIP、source bundle、最终协议。八 shared 共 6,660,523 字节；其余原件出现后才核真实总账，保持 16 文件、每件 4 MiB、总 8 MiB 原门。没有扩 cap 或把私有数据嵌入执行源码。

沿原科学封套：CPU soft/hard 45/46 秒、wall 60 秒、AS 1 GiB、FSIZE 4 MiB、NOFILE 64、CORE 0、一个 CPU、nice 15；内部 whole-process CPU 40 秒、entry wall 55 秒。runtime_guard 原字保留。新执行只允许 bind/load/freeze/exact_final 各一次；0 native target、optimizer、training、compiler、Actor/body/Belief/DP、新标签或 witness 选择。

profile 使用直接 `os.uname` 元数据，避免通用 platform formatter 的可选外部命令回退；不改变数学 profile 或 deny filter。阶段成本包括未完成块，并报告整进程 CPU；entry/归档关闭和 carrier 总成本须由原始后置回执补齐。

SOURCE_ONLY 模板的 `PROTOCOL_SHA256` 不是合法 SHA、`draft_not_runnable=true`。HIA admission、实际末点、来源包、四项真实终态字段和最终总账仍未绑定。先静审源码，待原 native 完整输出真实出现再冻结原字、重核入口/总账，根最终准入后才运行。旧科学任务 UNKNOWN 不因此改写或重放。
