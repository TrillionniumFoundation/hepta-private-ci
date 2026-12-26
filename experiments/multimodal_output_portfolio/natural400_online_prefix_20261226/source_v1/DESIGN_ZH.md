# Natural400 的实际单路径前向

## 目标与现有来源

本片把已保存的 C owner、内部创新核与一个真实观察输入接到可调用的在线前向。原 owner 的 17 块、825327 个 F64 参数词不变。输入固定为原已暴露 train8 的第 0 行、bank index8；不会读取新的银行、目标或确认集。原成功47的完整身份与修复后的统一恢复器保持绑定。

这里的 online 是执行语义：一次请求只初始化一次，然后只运行本次控制器选中的后继。它不是完整部署服务、随机源认证或质量收益结果。实现仍是既有 NumPy F64 full400 前向，没有增加 HIA/native 执行。

## 实际前向与可见性

入口是 `nop_online.infer(owner, embedding, packet, kernel, uniforms, static=..., meter=...)`。没有 Tree、参考输出、预定路径或目标参数。普通部署使用该入口不需要构造参考树。

每次先实际计算输入适配器的 5 维输出和唯一初态。一个决定点只计算原 readout 前八维：`2*(boundary-LOW)/SPAN-1`。它与 encoded5 和原两维时钟拼成 actor15；不计算其余质量矩或四个输出头。actor 使用原固定 floor-softmax 算式。static 与深度2沿用原 actor 的强制 Emit 元数据分支，该分支不计算 learned logits/softmax。

若选择 A 或 B，先以同一 actor15 实际计算冻结内部创新核，再按本次显式抽样值选择 -/+。新的 held input 使用原 `OFFSET*tanh(driver_raw[action-1]+sign*DELTA)`，实际运行完整16 tick并把返回的同一状态继续带到下一决定点。history 只用于记录和深度；不会作为隐藏的额外 actor/核特征。所有 state、kernel、offset、driven input、完整 trace 和抽样记录都保全。

仅实际停止时把当前 full400 状态交给原 `composed.forward`，计算完整 readout16 与四头，再执行原 `media.compose`。文本ASCII选择、numeric tanh及round、可见部分复制、实际四种序列化/解码均由原模块完成。不会从参考树挑选现成输出。

## 明确的 F64 抽样合同

调用者给出最多四个 Python F64 数，均属于 [0,1)。static 给空元组；dynamic 至少有一个动作抽样值。提前停止可留下未用的已准入数，返回中明确记录全部值与 used_uniforms。资格的固定流恰好全部用完。

每个二/三桶权重先检查有限、非负和正的有限 math.fsum 总量。随后逐项F64除法归一化，以math.fsum算前缀，最后边界明确写为1。选择第一个满足 u<cdf 的桶；等于边界时进入其后的非零宽桶。拒绝非单调/越界的舍入前缀和非法输入。

这定义了有限字的实际算法。即便给理想连续 U，概率也由保存的CDF间隔决定，可能与未舍入概率存在尾位差异；若来源为离散RNG，还取决于其有限取值网格。本片不声称机器字级连续分布精确，也不把本次固定覆盖抽样称作蒙特卡洛结果。原 actor/kernel 权重仍完整保留。

## 最小真实路径资格

先支付两个新的 N=1 参考：一个 static 根节点、一个完整21节点 dynamic Tree，并实际发射共22份四模态输出。原 C 的 N=8 输出不是数值参照，避免把不同BLAS批次舍入混作在线差异。

参考返回先完整落盘。资格专用 schedule 从其实际概率构造各区间中点，封存全部21条流后才开始正向在线请求。expected_path 仅在资格的比较器中，不能进入 infer。21 是停止历史数：根1、深度1的4、深度2的16；不是19类无floor确定性策略或243个floor角点表。

随后独立执行 static一次及21条 dynamic停止历史，每次都重新支付输入与初态、真实控制器选择和实际所选16步段。比较每个访问状态的400坐标、actor全部数组、每条kernel/driver、全部16 tick的状态与observations/drive/target/velocity/events，以及终端readout/head的全部词、解码整数和四个硬payload。资格采用dtype/shape/C-order原字相同；scaled error仅作为诊断，不作为放宽的通过门。

另外固定六个小控制组：4个CDF边界、3个未归一权重、2个零宽桶、4个非法uniform、7个非法权重、4个真实入口的前物理拒绝。最后4个从 infer 进入但必须在 input/initial/QVI之前拒绝。没有新故障物理图或目标评分。

## 成本与记录

预定全资格共24次输入/初态、44次完整head/readout、80次actor函数、46次kernel、56段/896 tick、44次compose和176次序列化/解码。全部参考开销包含在实际账本。actor另有完成保全后计数：46次非强制神经分配、34次强制停止元数据。数字在执行前是计划，不是结果。

每个在线请求沿原费用合同：static15或dynamic(16+18d)，每单位1/2000，再加1/1024设置费及每个可见样本1/2^24复制费。22次在线请求的路径单位和为999。离线参考的完整算子/媒体开销另列，不能从这些在线单位中消失，也不把整树当作一次便宜在线请求。

声明单位不是机器指令或秒。实际保存 process wall/CPU、原件字节、每次请求/尝试/返回/保全确认及嵌套调用时间。父调用时间含子调用的保全，不能把所有elapsed直接相加声称纯计算总时长。

沿用已资格的聚合append-frame五模块；每次完整返回同步保存后才做caller断言。失败不退款。原始returned计数与完成保全确认分开。读取器核全部帧结构/哈希，所有major reference、在线结果、比较和封存抽样流完整读回。失败仍独立尝试meter封口、store关闭、PROCESS、清单、完整ZIP及receipt；任何错误禁止通过，不自动重试。

## 适用范围

这是一个已有观察输入上的接线资格，不是新样本外评测、训练、动态收益、全NN最优或生产认证。readout/q.State原质量容差保持不变，不剪裁状态以制造相等。C恢复准入会读取既有成功摘要（含已公布eval标量）并hash原文件；只展开五个train快照，旧score记录不会传入在线函数。没有新的目标/评分/银行、C0、反向或foundation调用。后续质量或随机部署必须另立明确合同。
