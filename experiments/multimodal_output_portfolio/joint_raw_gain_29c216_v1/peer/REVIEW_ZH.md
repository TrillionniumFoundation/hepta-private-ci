# Joint Raw-Gain V1 独立源码与接口审阅

## 结论与实际执行边界

对 `ndu_joint_raw_gain_v1` 的冻结源码清单 `9159d14f07ed49e988f6ae9b8c3a684fe4da53c3e07be16b95aae18858f6d5ff`，在本报告限定的两行、同 parent、固定十案局部资格范围内，未发现确定的数学符号、形状、导数接线或正常执行阻断。可进入 root 的独立源码准入、原环境预飞及唯一实际资格。此结论不是实际运行成功，也不保证尚未测量的记录体积、峰值地址空间、墙时或 FD 结果会通过。

独立检查只运行标准库文件身份、ZIP/packet 全字核查及 AST/compile；未导入或调用候选、NumPy、模型、codec、VJP、exp/tanh、QP、HIA 或 H，未读新目标、远端文件或修改 Git。所有作者冻结原件保持不变。原作者的“source only”状态仍成立。

## 1. 已核的具体来源和覆盖

- 全部 228 payload、229 ZIP 成员、229 packet 解码成员逐文件与冻结清单及本地原字相同，ZIP 读至 EOF 并核 CRC/SHA。不存在把目录清单当全文的情况。
- 186 个 paired 清单成员及其原 manifest 共 187 件、6 个原 H2 模块，共 193 件继承原字。六个 H2 模块还与保存的完整 H2 manifest 对照。
- 全部 114 Python 文件只做 AST/compile 检查。此次编译器未报告 warning，AST 中也没有任何 finally 内的 return/break/continue；这不是在未来 ROG 环境实际运行这些源码。
- 15 个新 Python 文件及五份主文稿全文审阅；原 H2 raw/engine/calls、typed Encoder/GraphView、原 RetainedView、旧 readout、composed、actuator、input/checkpoint 等关键路径按 `READ_SCOPE.json` 记录全文或明确片段。其余继承文件只核身份，不能据此称 193 个模块全部重新做了语义同行审阅。

主要冻结身份：HANDOFF 2943 B / `996c4cf676c55e9035085fc348cbbb14999f8823850a3995f4d99b5b45824c57`；SOURCE_ORIGINALS.zip 907332 B / `b4cec8b9bc6f41223231f1ace563fa4eb7fa68fc59efb4e520a2f8b4e577e95a`；SOURCE_PACKET.json 3447523 B / `8e8433d4a35ded795e1ed421c4534b0a1e78d5a7603f1dd11755e6c362964a2f`。完整独立元检查结果见 `IDENTITY_AST_RESULT.json`。

## 2. parent 的缓存流形是来源条件，不是任意字典的性质

`gain_parent.validate` 全查 physical400 与 composed.readout state 原字、owner/packet 身份、raw/output 形状和范围以及自身 seal。它没有额外重算或验证每个 numeric 输出等于 tanh(raw)。因此仅通过这个函数的自构 parent，不自动取得完整 VJP 的数学前提；内容 seal 本身也不是关于生成历史的证明。

本固定资格的构造路径能够建立所需来源：

1. 原 `natural400_learned_composed.forward` 同次产生 raw head 和 numeric tanh 输出；`modal_execution.prepare_root` 的原完整 Frame 与原公共四块返回被保全。
2. `modal_actuators.forward` 在选中 numeric 坐标保存 `new_raw`、`tanh_return` 和实际采用输出；非选中词严格 carry。其零 residual 分支复制原 head 输出，仍保留同次计算的 tanh 返回。
3. `h2_raw.root_from_actual` 从同一原 common-root 的各模态 tape 取相应 raw，输出取同一最后 Frame。它不以临时候选输出替换真实 parent。
4. 此处 warmup 固定为 mode 0、sign +1。物理状态实际执行 16 ticks、重组当前 readout/head，但 raw blend 只改变 text；三 numeric raw/output 均沿原父节点原字携带。`gain_parent.from_h2_node` 再全字绑定当前 physical/cache 和这些 persistent raw/output。
5. `with_boundary` 只改变声明的 boundary 并实际重组一次 composed；persistent raw/output 保持同一配对。`with_raw` 对实际扰动的 numeric 坐标同时更新 raw 和 tanh 输出，其他词 carry。gain/owner 案不重写该配对。successor 的来源也是同一个实际 forward 返回，但本矩阵未执行第二步 successor 资格。

因此本片将 numeric output 视为 raw 经原输出映射产生的冗余缓存，有清楚的真实调用来源。它不是将 output 与 raw 都作为任意独立输入的 VJP。资格中的 raw 方向也同步更新输出，未使用 atanh 重构。

还有一个必须保留的精度限定：上述是光滑实数表达式与原 F64 生成来源的对应。旧零 residual 分支、零 gain 的原字 carry、signed zero，以及 vector/scalar tanh 的实际实现，不给出“所有输出字节必等于另一次重新计算 tanh”的证明。本审未重新计算 tanh 来冒充这一证明。零 gain 的解析 gain bar 如需使用，只能解释为该光滑表达式在边界的连续延拓，不能称 F64 分支程序或准入谓词的导数；当前资格只对零 gain 做 carry/全费用检查，并未对其反向。

## 3. 四候选、raw-flow 与反向链

`gain_primitive.forward` 先预扣完整整数 work vector，然后从同一 parent.composed 真正执行四次原 `h2_raw.candidate`。每次候选的实际完整返回、原中间 stencil/tape 先保留，再进行原 validate。四份候选不依赖已更新的另一模态 raw；采用阶段才应用各自的 gain。

对固定候选 U、parent raw R、gain k 和 duration t，源码实现 d=exp(-kt)、alpha=-expm1(-kt)、R'=R+alpha(U-R)。text 输出未激活；numeric 输出应用一次新增 tanh。旧候选内部的 tanh 仍实际计算并保留，不能当作已省去的工作。zero gain 仍执行候选、exp/expm1 和 flow 算术，但采用分支复制旧 raw/output 词。

对 numeric fresh-output cotangent z 和已经位于 raw 层的未来 cotangent v，源码先形成 b=v+z sech²(R')；text 为 b=v+z。选中支持得到 alpha b 与 (1-alpha)b，gain 为 t d〈U-R,b〉，duration 为各 k d〈U-R,b〉之和。未选中 raw 直接接收 b。raw_bar 没有第二次乘 tanh 导数。

每个 candidate raw pullback同时包含固定原 head 路及新 residual 路的 feature bar。text `pullback_affine` 的 additional_features 只加一次；numeric beta/slot/18 项 design 对应原 forward。四份 feature bar 汇总后，源码第 208 行只调用一次 `learned_mass_readout.pullback`，再加 physical 恒等 carry。原 boundary 的 2/SPAN 链已经包含在旧 readout 中，没有另加同一项。旧 readout 参数 bar 仅保存为诊断；它不代表更新原 23 块。

本资格的生成器方向是冻结 warmup 边界下、只改变新步八个生成块的偏导；它没有把 warmup 中同一参数的历史依赖反传。physical FD 只覆盖八个 boundary 坐标方向，虽然 API 返回全部400状态 bar；duration bar 有解析实现但没有本次 FD 案例。四个固定方向即使实际通过，也不证明全参数或全状态 Jacobian 的统一误差、端到端 encoder 梯度、多层训练、hard codec 导数或 NDU 改善。

## 4. 实际工作账本与 HIA 边界

成功矩阵为十个 N2 forward，即 20 row forward、80 个真实候选；center 两行共 8 candidate PB、2 readout PB。warmup 的十个候选和 32 ticks 另计。原 Recorder 输入65、checkpoint61、每行 warmup44，总214调用没有并入80而消失。

原 candidate 工作与新 flow 工作确实分开：

- text 每个 class 为16个 feature乘法加1个 beta乘法、15个求和加 bias/head 两项，共17乘17加；每槽94类为1598各，四槽6392各。
- numeric 每坐标18个乘法加 beta乘法，共19；从零开始18次累加，再 bias/head各一次，共20加；原 tanh每坐标一次。
- 新 flow 每个选中坐标另有差、缩放、和，即1乘2加；numeric再有一次 tanh。每模态另保存 gain×duration、exp、expm1。

这些是已声明的局部算术计数，不是完整 CPU/费用账单：visible_stencil 的比例、聚合和范围检查，原 input/initial/head/readout/QVI，反向内部算术，文本 winner 诊断，seal/hash、数组复制、typed/fsync 等仍实际发生。文稿已把它们与局部乘加数字区分。没有按 gain 降价、免费零 gain、现金 tariff 或性能收益主张。

本资格没有调用任何现有 scalar native C0、HIA evaluate 或新原生算子。NumPy/F64 的矩阵、tanh、raw flow、exp/expm1、VJP及原 QVI 暖启动仍在 Python/其数值库路径。现有 Q13 u64 affine 的正式能力不能据此扩为本 F64 raw-flow 或全图原生能力。将来若 actor/QP 产生 gain，必须把真实控制返回、费用和 gain cotangent 的回传接上，不能把本片固定 gain bar 说成已完成控制器训练。

## 5. 无损 stencil 外引用和失败保全

新 Store 没有把80份候选再组装成一个超大总图。它只对完整 visible_stencil 子图建立外引用：首次保留原 typed graph；后续逐字段、dtype、shape、原词、顺序与 alias 拓扑比较。每个逻辑出现有独立 instance；同一原对象的重复引用保持共享。不同原对象即使内容相同，也只共享完整不可变内容，不合并逻辑实例身份。

`_project` 明确拒绝 stencil 后代与外图或另一 stencil 的跨边界共享。原 audio 常量 tuple 的风险并未被忽略；源避免把多个 audio candidate 或所有80返回合成同一大图。若实际仍出现不允许的跨边界 alias，正确结果是失败并尽力保留完整原图前缀，不能自动修改 alias 或放宽门。

同 identity 的候选仍先实际执行；只有与原全图完全比较后，才复用保全图。因此 candidate_cache 是记录复用，不是计算跳过。原图 part/array/byte CAS 逐原字保存并全读回；独立 GraphView 验证所有节点、pool、原 scalar/F64/Fraction、类型、别名和完整节点流。它不执行候选构造器或数值函数。

每个 entry 和 comparison 在返回 durable ACK 前都经过文件及目录 fsync；完整 readback 通过后才发 ACK。cap、write、比较或关闭失败不会变成成功。若保全设备或硬截止本身使后续失败原件无法写入，只有先前 durable prefix 能保证存在，不能承诺所有失败路径仍得到完整最终档。

## 6. 保存值验收器的实际范围

`verify_saved.py` 检查完整四份 normal 原件和两流、固定 argv/key/ROG 环境配置、whole archive 与磁盘成员集合、每个 blob、每个 stencil 与全部 projected graph，以及各 comparison/ref 身份。它核20/80/2/8、四 FD 原返回、zero-gain 原词比较、三类原 Recorder 账本，并从每个 case 的 forward receipt 连到实际四候选及同 cache/owner/flow。它不重新算 exp/tanh、候选、VJP或 FD。

一个明确但不阻断生产者执行的独立验收覆盖限制：`wanted` 当前没有另列两份 `gain.once_readout_vjp.request/return`；center case 的 `complete_reverse_return` 也未单独解引用到相同 `forward_identity`、probe seed 和 directional projection。那些记录均由正确源码产生并完整保留，且所有 typed 字节仍被读过；然而不能将现有 reader PASS 解释为已经独立逐边验证了这几个反向连接。作者协议实际明确的关键计数为20/80/2/8，本报告不替它新增或冒认已执行的检查。

若下一版独立 reader 要声称“完整 reverse semantic join”，最小补强仅需保存值字段连接：要求2份 readout request/return；逐 center receipt 核 sequence/SHA/label/run identity，reverse.forward_identity 对应同 row forward，再把保存 probe seed、reverse request、directional return和四个FD analytic汇总引用连接。它不需要重算任何梯度、exp、tanh或新增科学案例。当前冻结源不修改，本报告把此项保留为范围限制。

## 7. 资源及终结条件

源强制3GiB AS、导入后读输入前1GiB VmSize门；selected NPZ member目录总量14MiB；unique raw232MiB、typed240MiB、run control8MiB、archive report7MiB、receipt1MiB，总原件256MiB，ZIP_STORED288MiB。六份 stencil node总门32MiB、其余skeleton16MiB，单逻辑projected container32700，对应原materialize32768门。超界真实失败，不静默省略字段。

文件、数组和固定调用的小计可支持评估，但不构成所有 Python 对象、allocator/BLAS映射、哈希或文件系统竞争的严格峰值完成证明。只有 root 在固定环境下的真实预飞、一次实际终态、完整原件才能证明本次完成。该合同也未准入现有32/96MiB云artifact profile。

数学阶段480秒含耐久I/O；关闭截止为 min(entry+540, math_end+60)。closing handler、guard 和最终路径均使用不可回退的 `os._exit`，原闹钟保持武装；没有取消闹钟后返回解释器的末尾空窗。截止可能只留下已 fsync 前缀及非零 normal，而非最终 receipt，这被合同显式保留。CPU500/540独立，单进程没有错误的父硬上限继承问题。PROCESS与最终receipt/归档均须联合通过，不能只读某个早期 passed。

## 后续准入责任

本报告允许的是限定源码同行结论。当前23个固定外部文件是否仍存在、完整实际源安装、当前环境/磁盘预飞、正式 root publication/review/run binding、唯一 actual 及其纯保存值读回，都由 root 接续。任何新host、费用、输入、矩阵、记录策略或目标需要独立版本；不能借本报告改写旧 H2、paired、portable、N7 或固定 V1 原件。
