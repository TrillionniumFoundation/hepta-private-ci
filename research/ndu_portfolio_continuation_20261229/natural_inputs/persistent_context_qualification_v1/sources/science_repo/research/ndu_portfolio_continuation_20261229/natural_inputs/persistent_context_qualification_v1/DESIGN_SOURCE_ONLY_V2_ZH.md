# 常量 C 初值增广的独立资格设计

状态：SOURCE ONLY。等待完整源码、实际依赖身份和独立审查；没有导入候选、建图、取样、求根、模型前向/反向或训练。原54-forward初态资格保持独立。

## 1. 固定对象

对象为已审ContextStream源12478 B / 6de4820634392621a6a8192baaa65345174ee99865b89622f62bfbd8411021f1。沿原image/speech checkpoint、FP32→FP64复制、每模态4条训练样本及上游3e9df1af…。最终输入必须读取原字节生成清单，本稿不造占位身份。新ContextHead种子固定image3301/speech3302，方向生成器image3311/speech3321，不改全局RNG。无优化器更新。

每个episode的generation绑定实际模型/head字节、配置、源和合同；FD扰动是新generation，不能沿用未扰动身份。原/restored参数一致时generation相同。参数哈希、版本/isfinite扫描、建图、计量及保存的host成本单列。

C只编码一次；后继读取同一32维C。两层快态从.5开始，语音无效后缀冻结全部快态，但原block计算仍发生并计费。固定28/64槽全部处理；槽0/1的partial decode不称任务完成。reset保留C、valid_steps、generation与成本历史，只重置快态和slot。

## 2. 同C真实续接对照

每模态在no_grad下执行E0：encode一次，槽0/1/T各decode，保存逐步状态与实际hooks。REF用该次实际C、独立.5初态，在原_forward_blocks上对repeated C整段调用一次，不重读x、不再投影。image取终态，speech从原各层cache按每行最后有效事件取值；对照槽1/T快态，终态另调用原decode一次。

E0随后reset，逐槽重放到T再decode。与自己的第一次完整结果须bitwise相同，C/长度身份不变，编码计数不增加。终点额外advance必须在learned hook前拒绝并poison，随后decode重试也拒绝。

REF与逐步调用的GEMM布局不同，快态/终态输出门固定atol2e-12、rtol2e-10，不称逐位相同。decoder pre-hook匹配实际2*latent-1。int层键cache转为有序列表保存，不改原核。REF是额外付费资格路径，单列其成本。

## 3. 完整内容→C→NDU梯度

复用已资格标量核74919dc251b441193f877a6b427ad8e4fbe705b445126327033c7d9b87f52535。profile=(1,.02,.005,.1,4,.02)，四样本均匀概率、r0。图像Y=-.25-MSE；语音Y=-.25-.5×逐样本有效PCM MSE。两个模态为两个law，不宣称跨模态联合统计。

每模态19个新完整episode：AD1、显式CHAIN1、四组×双h×正负两侧16、全参数恢复RESTORE1。各一次编码、T步、一次decode和NDU。四组为原input_projection2 Tensor、新context_head2、原active body12、原decoder4。原inactive terminal gate/out四Tensor无参数梯度。

AD同时记录原输入、实际C及20参数梯度。CHAIN用独立α公式、alpha.detach()对Y反传；不再次执行隐式backward。每组单一预定随机方向整体归一化，按上述固定种子、四组顺序及组内参数名字典序生成；h=2^-10、2^-12，全部方向Tensor封存。任何扰动后finally恢复参数/flags/RNG，下一次用新episode，不修改已有版本episode继续运行。

AD/CHAIN门为atol2e-12、rtol2e-10；保存每Tensor和每组max/L2差。各组及C梯度非零与否单列，源码路径不代替实测。speech无效原PCM输入梯度严格0。FD需同时满足：误差≤2e-8+2e-4×max(|AD|,|FD|)，相对误差≤.002，且原始|Uplus-Uminus|>max(64*2^-52*max(1,|Uplus|,|Uminus|),8e-12)。该门是声明诊断，不是严格浮点误差界。

弱/零方向保留WEAK_SIGNAL_UNRESOLVED，不能靠宽绝对阈值通过；其他预定方向继续完成。missing/nonfinite或物理接线错误保存实际partial后停止，不补跑。RESTORE与AD的C、readout、U、参数须bitwise一致。梯度存在、链一致、终端信号可分辨三项结论分开。没有质量提升或原foundation model训练结论。

## 4. 固定拒绝与故障目录

每模态以下21例，speech另加长度0/4097/错误shape三例，共45例。每例使用独立新stream；constructor拒绝不造stream。所有接口拒绝也记录实际入口、host时间和原异常。对已存在stream的每次失败再调用decode一次，须poison拒绝且不新增learned hook；constructor失败无此重试。E0终点守卫另有2条记录，不混入这45例。

1–10：encode前advance/decode/reset；encode输入float32/错误shape/nonfinite；image提供lengths或speech长度float32；head.float；model.float；inference_mode下调用encode。
11–15：成功encode后再次encode；C原地add0；快态原地add0；valid_steps原地add0；原模型参数原地add0。后四个值可不变但版本变化必须拒绝。

16：在实际input_projection完成且计量hook已记录后，由独立后置hook抛出InjectedKernelFailure；head未执行，encode未提交。17：另一个成功encode的stream，在第一个原block实际完成后抛同类异常；第二block未执行，slot/快态未提交。均核fault调用恰1、原异常标识、kernel_started=true、declared完整成本仍unknown，保留已发生hook的部分成本；不能把未知剩余工作写0。

18：encode后完成255次reset，使内部trace达到256；下一次reset在分配/learned工作前拒绝，再试decode仍拒绝。19：坏generation构造；20：非法seed构造head；21：原参数注入NaN后encode前置拒绝。dtype/NaN/版本注入都finally恢复原FP64字节、flags与grad buffers；故障hook也finally移除。原异常不被取证/恢复失败覆盖。全部故障在no_grad下。

## 5. 调用和计量预算

以下是源码前的固定算式，不是实测。T=28/64，B=4。每模态encode成功成本为B*T*(input_dim*32+32*32)，完整body为B*T*8192，decode为B*(128*64+64*output_dim)。所有表中费用均为实际执行dense forward MAC的预期；真实hooks必须单独核，不能复制算式为观测。

| 范围，每模态 | 完整encode | 原projection部分失败 | body等价完整序列 | 额外完成block | decoder |
|---|---:|---:|---:|---:|---:|
| E0+REF+reset+19梯度episode | 20 | 0 | 22 | 0 | 24 |
| 21例拒绝/故障目录 | 7 | 1 | 0 | 1 | 0 |
| speech额外3长度拒绝 | 0 | 0 | 0 | 0 | 0 |

预计合计：
- input_projection56次完成/入口，ContextHead Linear54次，decoder48次；
- block调用3870次，精确公式2*(21*28+1)+2*(21*64+1)+2=3870为准；
- block events16200，dense MAC125575168，decoder输出3747840 B；
- 原model.forward与stem.forward均0次，因为本接口调用真实投影、_forward_blocks和decode；
- NDU38 forward，80次固定迭代各一共3040；implicit backward2，显式链backward2；FD16配对/32端点；优化更新0；
- 新encode/head构造、参数摘要、参考建图、reset、验证、保存及RNG处理全部记录host时间，不能归入零成本。

body等价序列只是统计换算，不替代实际调用粒度：逐步21*T次_forward_blocks加REF整段1次，每次2个block；故障又实际完成一个block。所有attempted/entered/completed字段分别保存；原始事件数不等于MAC、CPU指令或全成本。

## 6. 预声明结果与资源边界

结果分开记录：功能接线/同C续接、拒绝与poison、AD-CHAIN数值一致、终端方向可辨性、成本与资源。任何weak或zero都留原件，不按结果改步长/方向/头种子，不补训或重跑。固定4条训练样本已经属于开发观察，无新泛化或质量确认。两模态也不能充当四模态完整生成。

计划仅一次科学执行：1个实际CPU affinity、Torch/interop1、逐进程AS16GiB、实际整树cgroup2GiB；内部180s、科学树240s，外层最多600s。此为待完整源码审查的固定合同，不是已建立的环境事实。优先正常Colab/Kaggle准入并保存真实路由；不能满足硬门时由唯一runtime使用已授权隔离ROG，不能改notebook宿主限额或占用别人lease。

必须使用独立driver/subreaper；成功或失败均先确认所有owned后代静止再读/hash/封装。仅一次launch，无science自动重试。原参数/输入/输出/梯度/方向/trace/SQLite若存在均按私有规则保存；公开只数值摘要、原件身份、源码和资源/失败回执。此接口本身无owner/DB/HIA持久化能力，不能因沿用运输规范而宣称已实现这些功能。

私有输出128MiB、每文件8MiB只是拟定的ROG本地上界，不代表云provider合同。云端所有承诺证据必须容纳在同一次正式job的原artifact总数、单文件字节及总字节cap内；合法归档、分卷或传输分块也完整计入该job总量，不能拆成多个job突破cap。上界不相容时该route不兼容并保留证据，使用经授权且满足合同的路由，不删除承诺证据或公开私有Tensor来适配。最终资格代码必须在生成大artifact前做边界检查并保留已产生partial；不会把所有源/模型内存归为列出的C+快态字节。报告进程峰值、C/valid/状态/trace、训练保留图与序列cache；host数据检查与模型调用时间分别保留。

## 7. 拟实现文件与独审顺序

独立目录persistent_context_qualification_source_v1，不改现有core或初态资格。模块拟为：context_common（真实输入/身份/状态对照）、context_meter（实际hooks）、context_gradients（AD/chain/FD）、context_rejections（固定45例）、qualify_context（一次入口/失败保存）、协议与实际依赖manifest。每个逻辑源码组小于500行；沿旧输入/标量核仅精确依赖引用，禁止重新实现旧implicit核。

先完成source-only模块与字节freeze、独立数学/名义类型/异常路径审查，再由root明确实际执行门。实际源码若不能满足此固定预算，应在任何执行前保留本稿并提交独立修订理由；不能先跑后调成功阈值。本阶段没有训练更新；后续发布沿已授权的单一publisher流程，不增加外部消息动作。
