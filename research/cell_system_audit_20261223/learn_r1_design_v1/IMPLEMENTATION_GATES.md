# 最小实现顺序、实际出口与执行前门

本文件只冻结工程计划。以下新增文件、二进制和命令尚未存在；不得把目录名当作已经可执行的程序。当前只使用已读 R1 草稿的真实接口设计，没有修改 R1、CJ04/CJ05、Agentd 或共享 target。

## A. 四个连续出口

### A1. 真实学习算术

新增独立版本 HIA eligibility/update 核。原当前 Reader 的 Q24 前向是事实标准，不能改其舍入/距离规则来配合学习核。全参数/shape/源 identity 的完整输入、返回字宽、只在成功时写输出、raw attempt/reply 要冻结；无 silent repair。

资格先以不接触公开任务的有界人工输入核：HIA eligibility 与独立 Fraction；更新与独立 signed 整数；原 Rust Reader 前向与另一份按源定义写的字面参考。将任何不一致保持为失败，不新增候选搜索。这个阶段完成才能说学习核符合声明，不能说任务收益成立。

### A2. 真实参数候选消费

每个训练 batch 的 θ 通过真实原 head JSON decoder、普通 Sequence Reader 执行，不能让 Python surrogate 产生被当成真实输出的 score。HIA eligibility 消费的是同一完整 X/Q/K，modulator 来自原实际输出与 T 标签。候选数字只由冻结算法产生，Python writer 只作同值编码。

最终 parent/candidate/selected NextUse 的每个 V/E窗口必须走原 R1 三组件 load→bind→ordinary stage→真实 committed Cell。建议在新的显式 research integration target 中复用已有合法发行/授权 fixture；这些 fixture 只承担研究 host 边界，不代替任务标签或输出。新 scorer 只读实际 committed axis0 形成固定二选一预测，既不读取 y，也不接收 expected action。独立 evaluator 持有 y 并从原件评分。

为避免把任何顺序状态混入任务，使用 DESIGN 中固定合法 SparseConfig。所有 phase 按原窗口 ID 的预定顺序，最多64窗口一个隔离研究 scope/run；训练 batch16是更小的固定边界。不是发生失败后才换scope。metadata不同不改变数字比较，所有 scope/cell/principal/generation记录在原输出；每个 scope 使用合法genesis/current/source，不能复制owner当authority。

该64窗口分块在所有臂相同；完整 journal/control/attempt/header 成本计入。真实记录预算、预留和 max frame cap 需要按源合同计算后写入 freeze，不靠scope切换掩盖容积失败。

### A3. 实验层的自动 selection→next-use

proposal保存原 parent 文件 bytes、全部25参数、训练来源、实际调用和规则身份。独立selector仅对一个candidate给accept/reject。选择后下一代真正从该 accepted 文件经完整R1重新加载初始化参数；不能继续使用未被接受的Python数组。

Serving selector保持人类冻结的规则，mutation范围只有隔离研究的 adopted-head selection。旧在线 journal/definition 完全不改。learning_generation和Cell/runtime Generation在JSON分别命名，禁止字段复用。若没有实际next-use证据，本阶段状态为 CANDIDATE_UTILITY_ONLY，不升级成连续采用。

候选 Artifact Owner publication要在捕获CURRENT之前完成。不同参数的评估不得拿同一 loaded closure改head bytes；每份closure对应原实物/manifest。若后续publication令某view失效，原读取失败按失败处理，不静默换latest。旧completed操作的replay沿原只读路径，不能因参数失效重跑native。

### A4. 一次独立E与原件核查

全部两代选择结束后，curator一次交付封存E给evaluation-only worker。candidate/updater不能读取E标签。保存每窗口实际Reader、Cell、最终选择和标签引用，不用只给均值的摘要代替原件。checker不导入训练器、HIA或production loss函数，只重算已保存的整数Brier、balanced accuracy、selection与成本汇总。checker不新跑Reader/native。

公开八seed全部结果；一份失败不能删除或替换。独立E只用一次，本版选手效果差也不得“修复数据后继续同一个E”。

## B. 建议新增文件及其执行合同

未来隔离研究目录 local_plasticity_r1_v1/（不是本次已实现）：

| 拟新增文件 | 必须完成的工作 |
|---|---|
| prepare_data.py | 官方原ZIP固定身份、subject split、T1-only normalizer、冻结每窗口整数X/role；E单独封存 |
| native/generate_eligibility.py 与 native/generate_update.py | 产生新版本HIA源，保留精确算术和closed-domain证明 |
| native/qualify.py | 对独立整数/Fraction oracle和真实Reader的小型预注册资格，保留所有失败 |
| train.py | 固定seed/臂/预算，唯一candidate，无V/E权限；actual head bytes交原Reader，记录HIA attempt/confirmed/unknown |
| select.py | 独立Vg实际读数，Fraction严格比较，拒绝不写adopted；不回传供调参的V逐例标签 |
| next_use.py | 按实际选择材料创建合法研究scope/source/definition，经原R1消费，生成下一代真实初始化读回 |
| evaluate_once.py | 原E在全部选择结束后一次解封执行；无优化器能力 |
| independent_check.py | 仅重读原件，完整数字/ID/count/cost/分母核对，0新模型native |
| Rust research integration target | 实际复用原R1公开入口、CURRENT与ordinary runner，不新增默认安装/替代reader |

这些名称是规划，不是现有CLI。执行入口的最终命令应在该Rust target和脚本存在、source manifest/依赖锁固定后才给出。不能现在编造“运行下面命令即完成”的说明。

## C. 正常实验开始前的硬门

1. R1正式 source manifest、提交和资格必须已存在。当前草稿路径本身不算通过。本设计数学所依赖Reader/source/Sparse源逐hash核对，发生语义变化重新审。
2. native/普通Reader资格源码、独立oracle、明确ABI与library身份冻结并首测；base/adapter实际没有前向的边界写入结果。
3. 固定公开数据归档身份和原metadata；按照规则产生实际T/V/E ID，label/subject计数符合profile。normalizer只能T1拟合。任何不足原样停止。
4. 全七臂实现及其超时/NaN/失配/未收敛行为冻结。box_lsq不收敛不得称oracle；reverse_mode只是固定head的AD，不称深网BPTT。
5. R1/CURRENT及scope生命周期实际可用。不得靠改变immutable Cell definition、伪造generation、绕开原currentness或删去必要guard让程序启动。
6. 确定每个phase的真实frame/record/native/forward上界和输出预算；建立资源合同后由root统一授权Colab CPU。不是本计划写出就自动获得执行GO。
7. 资格不看T/V/E效用；任何科学结果出现后再变更算法/阈值/seed都要新版本和新的独立E，保留旧结果。

## D. 候选失败时不做的事

不增加epsilon掩盖非法输出；不按已知标签重新归一化预测；不只挑选HIA下降例；不把unknown call当zero；不把parse拒绝当correct negative prediction；不为timeout更换seed；不把currentness错误改为允许旧材料；不把独立checker生成的新预测混入原结果。

## E. 全成本口径的固定字段

每seed/arm/generation/phase记录：
actual_reader_calls、reader_attempts、source_rows、attention_pairs、head_decodes、payload_bytes_read、artifact_publications、journal_frames、native_attempts、native_confirmed、native_unknown、native_role、operator_scalar_work_estimate、wall_ns、process_cpu_ns、peak_rss_bytes、bytes_written、cold_load_ns、failures。

原生耗时含FFI/host开销与纯核时间分开（如果没有纯核测量，不编造）；shared preprocess的总费用和按arm分摊的费用并列。对比按真实cost-versus-utility；同forward上限不推出同CPU秒、同内存或同能耗。新的主张必须在观测的共同预算区域上比较，不用一个方法的更高总预算胜利来命名“同预算优势”。

学习器 φ 固定、两代参数 θ 改善属于自动学习。若未来要审 RSI，必须另立可变improver参数/代码、独立metatask和固定worker预算，对“旧improver+同额外数据/搜索”作强对照；本片不会拿HIA调用成功替代这项证据。
