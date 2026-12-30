# 输入到 HCSN 初态再到内容 NDU：固定资格方案草稿

状态 SOURCE_ONLY，尚未导入新 adapter、构造新模型、反序列化新权重或执行实验。旧 28-forward 实际 c1f49eea/f353c465 保留不变。本文件先固定新 runner 的 case 与数值边界；完整源码 freeze/transport 经根审后才可执行。

## 输入、模型与模式

沿原 prepared batch4，image 行 [0,1,2,3]，speech 行 [0,64,128,192]，同 8 私有输入身份 3e555ab3…；不新增 holdout，不替换样本。原 selected100 checkpoint 与 decoder/HCSN/config 全部不改，在 CPU FP64 副本上工作。

新增 conditioner 图像 head114816参数、语音262272参数，head 初始化种子分别3201/3202；torch_default 是固定诊断随机初始化，未训练。legacy_half 使用独立零 head。两种模式共享同一冻结非零 head与原模型：initial_only 的真实 generation stream 全零；initial_and_stream 保留原 masked 输入流。通过 hook 看真实调用，不只看返回布尔声明。

## 54 次固定完整重建 forward

每模态先做四次：original；legacy_half+stream；legacy_half+initial_only 原内容；legacy_half+initial_only 固定有效内容变换。图像变换1-x，语音有效样本取负；target仍为原始 batch，length不变。前两次比较完整 reconstruction/latent/states/U；后两次比较零 head 条件下的初态/输出独立性，并对 legacy 初态均值的输入导数实测为零。

随后每模态的两个非零 head 模式分别执行：

- base 一次；
- head.weight 与 head.bias 各一个预定方向、h=2^-10与2^-12、正负各一次，共8次；
- 图像固定28行逆序一次；语音有效样本取负一次、padding-only置为0.25一次；
- 原 head/model/input/flags 恢复后完整 forward一次。

图像4+2*(1+8+1+1)=26；语音4+2*(1+8+2+1)=28。共54次完整forward，其中2次旧模型、52次新adapter；不追加失败重试。每次均计算原独立内容损失与同一标量 NDU，所以54 scalar forwards / 4320声明二分迭代。

每个非零 base 做一次隐式U反传、一次显式alpha加权内容反传、一次 initializer局部读数反传：4+4+4次。两个legacy initial_only base另做局部初态读数对输入的反传，共6次局部反传；合计14次autograd.grad，其中只有4次调用隐式算子 backward。0optimizer/native。

## 固定方向及强弱信号分门

矩阵方向由局部 CPU FP64 Generator 产生标准正态并作全矩阵 L2 归一，image seed3211、speech seed3221；bias方向固定全1/sqrt128。相同方向用于两种模式。局部读数I=mean(initial.flat_state)，与最终U使用同一实际forward，无额外隐藏调用。

每个方向/步长同时记录I与U的 AD、正负值、中心差分、绝对/相对差、分辨门和状态。标准差分误差门保持2e-8+2e-4*max(|AD|,|FD|)，另要求相对误差<=0.002且真实双侧差值可分辨。局部I的双侧分辨门=64*eps64*max(1,|I+|,|I-|)；终端U门=max(64*eps64*max(1,|U+|,|U-|),8e-12)。后者是预声明的保守数值诊断门，避免把原2e-12残差准入以下的终端变化当作确认；不是严密向外取整误差定理。

低于差值门或AD=FD=0记录WEAK_SIGNAL_UNRESOLVED；有分辨信号但相对/绝对门不符记录DIRECTIONAL_MISMATCH。全部已计划case继续完成并保留，不能换seed/样本/horizon/步长或放宽门。最终分别报告 source/interface、legacy、local-initializer、implicit-chain、terminal-resolution。任何最后一门未闭合，整体passed=false，不能把执行完成写成全部梯度确认。

参数报告包括initializer matrix/bias、原输入投影、原HCSN主体、原decoder的max/L2与非零标志。终端梯度允许真实为弱/零；局部initializer门不能代替终端路径资格。语音padding输入与输出损失导数要求精确为零，padding-only正向保持全初态与输出逐位一致。

## 预期真实 forward 成本（不含拒绝前异常已发生工作）

图像每新adapter例MAC452608，语音1318912；原模型312832/925696。正常54次的batch4完整计量应为192657408 dense MAC、20160 block events、4322304B重建float64输出、stem54/decoder54、input_projection106、initializer/head52。原inactive gate/out虽无梯度仍照实执行。正向Linear完成hook应698。非线性/反传/I/O和标量运算单列，不能叫零成本。

拒绝case在源码中逐条封存：constructor kind/mode、dtype、shape、batch界、非有限值、length、mask和原V2 conditioner dtype guard。记录每次调用前后真实计量。预期在learned projection之前拒绝的case若已有调用则失败；未列出的故障和硬kill不推断为零。完整固定拒绝清单及entry总数由即将封存的实际实现给出，不据运行结果改变。

## 保存、资源、身份

原/新模型参数、flags、输入、全局RNG全部恢复；正负forward、基线、干预、restore、完整AD/chain/local梯度和head方向保存私有Tensor。metadata中的浮点只进有界JSON，不传入原仅接受Tensor与基本非浮点元数据的私有serializer。源/8inputs/实际前置证据前后hash；所有普通异常保留活计量和部分结果，保存失败不盖原异常。

资源沿已实测环境：CPU affinity1、Torch1/interop1、逐进程AS16GiB；内部180s、整科学树240s、外H600s，H请求MemoryMax2GiB另列，不冒称整树实际限制。旧qualified scalar与content994审计是先决证据，0重跑它们。私有归档每件4MiB/总96MiB与用户30件上限在运输freeze时按真实产物布局验证；不得为了通过数量门删去已声明证据。
