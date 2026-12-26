# Dense 初值扩展 v4：真实 N2 的两方向全图链式资格

本 v4 是独立 scientific group-commit profile，仍未执行新数值。原 v3（source5058b70e、job1a2b448cfac-d253-34a4f）永久保留实际 FAILED：协作600秒门前无完整树/VJP/FD，304 requested、303 attempted、302 returned、1 failed、1 refused；原两层ZIP完整。分层计时已观察fsync483.48855s、连续readback81.91811s，共565.40666s；CPU14.4246s。它支持减少同步次数的实现修订，不唯一归因设备或并行任务。原v2首失败与未执行47+1候选同样保留。

新版本只改变完整返回的记录/同步和来源准入接线。物理核、初值算子、伴随、参数方向及critic数学原字不变。仍为22块、2,056,135个F64词，同一实际N2、9dynamic+1static、2VJP、4FD，原600秒work/450CPU及全部内存/磁盘门不扩大。只允许本包固定的纯函数和只读输入回调，不能移用于外部不可逆操作。

## 固定输入与矩阵

原 17 块和两个真实 train 输入来自已执行的 C0 compact：NPZ SHA baa9d39123bdfe3616d48a790cefd90408bba1343005a648997f5ec976c68fff，binding SHA 2c7f22109ae534fe1407e57e786e470995fbb4ca643889460927d65ea4fec2e1，owner d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3。只解码 17 参数、kernel weight/bias、embedding/missing 共 21 成员；42 个 G/M 成员不解码。完整文件 SHA 读取包含这些未解码成员的原字节，不称为未读过其字节。

五个新块取原 NUMERICAL_WORDS.original.npz（47,998,836 B，SHA 657e71d3be95ae95dbec20fd907cc2c9df7c37758dba10dc20ce2a7c004610eb）的 input_boundary_w、input_boundary_b、input_mass_w、input_mass_b、input_mix；原结果 SHA 4463ee5e5ba2ae41f3eaf7e631db29e6cd10afe42b0bf0f02a3e328cab30fa76。没有重抽样或重新推断 head 参数词；只按保存词恢复合法 Owner，没有重新编码或伪造旧 Tree。

两条固定方向分别为：所有 22 参数块与 embedding 切向同时变化的 joint，以及仅 embedding 切向。每条方向采用 ±2^-13 与 ±2^-14 四次前向，加一个共同动态基准，共 9 dynamic；另一个 static，共 10 棵树。动态、静态各一次 VJP。4 个 central FD 都使用原先固定 atol=1e-8、rtol=2e-5；第二步长不用于选择更有利阈值，也不以趋势替代四项独立门。

Joint 的解析投影来自同一完整梯度的 22 个参数块内积加 embedding 内积，共 23 项经一次 math.fsum 合成；它不是 23 个新 FD。方向在既定盒面保持零分量，没有事后重新归一。半步使用完全相同方向。所有候选由真实 Owner 构造器建立，不手改 Tree 或重造 seal。

## 线性 critic、根反向与拒绝

动态每树 199 个连续线性输出块，静态 9 个。四个 head、四种完整 state、有效 actor logits 与两类内部 innovation probability 有预先固定的非恒定 cotangent。forcedEmit 与 static 的 actor seed 为零；static 无 kernel/edge seed。不会对硬 argmax、采样、量化、codec、私人评分做 FD。

动态 20 条边各 16 ticks；完整 carry 汇总后恰一次 initial.pullback，再恰一次 input.pullback。初值还含直接 embedding/missing 条：两个实际局部返回先完整保存，再以与 adjoint 同一加法顺序逐字检查最终和，并分别要求直接条与 encoded 条实际非零。missing 是离散观测量，不做整树 FD。静态 body[:68]、driver、actor 的零梯度仅针对本包明确的静态 seed。

2 项类型拒绝只换成错误类型并复制原 identity，不 reseal、不新增 forward。4 次原 work() 调用必须继续拒绝未标定新 tariff；它们是实际尝试，计入失败调用。旧415原件和两处 exact inp.Weights 类型修订的审查链都保留。

## 精确调用与保全计数

成功路径有 3,868 次成功函数返回和 4 次预期 tariff 拒绝。9 个动态树对应 180 个 rollout、2,880 batched step、5,760 row step；20 个动态 edge pullback 对应 320 reverse batched tick。初值、input 根反向各 2 次。新的 10 次初值前向对应 24,608,000 源码 dense MAC；这不是标定后的货币费用。

计数合同逐 phase 给出 44 个入口键。2,880 个 q_step 请求已由完整 rollout/前步原字及 tick 哈希绑定，不重复 capture；完整返回仍逐次保全。成功路径 4,907 captures、2,911 events、7,818 frames、最终 serial 3,919；32,768 capture 上限还余 27,861。一次扫描读回 16 个完整 typed 返回：输入、方向、两份 critic、两份 VJP、10 棵树。计划值只能在实际计数逐项相等后采用，失败前缀允许部分未知。

## 存储、时间与环境

COUNT_CONTRACT 按固定数组形状给出 644,516,016 B 的保守内容配置，加 192 MiB 元数据计划余量，共 845,842,608 B，低于 1 GiB raw 门 227,899,216 B。该元数据余量是工程计划，不是每种 Python/NumPy 序列化的成功定理。每次独立 array snapshot 都重新取得当前 F64 字节并计算 SHA；相同 dtype/shape/字节键在同组pending中可引用，整组ACK后才公布为durable跨组缓存；命中才跳过重复np.save。同一帧同对象别名仍使用原 seen 引用，不声称别名再次读字，不按对象 id 跨调用缓存。

硬界独立有效：每新调用前 raw < 1 GiB；已返回 capture 先保全，最多跨入一个 67,108,863 B frame，再有至多 1 MiB 管理尾，故失败 frames 文件硬上界 1,141,899,263 B。science ZIP 1.5 GiB、outer ZIP 3 GiB，最低 6 GiB 可用空间。超过任何真实门保留首失败，不扩界、不删矩阵、不自动重试。

固定一核、nice15、normal memory 4 GiB、child AS 3 GiB、CPU 450/451 秒；协作 work 600 秒，child 780 秒，normal 900 秒。环境为已实际安装并完整锁定的桌面 Python3.12.3、NumPy2.4.6、av19.1.0 与系统pip24.0；三项新增系统 ELF 原字独立绑定。av 仅为原环境身份检查载入，不发生 codec。没有宣称沿用 ROG3.14/NumPy2.3.5 的机器结果。

## 尚未覆盖的真实 NDU 接口

本 profile 不导入旧 objective，不读取私人 G/M 值，不调用 C0，不通过类型转换伪装成旧 Tree。后续真实 NDU profile 要显式绑定新 Tree/Owner、真实 C0 局部 state bar、actor/kernel probability bar 与叶 G/M；全部边仍保持唯一根反向，并另订新增初值的工作费用。当前 work() 拒绝未绕开，线性 FD 通过也不能写成 NDU、CE 或自然质量通过。

## 独立十项资格与三种返回状态

四个group核心与独立pure10资格源逐字相同；旧pure8只作历史，不能当作本格式已通过。实际harness v2已由根独立接受：source437/0ce0523d，normal1a2b4a130bf-d253-35e89，10案79checks、五个预期关闭失败、747/0完整正常流，原预算内工作62.506390439秒。完整binding e1c0706e3a03c2839e4d8f3263ff831e689835f81d79df74f1f55f5efb106c32已固定；这不代表本Dense矩阵已执行。冻结后必须只读核真实normal/两流、child、PROCESS/RESULT、sourceafter、十个CASE_RETURN、匹配单链GROUP_CLOSE以及两ZIP全成员SHA/CRC/EOF；0纯组重演。正常日志还核job、offset、next_offset、EOF、hex原字/text和status.log_bytes。

32个complete frames或8MiB为普通组上限；更大frame独立成组，仍受原64MiB-1界。tick的意图仍有真实事件，但不再逐tick同步。actual returned、完整graph recorded、group durable ACK分别计数；只有整组fsync和连续全字readback成功才推进durable frontier。pending内容和cache不冒称已持久化。对已明确source-bound纯运算，可以在这一有界窗口内进入下一回调。异步丢失且无最终计数时仍是UNKNOWN，不以缺意图推断未调用。

全量typed读回之前只建立一次create-only READBACK_CHECKPOINT；最后两条ledger event由close另外提交。最终源码门要求3868 actual returned=recorded=durable，全部ID集合相等，4907 captures/2911 events/7818 frames/serial3919准确相等，没有pending/open/poison。DATA ACK与close元数据成功不同：部分写入、link后目录同步失败仍整个任务失败。匹配关闭文件只是必要条件，还必须有actual normal/child0、完整PROCESS和两个归档成功。

单独STORAGE_TIMING.original.json继续保留分层elapsed/CPU；组数、缓存效果与600秒是否足够只能由新实际结果确认。COUNTS_BEFORE_FINALIZE、FINAL_CALL_INDEX和ACTUAL_COUNTS保留封口前后不同frontier；失败不凑计划数。未改变数学输出、四个FD门或调用数。新格式详情见同源GROUP_CONTRACT.md。

存储资格v1实际FAILED，六case49checks后的180秒门保留。harness v2已完整执行新十项；其中六项重新付费执行，跨producer共十六项。本Dense再执行同一固定矩阵也逐项重新计费，旧Dense失败前缀不当作免费或成功结果。此后消费只读原件，不重跑资格。唯一case报告由CASE_REPORT_INDEX绑定，独立原值两文件逐段验证；四被测核心原字不变。
