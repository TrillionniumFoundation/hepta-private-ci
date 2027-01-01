# 精确双候选 F32 输出混合：源码合同 V2

状态：SOURCE_ONLY_V2_PENDING_FINAL_PACKAGE_ACCEPTANCE。ROOT仅编写与读取源码、计算文本身份和预算算式，AST/import/数值函数/测试/模型/owner/provider/ref均为0。

## 1. 接口与用途

render_pair(kind, left_raw, right_raw, numerator0, *, work, trace) 对保存的两个候选向量作一次精确dyadic混合，再对每一分量作一次binary32最近偶数舍入。图像严格784词、语音严格4096词，每词4字节little-endian。候选必须为有限F32，图像值在[0,1]、语音值在[-1,1]。

Q=2^127，权重(k/Q,1-k/Q)，k为严格整数0..Q，bool不准入。输入负零可按零接受，输出零统一正零。不可变RenderedWords保存输出原字及有限canonical metadata；它不携带owner权限、模型来源认证或完成物理交付的断言。

此层不加载checkpoint、不调用decoder、不建立owner、不读取目标、不计算质量或tick目标，也不调用原NDU数值函数。模型版本和银行关闭回执须由上层另行绑定。

## 2. 精确算术

每个准入F32写为U*2^-149。非正规指数0时U为带符号尾数；正常数U为带符号(2^23+fraction)*2^(exponent-1)。原域给|U|<=2^149。

N=k*U0+(Q-k)*U1，精确混合N*2^-276，|N|<=2^276。两个乘积、相加、比较与舍入均可容纳于有号320位。源码使用Python精确整数并显式拒绝越界；这不是已实现HIA核的声明。

取整只用移位、整数余数与tie奇偶性。零、非正规数、最小正常数、正常mantissa进位及±1端点各有明确分支。输出再解为Uout，记录精确误差|2^127*Uout-N|，要求<=2^251，即绝对误差2^-25。

wrapper将词转成4字节后立即按相同字节序读回核对，再加入有效前缀。不使用float乘加、float64中转或近似逆运算。

## 3. 原Work与收费

原Work为fa57917afabf1a8ff86353129f1279dd2fda0268；begin/entry/fail复用原common d591720eebbaa166c2ea5bb11e40d871ad53ed74；完整父包f81fa6baca4288e7707be115bb09089b935d0cda。

唯一caller Work不重建、不重置；原100M、已消费单位、最多300秒绝对时域和持久过期语义保持。入口核原有限计数/map/sum(by_kind)=units/before快照65536字节门。四个收费名封闭，新增map键受256门。

四项成功路径预留：

- entry：98304，含原入口、before记录和绑定。
- binding：32768+8n，含两输入长度/权重检查及两份4n字节的SHA身份。
- mixture：65536+1024n，含n次有界解码、混合、一次舍入、误差比较、编码读回、前缀写入和最后bytes复制。
- return：98304+4n，含同Work/时域及原library计数检查、输出SHA、至多8192字节metadata编码/SHA、返回对象和after观察。

总额294912+1036n。图像1107136、语音4538368；同Work合5645504、8次take。各块是声明的逻辑reservation；1024n不表示CPU指令数、SHA复杂度或实测耗时。固定分量、位宽和循环控制算法范围，实际OS时间/内存另受监督。

银行93248532加两个renderer为98894036，余1105964；这条算式不包含NDU搜索。不能将共享表/包络、owner续行、持久化或交付费用免费加入，也不声称完整银行+搜索+输出适配原100M。

## 4. 返回、失败与原件

每阶段先保存局部value再作下一Work.check。完整output_raw、metadata_provisional、provisional均在最终检查前留到caller trace。晚失败不把returned改为true，不退Work。

每64分量检查原截止；中途保留输入原字引用、bytearray、valid_bytes、completed_words与已观察误差。失败前整块预留保持，未完成前缀不冒充完整向量。

同调用最多4阶段；计时为重叠前缀，不能相加当独立经济费。原异常/traceback保留，计时清理异常在已有primary时最佳努力记secondary；记录本身失败时尝试设置secondary_diagnostic_lost，标记写入也不得覆盖primary。无primary时的计时清理失败仍失败。完整运输及owner接纳由上层完成。

输入两份、可变前缀、最终输出至多4个4n字节缓冲体，metadata<=8192。仅这些向量和metadata原字的保守总额16n+8192：图像20736、语音73728。Python对象、Work快照、异常栈及其他caller数据不在此数中；它不是完整heap或trace序列化界。metadata不含未来外层成功状态。

## 5. 目标与取整

本层只输出原字和逐分量误差。数学V2 d2af5cf18cd45f7032e60b8d91b9f3baa9d02981区分raw与原整数tick质量；后者一次ceil跳变不能套用raw Lipschitz界。不得将候选误差置零，或把数值容器当作已获原owner的新目标准入。

本包不输出PNG、PCM或其他有损编码；相应误差和交付费另计。普通语音向量为明确synthetic数值，不生成音乐。

## 6. 普通6计划

一个标准unittest、6方法；期望值是literal数学边界，不由候选实现产生。覆盖域外/非有限/bool、正常偶数与奇数tie、次正规/正常交界、正零、±1、相消、达到2^-25以及微小混合误差。

全向量使用synthetic常数词：图像1/4与3/4混为1/2；语音±1混为0。两个正常调用共用原Work。第三个完整图像在provisional存在后的原Work.check注入持久过期，保全完整局部返回；另一次零预算入口拒绝。注入只发生于普通测试对象。

计划4次render入口、2公共返回、2拒绝；3个完整synthetic局部向量，无NDU/模型/owner。共3个原Work、13次take尝试，跨对象成功收费6752640、尝试收费6850944。每个普通Work时域20秒，不是生产耗时保证。stdout只有测试结果，不冒称完整科学归档。

新生产3文件232行、普通120行，共352行。父包保持，不新增runner。实际运行仅由Runtime按完整源、解释器和资源绑定后执行。

## 7. V2保留记录

V1 preview 2e3e964816983b0da2bbdfa50a5429992c479400 与旧render821a2417641ba7a1cb6cf54c7aa1bedbdd612717保留。V2只加secondary记录自身保护及初始flag，共7行；words/init/tests及所有输入、费用、计数不变。

work_before发生在entry预留之后，收费前值是entry_units_before。work_after在return callback内部、最后Work.check之前保存；晚失败时须连同同一个live Work读取，不能将该阶段快照误称最终成功状态。完整源身份在冻结包/运输层绑定，core metadata本身没有提供源文件认证。
