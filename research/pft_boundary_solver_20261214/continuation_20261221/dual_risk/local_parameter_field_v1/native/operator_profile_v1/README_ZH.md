# 原冻结轨迹的最小算子计时包装（准备时未执行实际复播）

## 固定对象与唯一执行

本包装调用原科学提交 fb041a61b1796128090b1babcad745d95bdfdc00 的 actual_v1/run.py.main 一次。原 MANIFEST、模型、FIELD、阈值、批次顺序、use_cache=False、线程和父状态合同不变。参考输出为此前已完成的十三文件公共包，manifest SHA 1a76e07171fee989c8c263f0fb084aafec46121675532c3ee5b166e449ec591d，RESULT SHA befaee1f04a55dd4c882183ff8bc1dbab9068d0eb3b5ec9fc0c8c80f07540beb。

本轮重播的是已暴露的六个面板、教师轨迹和两条贪心轨迹；不新增质量样本、拟合、HIA 接入、候选选择或下载。corpus 必须与原结果中保存的完整身份一致，旧输入必须通过原科学清单。全部模型数据仍使用已有 ROG venv 和本地冻结资源。只有根代理发布本目录源并给出 freeze commit/SOURCE_MANIFEST SHA 后，才允许启动一次 run.py。

原科学 deadline 固定120秒；监督进程对子进程限制150秒；H外层限制600秒。新输出目录必须不存在。未知、超时、解析错误或任何门失败均保留；没有另一个起点、后端、provider或自动重跑。

## 不改科学函数的观察机制

observer.py 使用当前 Python 线程的 sys.setprofile，仅对确切 code object 和指定模型实例 self 记录时间，不替换任何科学函数，不安装 model hooks，不改 forward 属性、权重或模块状态。load_model 返回后才登记该次实例的 backbone 与 head forward；不预先导入模型或运行空 forward。

计时对象包括 load_model、ActualModel.observation、实际 backbone/head forward、field.apply/coordinates、原 FieldTiming 外层，以及父统计、完整概率指标、压缩与文件保存。仅在原 observation 调用帧里，另外记录 F32 Tensor.numpy 与 ndarray.copy；排除输入 I64 copy。这些事件不复制或保存输入数值。

inclusive_wall_ns 包含子调用，不能相加当作总耗时。self_wall_ns 只减去其他已测子调用，仍含未拆开的输入处理、有限性检查、Python/Torch路由和观察开销，不称为纯算术或训练时间。CPython return 事件可能来自异常展开，因此不伪装成成功计数；实际成功由原 started/completed、原科学门、完整输出身份另行判断。C异常有独立事件计数。

callback 自身的可观察 wall 单独记录，但这不覆盖全部 observer 的调用/调度/缓存扰动。禁止减去该值后声称得到无观察器延迟。此单次instrumented profile用于定位边界，不构成速度提升、统计显著性或稳定服务延迟测量。最多500万回调事件；超出后停止观察并保留计时失败，不能因原科学执行继续成功而把profile改成通过。

## 入场与验收

运行前核对本源清单、原科学清单、参考十三文件及旧语料身份；Python/六包版本与环境变量必须与固定合同一致。没有现存 profiler 时才可安装观察器；结束后恢复 None。

唯一科学执行仍产生原完整证据。包装逐一比较参考包中的十一NPZ：键集合、dtype、shape、C顺序原始字节都必须相同；另比较保存在原结果里的完整词表 logits hash、全部面板/路径/生成指标、父状态、路由、软件和模型计数。只允许ZIP容器头/压缩文件身份不同，科学数组及全词表身份不放松。原验收门必须全部通过。

观察器必须完整，无未闭合调用或记录错误；精确模型对象调用为 backbone/head/observation 各118次，field.apply/coordinates/FieldTiming各40次。其他函数与F32拷贝事件按固定PROTOCOL计数核对。输出完成与所有科学/等价/计时检查分别保存，异常不伪装成完成。

PROFILE.json 保存分段计数/时间；WORKER_RESULTS.json 保存原科学状态、逐数组比较、环境和成本；监督RESULTS.json保存唯一子进程、超时与解析失败、全部残留文件身份。原stdout/stderr和部分actual文件不删除。*.private.txt仅保留私有原始traceback，公开文本按路径脱敏；发布仍由根代理按白名单处理。

## 准备检查与后续边界

test_observer.py仅检查事件机制：实例过滤、C异常与Python返回事件区别、超预算留痕、拒绝覆盖现有profiler，以及四元素F32 Tensor.numpy/copy事件。没有加载模型权重、读取面板、进行拟合或计时benchmark。更早本地的三项基础检查已通过；本地环境随后offline，worker.py写入失败，当前完整源转存ROG，本地可能有未写完文件，须在恢复后以冻结SHA同步。

本文件不宣称实际复播已执行，也不要求把完整head删去或改变F64归约。它要回答的是原算子时间如何分配；只有真实分段结果出来后，才能评价持久模型、完整head或骨干前缀计算的下一项收益。

准备检查v1在四元素Tensor.numpy处发现C-call/C-return给出不同临时bound-method对象，旧id(arg)配对被调用栈一致性检查拒绝。原失败保存在preparation_checks_v1；修正仅将C事件按调用Python帧和LIFO顺序配对，包含未计时C调用，以保持嵌套完整性。科学函数与协议没有因此变动，必须再由同一四项机制检查核对。
