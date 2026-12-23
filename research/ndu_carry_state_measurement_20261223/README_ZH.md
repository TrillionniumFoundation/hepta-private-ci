# 同一新根的 MLP 与持续 Hepta 状态测量

这是一项固定训练输入、固定参数、没有优化的最小结构诊断。它复用已保存的 E64 向量，只执行原小 adapter、原初始 phase、原 MLP advance 和完整 F64 carry。它不重复大 encoder、不调用媒体 head 或 policy，不计算新质量或 NDU，也不重复此前16项 NumPy 检查及3组 Torch carry 检查。

## 接口

measurement_inputs.read_inputs(archive_words) 接收唯一已固定的小型私有 ZIP 的完整 bytes。它校验容器与七个原成员、九个参数片段及原 layout 的偏移、全部152个历史监督位置、64条已保存公开反馈的排列，返回 MeasurementInputs。原完整 checkpoint 在抽取阶段已做全字节核验；云端持有并重核的是精确选中片段，并不假称再次读取完整 checkpoint。mask 是依据原 bank 的全1整数 metadata 和原 load 规则编码出的 F32 words，不能称为此前单独保存过的 mask 二进制。

paired_measurement.run_measurement(inputs, neural_module, vector_engine, carry_engine, emit) 返回 SUMMARY。emit(name, record) 必须以新文件保存 JSON-safe 完整记录。调用方在导入前和完成后检查 SOURCE_BINDINGS.json 中的13份原依赖及新的源闭包，独立保留每个子任务的成功或失败终态、完整异常和已有前缀；函数完成摘要不能替代外层完成门。

neural_module 是原 neural_media_model 模块。NonheadView 仅提供六个原非head权重块，并直接调用原 NeuralMedia.initial、linear、advance 方法。它不构造完整 NeuralMedia，也不调用 initialized，因而没有新随机初始化或丢弃后再生成参数。vector_engine 使用原 VectorizedPhaseBridge；carry_engine 使用已经完成一次紧凑检查的 CarryReference。两者共用同一固定物理来源，网络配置须与原 checkpoint 的 signature_repr 一致。

## 一次原始输入、一个新 F64 根

八个 context 固定为原训练序号8至15。每个 context 按原单样本顺序执行四个模态的 F32 adapter；原 E64 embedding 本身不重算。adapter 输出升为 F64，经 CENTER + SCALE*h 构造16个初态坐标，再以原向量化初始引擎、N=1、4个宏步推进。每个原始 RK4 stage、场值、斜率、层间消息和终态都保存。

这是新执行捕获的完整物理轨迹，不是从历史 F32 hidden 反推得到的旧 F64 原件。新读出转 F32 后与旧 root words 逐字比较；有差异也继续保存同一新根上的成对结果，明确报告不一致，不替换或补写任何历史。原 child words 同样只作逐字对照。

随后从相同的新根分成两条路径：

- 原 MLP：将根的 F32 读出、四个动作、原两创新分支对应的已保存公开反馈、动作后的 remaining=1 及原 mask 传入原 advance，共64次实际调用。反馈512个系数须是原始正零词；本测量不改变这一原限制。
- 持续 Hepta：保持完整两层四cell、每cell两个坐标的 F64 状态，保留原24个 body 坐标、U0=0 与 held input=0，继续4个宏步。执行8条实际 scalar 轨迹；每条作为同一 context 的八个逻辑分支的明确共享结果。F32 读出只供报告，绝不回写下一物理状态。

原物理核是按层升序、当前下层端点作保持输入的 RK4 离散系统。越过通道端点采用原常数延拓，没有新增 first-passage、reset、裁剪或事件机制。原非零输入/VJP API 在这里没有被重新训练或调用。本次 zero-drive 不检验动作/反馈是否影响持续状态，也不把 scalar 与 vectorized 的浮点末位当成已证明逐字相同。

## 记录与比较

正常路径固定39份 JSON：输入绑定1，根8，旧 MLP8，carry8，64项配对索引1，几何12，摘要1。完整数组保存 dtype、shape、原字节hex与SHA。外层每条记录上限1MiB，本子任务保留16MiB预算；这两项是运行时保留界，不是用截断凑成功，异常时保留全部已写前缀。

几何组是 root F64、root F32、四动作各两sign的旧 F32、carry F64和carry F32。每组保留全部28个 context pair 的 L1、L2平方与数值平方根、16维均值、增广17维 Gram及去均值能量。这里 augmented_gram 是 XᵀX，未除以8；centered_energy_per_context 才是 Σ||h_i−mean(h)||²/8。不能与此前报告中已归一化的 Gram 混读。

F32 组以保存词的精确有理数计算；F64 组保留实际词并作普通 binary64 reduction，不宣称实数精确性。相对比例的分母是同一新根、同一精度的能量；若分母为零就明确记录 null，不造比例。4倍 L1 只是在两个标签不同的前提下，对 box=4 实线性头共同 margin 的必要上界；本测量没有读取标签或运行头。

八个训练 context 不是人口样本保证，64逻辑分支不是64个独立输入。所有动作和sign都报告，不挑最大距离的组。更大的状态距离、较少的数值塌缩或完整16维carry，均不等于内容语义改善、一般 recursive NDU 已完成或共享神经模型全局最优。

## 工作量与共同会话

每个计算阶段保存实际 wall时间与调用数。adapter、初始phase、旧advance和carry计时仅包住各自前向调用；geometry_seconds包含该段记录的emit，total包含此函数内的记录写出，外层准备/封包另计。旧 MLP 实际调用64次，而 carry 只计算8条共享轨迹；因此这些时长不是公平缓存后的速度基准。adapter登记 dense MAC 为8×4×4×768；旧advance为64×(32×44+16×32)，不包含激活、phase、存证或全系统成本。phase 使用原trace的工作计数。

本测量与新的两项 DAG Torch 连接检查共享一次已授权的私有 Colab CPU 会话，输出目录和失败状态独立。DAG 检查不读取这份训练小包。一项失败不能抹去另一项的原输出；不会因此自动重派模型或旧资格。

此前冻结的32步监督/2步joint方案、已完成的质量结果和所有原科学代码均保持原字节。本目录只增加一次结构测量所需的实现及前瞻协议。
