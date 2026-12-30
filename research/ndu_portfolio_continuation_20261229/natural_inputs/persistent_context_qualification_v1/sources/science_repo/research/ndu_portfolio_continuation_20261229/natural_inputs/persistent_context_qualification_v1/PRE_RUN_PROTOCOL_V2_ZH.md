# 持久 C 初值增广：真实内容资格协议 V2

状态：SOURCE ONLY。候选未导入、未执行。此阶段固定一次 encode 后只读取缓存 C 的真实 HCSN 接线；与 initial-only 资格独立。原四模态控制器、旧模型/原生求解器资格与负结果均不改。

## 1. 固定来源与问题

原 image/speech checkpoint、原 FP32→FP64 副本、每模态四条训练输入，严格复用已执行 content 资格的 INPUT_MANIFEST：3e555ab3b57b123e918a5c1f2b06b1c407fbe97aec383adddc525f208dc08b6b。model_data/prepare_train_batch4 逐字复用，不重新选样或运行准备器。输入来源、字节和32/64维模型配置均由原加载器核验；测试集不进入此资格。实际输入文件由运输在运行前另封存，不能只凭本协议声称已落地。

原 ContextStream12478B/6de4820634392621a6a8192baaa65345174ee99865b89622f62bfbd8411021f1、上游 model3e9df1af、image69cf5619、speech704a0243 均逐字固定。ContextHead 新增 ordered flatten→32 Linear+tanh，image seed3301、speech3302。两层快态仍 .5；C是初始扩充状态中的恒定坐标，逐步驱动原块。不是重新训练后的初值映射或可恢复信息下界。

完整参数数 image97296/活动95184，speech350592/活动348480；新增28704/65568参数。原末层 gate/out 四 Tensor 仍 inactive，但其实际前向计算照计。每episode generation绑定实际参数字节/flags、原配置、整个本次source freeze与合同。FD扰动是独立generation，恢复字节后generation必须复原。新stream在任何learned计算前核源、dtype/device、参数/缓存版本；信任单线程API，不声称抵御任意Python对象/config篡改。

## 2. 同一 C 的两种真实运行路径

每模态 E0 在 no_grad 下一次编码，逐步处理28/64槽，分别在0、1、T解码。每步保存实际快态；speech在无效后缀冻结所有层的快态，虽然两个真实块仍被调用并收费。partial decode有明确定义，不能冒称任务完成。

REF使用E0已算出的同一个C，独立 .5 初态，在原 _forward_blocks 上执行一次整段 repeated-C，最后按每行最后有效事件 gather 原 b/ready cache。对照槽1/T的全部快态，并另付费调用一次原decode。它没有再次读取x或调用input_projection。GEMM布局不同，门为atol2e-12、rtol2e-10；不要求逐位相同。

E0再reset仅快态/slot，然后重放T步并decode。C对象、valid元数据身份不变；终态/输出须与E0第一次逐位相同，投影/编码次数不得增加。终点额外advance必须拒绝并poison，再decode重试也拒绝且不触发learned hook。该2条额外守卫与下面45例分开统计。

decoder确实接收原 affine readout 2*latent-1，未给decoder原输入或C旁路。逐步cache中的int层键转有序list保存，原核保持不变。参考和reset各自有实际计量，不能借复用C隐去body/readout成本。

## 3. 实际内容→C→NDU梯度

逐字使用已实际资格的隐式核74919dc251b441193f877a6b427ad8e4fbe705b445126327033c7d9b87f52535；Profile(1,.02,.005,.1,4,.02)，四原子均匀、rate0。image Y=-.25-逐样本MSE；speech Y=-.25-.5×有效样本MSE。两模态分别构成两条law，不能据此声称真实跨模态联合回报标定。

每模态严格19个新完整episode：AD、CHAIN、四组×两h×正负16端点、RESTORE。AD对20活动参数、原输入和实际C求一阶梯度；CHAIN独立算alpha后detach，对Y完整反传一次。隐式backward仅AD调用，CHAIN不得再调用隐式backward。

四组按 input_encoder/context_head/recurrent_body/output_decoder，Tensor数2/2/12/4。方向使用单个本地CPU generator，image3311/speech3321；按固定组顺序、组内名字典序生成并整体单位归一化。方向Tensor在所有FD之前封存。h=2^-10、2^-12不改。

AD/CHAIN：atol2e-12、rtol2e-10；保存逐Tensor和逐组max/L2差、实际C/原输入梯度。原inactive四Tensor不得产生参数grad buffer，speech无效原PCM输入梯度严格0。零/非零范数单列，路径存在不能代替信号大小实测。

每一FD配对必须同时满足误差≤2e-8+2e-4×max(|AD|,|FD|)，相对误差≤.002，且原始|Uplus-Uminus|>max(64*epsilon*max(1,|Uplus|,|Uminus|),8e-12)。原始差门不被误当导数门；门仅是预声明数值诊断。任何weak保留WEAK_SIGNAL_UNRESOLVED，其他预定方向继续，不重挑种子/h；结构/非有限错误则保存partial后停止。RESTORE的C、输出、U、参数/flags/RNG须逐位一致。每次扰动finally恢复，已有stream不跨参数改动续用。

已有AD/CHAIN和方向等原Tensor供后续只读审计；此阶段没有优化器、训练更新、二阶导数或质量提升声明。

## 4. 固定拒绝、故障与私有证据

image21/speech24，共45例：encode前advance/decode/reset；输入float32/错shape/非有限；非法length类型；head/model float32；inference_mode；第二次encode；C/快态/valid/模型参数原地add0后的版本拒绝；真实projection完成后故障；真实第一block完成后故障；256条trace容量；坏generation；坏head seed；模型参数NaN。speech另有长度0、4097、错shape。

每例独立stream；构造器两类不伪造stream。只有主拒绝和poison成立后才做预声明decode重试，避免第一道错误接受后额外执行神经路径。正常拒绝时retry不新增内部trace或learned work；trace容量拒绝本身也不追加内部row，外部接口attempt另记。

projection fault的计量post-hook先记录真实完成，再抛InjectedKernelFailure；head没有执行。block fault在成功encode后，原第一block的全部真实线性/状态计算完成并计量后抛出；第二block未执行、slot/快态未提交。两案fault callback恰1，完整调用费用仍unknown，已观测部分MAC明确保留，未知剩余工作不写0。没有自动重试。

每案前后全参数Tensor/grad buffers/flags/training/RNG在内存逐一比较，并保存全部逐Tensor字节摘要；每模态原完整参数仅封存一份，避免重复相同私有Tensor文件。故障后finally移除hook、还原FP64参数/flags/grad buffers/RNG；取证/还原失败另存，不能盖掉原异常。

45拒绝不增新root或decoder；其中每模态7次成功encode、1次projection部分完成、1次block部分完成是真实成本。模型/参数扫描、hash、256次trace构造/清理等host成本同样保留。

## 5. 精确调用预算与成本观察

| 观测 | image | speech | 总量 |
|---|---:|---:|---:|
| input_projection入口/完成 | 28 | 28 | 56 |
| ContextHead Linear入口/完成 | 27 | 27 | 54 |
| 原block入口/完成 | 1179 | 2691 | 3870 |
| decoder入口/完成 | 24 | 24 | 48 |
| block events | 4932 | 11268 | 16200 |
| 完成dense forward MAC | 31711232 | 93863936 | 125575168 |
| decoder输出Tensor字节 | 602112 | 3145728 | 3747840 |

原model.forward/stem.forward都是0，真实调用发生在投影、块、decode接口。body统计为逐步21*T次加REF整段1次，每次两个block，再加故障完成的一个block。完整序列等价数只用于算式，不能冒充实际调用粒度。

NDU38 forward、3040固定迭代、2 implicit backward、2显式链backward；16FD配对/32端点。每模态24份私有Tensor文件，共48份：原参数1、方向1、功能1、19episode、AD/CHAIN梯度2。若执行提前失败，完整数量允许不足，但必须保留实际已产生部分，不能补跑凑数。

真实hooks逐行保存进入/完成、dense MAC、block events；计数不从成功行复制。原core每次API host_seconds、加载/hash、功能参考、梯度资格、拒绝资格各自计时，作用域可能包含内部检查且不可相加冒充互斥纯kernel时间。dense MAC不含非线性、反向、root、内存复制、hash、Python和I/O。完整wall与进程峰值单列。

报告C/valid/快态/序列状态/cache的逻辑Tensor字节和全部原参数字节；逻辑字节可能别名、不是唯一storage或全部驻留量。训练图保持附着，但autograd全部图分配字节未知，不能填0；实际进程RSS与cgroup约束另列。

## 6. 文件、资源与执行门

只读先决六件：原scalar V3资格/回执、原content资格/回执、38Tensor独审/回执，均由ACTUAL_DEPENDENCIES_V1.json2264B/3a88c0f9324bd916583ecf86b60f1d53b9a0fc08dad4e6598e6fdc2c36151301实际原字节绑定。本资格读取这些报告验证来源，不重放其计算。输入旧8文件、六先决、source freeze和当前运输需另做RUN冻结。

一次独立OS进程：实际1 CPU affinity、Torch/interop1、AS16GiB、整树cgroup memory.max=2GiB。入口在任何model构造之前读取实际限制及PID归属；没有这些硬门就失败，不修改notebook宿主。内部活动资格180秒，外层独立driver以240秒整树上限覆盖失败取证/收尾；最外层不超过600秒。停止所有owned后代并确认ECHILD后才由运输读/hash/归档。只准一次scientific launch；无自动scientific retry。

ROG本地私有输出上界128MiB、单文件8MiB。V2在序列化前按完整树大小作保守预检，并以实际write计数硬限；异常时已生成partial不删。该本地上界不是provider合同；云端须在同一个正式job的原artifact个数/单件/总量cap内，合法分卷也计入同job，不拆多job绕限制，不丢承诺证据。路由不兼容留原证据并走经授权兼容路线。Scientific源码与数据身份不因路由改变。

公开白名单为所有本阶段源码/冻结/协议/回执、QUALIFICATION、FAILURE或BOOTSTRAP_FAILURE（如存在）、PARTIAL.jsonl、HOOK_ROWS.jsonl、EPISODES、IMPLICIT_TRACE及原标准输出/错误；私有目录和所有PT、原输入/权重永不进入公开包。公开结果只含数值/身份/计量；内部原Tensor在私有位置保留。

## 7. 分开验收与历史

结果分别报告：真实同C续接/reset、拒绝/poison、AD-CHAIN一致、固定终端方向信号、实际计数/资源/证据。科学passed要求所有固定门通过；弱方向导致passed=false也完整保留已完成结果，不把结构通过写成内容训练已成功。仅四训练输入的开发资格，不是新holdout或高维自然任务全局最优。

V1六源draft已逐字保留。最终V2对context_io补前置容量/有界write，context_common补逻辑内存字段；不改原ContextStream、四组梯度/拒绝样例/调用预算/误差门。当前候选仅AST、字节核对，模型、root、原生、训练调用均0。完整源码须root和独立peer审后才由唯一runtime执行；不因已有原scalar/content成功跳过新接线门。
