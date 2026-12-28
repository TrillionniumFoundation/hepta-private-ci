# HCSN 基座干细胞：全仓研究审计、CPU 直接赋权与三档实机结果

日期：2026-12-28，America/New_York。研究对象为 Hepta Neuron、Hepta Cell 与整体 RSI 所需的共享基座。本报告整合组织发现、分支补查、架构和接口审计、权重编辑文献，以及本轮新执行的 CPU 构造、GPU 前向、冷恢复和 HIA 原生调用。历史成绩与本轮结果分别标明，所有结论以固定源码、真实参数和原始执行回执为依据。

## 一、已经完成的成果与架构决策

**本轮已在既有 0.1B、0.5B、1B 三档 HCSN 完整模型上，完成真实 MEM 权重替换、32 维解析读出、可写入任意新键值的关联权重记忆，并实际通过三档 GPU 测试。** 新键值限定在声明的 32 维 F32、有限值 [-1,1] 域，每个 bank 最多 4,096 条。参数在 CPU 上由显式公式或给定知识直接写入；构造没有梯度、优化器、随机权重初始化或标签拟合，GPU 只执行效果与数值测试。每档主资格 15 项、独立进程冷恢复 10 项全部通过；冷恢复输出逐位一致。三档父模型已经存在，本轮贡献是可辨识的新编辑、记忆机制和完整组合验收。

进一步把仓库中十一种真实 Cell role 及本轮设计的七族映射写入 K/V 权重后，每档 9 项知识组合检查全部通过，11/11 条均从实际参数读出。每档发生 132 次真实 HIA 原生调用，三档合计 396 次；HIA 选行路径与 Python 选行路径进入 GPU 后输出逐位一致。这里已经形成“固定来源知识 → CPU 写权重 → HIA 选择真实权重行 → 完整 HCSN 前向 → 数值解码”的闭环。

**最适合继续研发的骨干是：输入条件化 HCSN 事件 stem＋可寻址记忆＋紧凑 projective belief/NDU 控制＋十一角色适配。** 这符合 Cell 的事件、时序、状态、来源和动作合同，无需先规定为自回归语言模型或 BERT。当前精确回忆默认应走紧凑记忆路径：其误差为零，而经过稠密主体的误差约为 $10^{-4}$，本轮没有观察到 dense 主体的质量增益。三档模型保留为研究载体，用来检验后续真正需要表征和动态耦合的任务。

已经交付的是可直接编程、可编辑、可恢复的有限功能基座组件及其三档组合；通用语言和多模态表征、十一类认知能力、普通任务持续学习与整体 RSI 仍需独立任务和真实采用证明。参数规模能够精确盘点，能力规模必须由任务结果决定。

## 二、“全仓”究竟覆盖了什么

组织范围完整枚举了连接可见的 TrillionniumFoundation **37 个仓库**，下一页为空；逐仓固定 37 个默认分支 HEAD，并分别执行 `HCSN` 检索，37 次成功、最终失败 0，得到 88 个路径命中。此前多仓合并查询的空结果没有被当成缺失证据。实质 HCSN 内容集中在 hepta-private-ci、NDU、hepta-runtime；其他命中包括资源观察和编码归档的偶然子串，已单独分类。主仓、NDU 和 HeptaTorch 达到 25 条返回上限，31 仓未返回索引命中不能推出它们全部分支不存在相关内容。

主仓分支发现以保存的 6,034 个远端 head 为输入，完整记录其中 **251 个名称含 HCSN 的分支**的名称、SHA、日期串和主题。20261227/28 的四个 HCSN 名称候选逐项处置，同时扩展发现 19 个最新相关非 HCSN 名称分支，新增重点源审 10 个 head。补查取回 26 份文件，其中 17 份全文审读、8 份定向审读、1 份取回留存。此前主要候选固定在 `143a05e`、`f96ac595`、`26cec04`、`a35a683`、`55cbc64` 和 main `a09f6a4`。

覆盖层次因此明确：仓库、默认 HEAD 与 HCSN 名称分支身份是全量枚举；架构、接口、最新显著候选是重点深读。其余历史分支、未命中名称的内容和所有文件的逐字审读仍未完成，不能把 251 个分支列表写成 251 个分支全文审计。组织和分支完整记录保存在 `ORGANIZATION_SCOPE_ZH.md`、`LATEST_BRANCHES_ZH.md` 与 `ORGANIZATION_AND_BRANCH_EVIDENCE.zip`。

非主仓也有实质贡献。NDU 提供目标、成本、参数可达性与采用条件，并保留独立任务和总成本门未通过的结果；runtime 提供不可变补丁、有限求解、恢复、原生决策核及独立采用门。它们适合复用为基座的求解和治理组件，不能直接替代缺失的语义表示。[S01][S02]

## 三、为什么选择这一组合架构

### 3.1 先区分仓库中不同的“大模型”

| 候选 | 已有功能和证据 | 本次定位 |
| --- | --- | --- |
| main 输入条件化 direct stem | 三档真实稠密张量、完整 latent、流式状态、七个四维头；CPU 解析构造与 GPU 消费 | 本轮实际编辑的共享骨干 |
| 历史 RSI stem | 事件结构、数据学习、局部导数和有限拟合 | 继承架构知识，单独保留训练成绩 |
| protected direct-programmed stem | 规则写入受保护子空间，后续增加 projective 信念和预算策略 | 复用保护与控制算子，检验主体是否贡献任务能力 |
| 四输入大参数格点场 | 已知规则的高分辨率插值，另有 1,438 参数紧凑实现 | 特定数值控制组件 |
| Razr GLES 控制器 | 4,092 个系数、32 特征、64 状态、28 头，有限意图解析 | 移动端受限控制与 ABI 参考 |
| 最新 Pen／PFT／Cell 分支 | 固定表示读出、端点校正、持久生命周期、受控采用 | 接入和局部学习组件 |

main direct stem 的三档规模为 100,824,092、503,687,196、996,692,508；历史 RSI 系列和 direct-programmed 系列有不同参数数、来源和结果，不能混用。最新分支补查未发现一个在相同任务、信息和零梯度构造约束下，已证明质量更优的替换骨干。[S03][S04]

### 3.2 HCSN 对干细胞的具体优势

输入条件化两状态 stem 将事件驱动、时间尺度和持续状态写进结构。其通道包含 ready 状态 $a$ 与 boundary 状态 $b$，当前实现使用

\[
\dot a=0.5-(0.5+\mathrm{hit})a,\qquad
\dot b=0.75\left[(3\mathrm{call}+9\mathrm{put}+4a\mathrm{hit})/16-b\right].
\]

这使时间常数、事件响应、重置和已知状态转移能够由知识直接赋权，为接入不规则时间观测与长期运行 Cell 提供结构上的研发优势。本轮父模型的 dt 是内部输入条件化时长，value32 路径没有真实物理 Δt 输入；实际墙钟间隔及其数值合同仍需下一步接入。当前输入在区间内固定、同层旧 boundary 不反馈同层速率，使仿射扫描成立；流式状态为 $O(LD)$。可共享不可变参数，同时为不同 agent/cell/scope 保留独立状态，比把所有历史不断拼成文本更贴近现有运行时接口。[S03][S04]

可编辑记忆和小读出将“稳定动力学”与“可修正事实”分开，能够精确报告修改了哪些参数、哪些来源和哪一代状态失效。PFT 可进一步用共享系数、图度量和保护约束协调不同 Cell；NDU 则把计算、等待、通信、行动收益统一放入选择目标。这些优势来自结构和合同的可解释性，需通过相同预算的任务对照兑现。

代价也清楚：现有稠密计算仍为 $O(LD^2)$，便携扫描的工作量为 $O(T\log T)$；32 维输入不会自动给数亿权重提供独立知识。第一层 drive/time/gate 至少有 $3D(D-32)$ 个实数模型不可辨识方向。参数总数、生成器自由度、可编辑容量和任务维度应分开核算。

### 3.3 紧凑信念控制器已有更强的任务贡献证据

最新 projective stem 从六维原始 Q24 事件出发，以 CPU 写入的正矩阵计算 $z'=zF_{a,o}$、$p=z/\sum z$，再按有限预算策略选动作。已保存的 350 条轨迹、1,888 个事件中，posterior 最大误差 $4.44\times10^{-16}$，预算和动作不一致为零；清空 belief、保留账本和期限后，127 次动作改变，条件 Brier 增加 0.0478187。这说明动态信念确有有限任务价值。[S05][S06]

该任务是已知两态环境、最多 64 事件、规划深度不超过 3。三档 dense/lane/compact 在各 1,120 个事件上动作相同，未证明 dense 质量收益。另一条保护子空间设计满足 $E^\top P=0$，沿 $E$ 读出的语义头在代数上无法利用位于 $P$ 中的主体残差。后续必须设计真实任务耦合，不能只看隐藏状态变化便认定能力增长。

### 3.4 让结构能力逐步转化为任务能力

这套组合有四层清楚的知识载体。第一层是作者可直接给出的算子知识，例如时间常数、单位转换、数值边界和可检验的状态转移；它们可编译成矩阵、常数及 HIA 程序。第二层是来源明确、能够撤销的事实和 episode，进入可寻址权重 bank。第三层是把真实观测映射到这些结构的表示与路由；第四层是根据结果提出并评估下一次改进的程序。前两层适合先取得精确构造证据，后两层需要更强的独立任务。

因此，干细胞的“分化”应体现为可执行差异：共享事件表示和只读知识保持一致，角色 adapter 选择不同输入、状态、目标和合法输出；Plasticity 提案携带受影响坐标与保留条件，Evaluator 使用独立任务判定；Router 按任务价值与费用决定调用 compact 或 dense。这样多角色共享可以降低重复存储和编码成本，同时保留按角色、作用域、来源追踪错误的能力。是否产生正迁移，需要与独立小模型、共享表示加独立头等基线对照。

在严格零梯度约束下，可持续增加已经理解的算法、合同和有限知识，再扩大可验证的组合范围。每次增量应说明新增信息来自哪里、参数怎样表示信息、什么任务需要它。只有当读出任务实际依赖主体状态，新增宽度或深度才有机会带来可归因收益；扩大文件体积本身不能承担这一步。

## 四、Hepta Neuron／Cell 真正需要的基座

源码 `CellRoleV1` 有十一项。七族是本轮适配设计，Communication 为横切功能；role 标签本身不会生成对应认知能力。[S07]

| 本轮族 | 源码 role | 应由基座提供的功能 |
| --- | --- | --- |
| PERC | Representation | 带来源、时间、缺失标记的表示及噪声适应 |
| MEM | MemoryRead | 短期状态、精确持久回忆、纠错、撤销与来源检查 |
| PRED | Predictor | action-conditioned 预测、多步误差和不确定性 |
| CTRL | Value、Decision、Planner、Router | NDU 条件价值、合法动作排序、路由和停止 |
| VERIFY | Evaluator | 独立 critic、残差、OOD 与 abstention 建议 |
| ACT | ActionProposal | 有类型提案、真实效果、重复与部分完成处理 |
| LEARN | Plasticity | 编辑提案、保留条件、采用、回滚与未来学习 |
| 横切通信 | Communication | 有界消息、作用域、终止与通信成本 |

输入并非只有一个向量：`CellStepInputV1` 包含 operation、agent/cell/run/principal scope、source frontier、objective/NDU 身份、时钟、deadline、原始 observation bytes 和完整合法候选集合。当前 Neuron V1 最多 512 输入特征，sequence provider 限制完整 sequence 的 values 总数不超过 512；共享 encoder 的 4,096 维能力不等于旧 wire 可以自动扩宽。三档内部 1,024／2,048／2,560 维状态必须通过版本化投影或新 consumer 接入。[S08]

输出 drive/prediction 为 1..256 维 signed Q24，范围为 [-8,8]；动作概率由单独的 candidate policy 表示。模型、权重、预处理、投影、量化、backend、runtime 和 device 必须共同定义执行身份。共享参数可以去重，循环状态必须隔离；已提交请求重试返回原 receipt，不应再次 forward。

本轮 adapter 的状态身份实际绑定 parent manifest、patch manifest、backend_identity、bank digest/generation、scope 与 source_frontier。修改 bank 或来源前沿后，旧状态必须显式 reset；已消费记录到期后不得继续携带其状态，未消费的过期记录不应污染有效状态。这闭合了研究组件的组合语义，接下来还要让真实 Neuron owner 消费相同身份、状态和结果。

## 五、本轮如何直接写入真实权重

### 5.1 可寻址 K/V 权重记忆

新模块持有实际 `K,V ∈ F32[n,32]`，每个值有限且位于 [-1,1]，上限 4,096 条。`memory_id`、scope、source revision/digest、过期时间、撤销标记和 revision 独立保存在元数据，payload 只存在 V 矩阵。查询以 K 的矩阵关联及逐坐标精确比较确定匹配，构造选行向量 $s$，返回 $s^\top V$，没有从元数据字典返回答案。[S09]

插入和修订通过 `expected_generation`、`expected_digest` 做条件检查，采用 copy-on-write 返回新 bank 与 receipt。同一 memory_id 修订仅改变对应行、revision 递增；跨 scope 相同 key 隔离；同 scope 多个活动匹配返回 Conflict。未知为 Miss，来源前沿未知或不一致为 Stale，过期为 Expired，撤销为 Revoked。撤销真实清零 V 行并保留 key tombstone。

bank 身份覆盖 generation、parent digest、全部元数据和 K/V 字节；保存到新目录的 JSON＋NPZ，重载禁止 pickle，并检查 dtype、shape、有限值和完整 digest。独立 oracle 测试覆盖 256 条干扰、纠错保持、跨进程重载、篡改拒绝和真实 V 干预；12 项独立记忆测试全部通过。随机键值只用于独立评价负载，构造器没有随机初始化或从这些样本拟合权重。

与仓库已有知识模块相比，本轮增量是构造后可加入新的任意键值。旧 r2 knowledge 已有 46 个单位／校准项和 19 个算法、128 次顺序编辑，但其 65 列键集合固定；持久 Memory 和 router 研究也早已存在。本轮补上特定可寻址能力及三档组合，不重置已有工作的起点。[S10]

### 5.2 三档完整 stem 的解析左逆

父模型输入投影由 DCT 正交基构造。记 $C_{32}$ 为宽度 $D$ 的前 32 个正交列，

\[
E=\frac{\sqrt D}{8}C_{32},\qquad
P=\frac{8}{\sqrt D}C_{32}^{\top},\qquad PE=I_{32}.
\]

CPU 编译器直接生成 P，真实替换 `heads.MEM.weight=P[:4]`，bias 为零，并新增完整 `memory_readout=P`。查询得到的 value32 经明确的新事件预处理进入父模型，完整 hidden 再被 P 读出。因此新 MEM 头与 32 维输出均由实际模型张量产生。其余父模型张量保持原值，加载时核验全部字节，CPU 完成赋权后才移到 GPU。[S11]

若完整 hidden 为 $h=Ev+r$，则 $Ph=v+Pr$。解析左逆保证理想嵌入可读回，实际 F32 舍入和主体残差必须实测。本轮的 body-zero、真实 V 清零、同历史保持和冷恢复正是用来区分各部分贡献。该构造把明确可编码知识写入确定坐标；知识目标和语义编码仍需由可信来源与设计给出。

## 六、三档实机数字与消融

以下来自 `gpu_v2/{0.1B,0.5B,1B}/report.json`。设备为 AMD Radeon 890M Graphics，Torch 2.13.0＋ROCm 7.14.0，F32，TF32 关闭。每档完整模型的所有线性调用点均实际执行，分别为 105、129、161 个。构造、加载和 GPU 测试独立记账，梯度步和优化器步均为零。

### 6.1 实际参数数

| 规模 | 原父模型 | 加 32D 读出 | 再加 64 条 K/V 测试 bank | 真正改变的父系数 |
| --- | ---: | ---: | ---: | ---: |
| 0.1B | 100,824,092 | 100,856,860 | 100,860,956 | 4,096 |
| 0.5B | 503,687,196 | 503,752,732 | 503,756,828 | 8,192 |
| 1B | 996,692,508 | 996,774,428 | 996,778,524 | 10,240 |

新增读出分别为 32,768、65,536、81,920 个系数；64 条 K/V bank 共 4,096 个系数。十一 role 实验使用另一份 704 系数 bank，其组合总数为 100,857,564／503,753,436／996,775,132，不把两个不同实验 bank 重复计入同一模型。

### 6.2 数值与因果贡献

| 规模 | K/V 精确查询最大误差 | 完整 stem 最大误差 | 完整 stem MSE | 主体残差清零 MSE | compact MSE |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.1B | 0 | 0.0001426935 | 3.31247e-9 | 1.05752e-13 | 0 |
| 0.5B | 0 | 0.0001285672 | 3.55667e-9 | 2.11652e-13 | 0 |
| 1B | 0 | 0.0001274347 | 3.70931e-9 | 2.97731e-13 | 0 |

每档 64 对回忆均通过；31＋33 事件的流式续接与完整执行最大差为零。修订 8 对记忆后，模型输出最大改变约 1.996，未修改 V 行逐元素保持；将真实 V 清零后，输出明显改变，对原值的 MSE 约 0.339907。这证明输出依赖实际记忆权重。

同一事件历史下，未修改键的输出逐位保持。若较早事件内容改变，较晚未改键的输出仍会因循环状态产生 $8.34\times10^{-6}$ 至 $1.13\times10^{-5}$ 的漂移；有限键保持不能被扩大为任意历史不变。拒绝的 Miss／Revoked 查询不会推进 stem 状态，四类代际和身份变化要求 reset。

三档主资格各 15/15；独立进程冷恢复各 10/10，输出逐位一致、最大差为零。这些结果的原始 SHA、输入身份、源码身份与加载收据均随各 `report.json` 保存。

### 6.3 成本给出的研发选择

| 规模 | CPU 完整加载核验赋权／秒 | GPU 传输／秒 | 首组 64 事件完整前向／秒 | 64 次 compact 查询／秒 |
| --- | ---: | ---: | ---: | ---: |
| 0.1B | 1.120 | 0.521 | 0.5693 | 0.002744 |
| 0.5B | 8.061 | 1.506 | 1.0495 | 0.003339 |
| 1B | 11.385 | 2.137 | 1.1611 | 0.002696 |

这些是本次单轮 profile，包含不同冷热状态，不用来宣称通用加速比。更重要的证据是精确回忆在 compact 上误差为零，增加 dense 主体没有改善该任务。后续预算应优先投入新的表示、状态依赖决策和未知任务，要求 dense 在质量或总净效用上击败紧凑基线后再默认启用。

## 七、已写入的 Hepta 知识与真实 HIA 链路

### 7.1 十一角色知识种子

知识源固定为 main `a09f6a410113eea200c5d4651d1c61d8dc7e0fea` 的 `cell_role.rs`，直接取得 Git blob 原始字节：22,522 字节，SHA-256 为 `2f9378c1211a14c4f52aee8944374d27f7231ef77e4f7de35500dcc5ba594ae6`。角色事实来自源码；PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN 对应关系由本轮明确设计，Communication 单独编码。

value32 的 0..10 位分别存十一 role，11..17 位存七族，18 位存 Communication，19..31 位为零。解码器独立读取角色、族和通信位，拒绝非法组合，不能先查角色名再补答案。CPU 对全部角色读出误差为零；真实改写 V 将 Representation 改为 MemoryRead 后，读出随之改变，反事实记录明确标为非源码事实。

| 规模 | 组合检查 | 角色事实正确数 | 最大数值编码误差 | 真实 HIA 调用 | 两条 GPU 路径 |
| --- | ---: | ---: | ---: | ---: | --- |
| 0.1B | 9/9 | 11/11 | 0.0001510362 | 132 | 逐位一致 |
| 0.5B | 9/9 | 11/11 | 0.0001376219 | 132 | 逐位一致 |
| 1B | 9/9 | 11/11 | 0.0001363567 | 132 | 逐位一致 |

数值解码门槛在评价前固定为 0.2。这是指定码本的正确性门，不是语言或十一种认知任务的准确率。已完成的增量是有源码来源的事实真实进入权重并经模型读回，为下一阶段加入 Cell 合同、HIA 算子及可验证技能提供同一通路。证据见 `HEPTA_SEED_CPU_V4.json` 和 `hepta_gpu_v4` 三份报告。

### 7.2 新 HIA 选择核做到了哪一层

本轮 authored Core 实现六个 u64 输入的 `memory_match`，用 19 个比较、布尔和选择操作返回真实行号 token。直接 x86-64 后端产生 824 字节 text，链接后的共享 ELF 为 13,720 字节；没有 LLVM、C 代码生成或外部汇编器。精确 Core admission、编码检查、最终 ELF 绑定以及声明 profile 内独立 lowering refinement 均取得通过记录。[S12]

实际保留了 77 个边界／单比特 workload、977 次本地 ELF 调用的十组检查、4 次 bank bridge 调用，以及上述三档共 396 次 HIA→GPU 调用。ELF SHA-256 为 `e3d19b028eb8b806f16107241c8dec2dbba2cd718ba3db036e5f0d26108985e8`。调用请求与原生返回先落入 durable journal，再接受结果。

这个核采用明确的有限 profile：key32 每维恰为 ±1，因而可无损打包为 u32；V 必须精确落在 signed Q24；bank 不超过 4,096 条。范围外返回 UnsupportedProfile，预算不足返回 BudgetExceeded，不接受局部扫描结果。生命周期和来源仍由 host 检查，原生核返回的行号选择真实 V，V 向量加载和 GPU stem 仍由 host/Torch 执行。它闭合的是实际 HIA 选行，不代表完整三档模型已经 HIA 化。

### 7.3 必须同时计入已有的完整 HIA 研究

最新 `85c5b963` 分支已有 **37,212 参数、两层 Q40 模型的完整 HIA 前向、信用计算和有限更新**：36,992 个可写坐标、220 个固定坐标，50 次原生调用中有 5 个接受正步、14 个接受零步，拒绝记录保留；正步有独立连续目标下降区间。不能继续把整个仓库的 HIA 进度概括为只有一个标量核。[S13]

该有限模型的成果尚未转移为三档基座的完整 forward、采用和未来任务收益。旧 projective renewal 核又有独立缺口：58 个 Core 操作中的 checked MUL/DIV 尚未被相应独立机器码 checker 覆盖。新选择核只用已支持操作，故其通过不自动修复旧核。后续需要分别完成算术语义、实际指令解码、非法输入、最终 ELF、状态和 ABI 的证明与执行资格。[S14]

## 八、Parameter Field Theory 怎样用于真实编辑

PFT 在这里适合承担参数图、共享系数、边界约束、度量和最小改动求解。把参数场写成 $\theta(z,t)=\sum_j a_j\phi_j(z,t)$，固定基与可观测算子后，可由已知输入输出、轨迹和约束解有限逆问题；目标值必须有知识或实际观测来源。单个端点不能确定所有自由度，例如 $Wk=v$ 的解族为

\[
W=\frac{vk^\top}{\|k\|^2}+B\left(I-\frac{kk^\top}{\|k\|^2}\right),\quad k\ne0,
\]

其中 B 任意。正则化能选出某种最小改动解，不能让未观测世界知识凭空出现在剩余参数里。最新 PFT 分支的 same-hidden 绑定、共享场逆问题和 fresh-task 失败记录都支持把可达性、来源和任务效益分开验收。[S15]

本轮实际执行的是前述 DCT 左逆与 K/V 直接写入。对于下一类可编辑读出，可采用清楚可验的硬保护／软写入目标：令旧读出为 W，编辑键 K、目标 Y，保护键列空间的正交基为 Q，设

\[
N=I-QQ^\top,\quad A=NK,\quad R=Y-WK,
\]
\[
\Delta W=R(A^\top A+\lambda I)^{-1}A^\top,\qquad \lambda>0.
\]

它最小化 $\|\Delta WK-R\|_F^2+\lambda\|\Delta W\|_F^2$，同时满足 $\Delta WQ=0$。实现应做线性求解，不显式求逆，也可用 $A=K-Q(Q^\top K)$ 避免构造巨大投影。精确写入需要检查目标可达性；当新键落在保护空间或冲突键要求不同答案时，应明确拒绝或报告软误差。

顺序编辑还要管理容量：可用方向仅 $d-\mathrm{rank}(Q)$，不断增加独立硬保护会耗尽空间。可修正事实应更新或撤回旧目标，不把互相矛盾版本永久累加。秩阈值应参考原始 K 的尺度，防止把投影舍入噪声当成有效方向；实际 F32 补丁必须重新测保护、全轨迹和冷恢复。图度量可把共享 Cell 参数耦合写入成本，但不会取消这些信息与数值限制。

生产接入还有协议约束。PFT shard V1 允许 2..16 logical owners、每 owner 一片、每片最多 64 MiB，F32 总上限 268,435,456 个系数，因此完整 0.5B/1B 需版本化多 chunk reader/admission。现有 boundary candidate 又要求 DatasetDerived 与特定 solver 原件；直接 authored 权重需要真实 construction provenance，不能用未执行的求解或训练回执填充。[S16]

## 九、最新权重编辑研究带来的选择

检索截至用户日期的一手论文后，关键区别是“编辑已训练表示中的知识”和“从零构造具有指定功能的参数”。前者的语义坐标通常来自预训练；闭式更新并不消除表征、目标和评价需求。对本项目最有用的是保护、可寻址分区、冲突处理与稳定有限求解。

| 文献 | 可复用内容 | 对零梯度直接赋权的含义 |
| --- | --- | --- |
| ROME／MEMIT | 局部秩一和多层批量事实更新 | 依赖已训练模型中的键与目标，不能直接产生从零语义 |
| EMMET | 保存与记忆的统一目标，精确等式与最小二乘区分 | 适合设计编辑的可达性与残差报告 |
| AlphaEdit | 将更新限制在保护键的零空间 | 保护有限表示方向，需检查自由度耗尽 |
| WISE／MEMOIR | 核心与侧记忆分离、分片和减少覆盖 | 可借鉴结构，完整方法含学习过程 |
| MeMo | 显式关联记忆和直接序列写入 | 接近本轮记忆路线；合成回忆实验不是一般语言能力 |
| UltraEdit，2026 | 闭式更新与持续归一化 | 最新算法明确有隐藏状态监督梯度和 backward，不能当作零反传方法 |
| StableEdit／RLSEdit，2026 | 白化、ridge 与递归二次目标 | 适合 CPU 顺序编辑和条件数控制，容量与分布仍有限 |
| AlphaEdit+／RuleEdit，2026 | 冲突知识、规则迁移与局部编辑局限 | 冲突必须显式处理，规则文字、实例执行和未见迁移分别测 |

上述结论来自原论文和官方来源，完整检索及细节见 `WEIGHT_EDITING_RESEARCH_ZH.md`。[P01][P02][P03][P04][P05][P06][P07][P08][P09][P10][P11][P12]

因此，“根据已有知识直接填权重”能够可靠实现明确算子、状态规律、类型规则和有限关联；本轮已经实际执行。要获得开放语义，需要把知识转换成能覆盖未见输入的表示与目标，并以未见任务证明，而不是把大量规则系数展开到十亿参数。适合当前约束的路线是持续增加可验证知识／技能及组合任务，让每次新增参数都有可测功能。

## 十、调试、独立审查与发布状态

原始失败没有被成功报告覆盖。GPU v1 暴露了 inference tensor 创建／版本计数兼容问题；修复为在 inference mode 外分配普通 CPU 张量，在禁用梯度的赋值区复制解析权重，再进行 GPU 测试，v2 完整三档和冷恢复通过。它没有引入优化器或随机初始化。

source_v3 的角色源文件文本抓取多出一个末尾 LF：22,523 字节，相比真实 Git blob 仅多 1 字节，导致 source pin 失败。修复使用 `git show` 原始 stdout 字节，不做换行归一化。v4 的 K/V 数值与先前一致，来源绑定身份改变；旧 source capture 及其无效的“精确 Git 字节”主张明确保留在 `SOURCE_PROVENANCE_AUDIT.json`，v4 重新执行 CPU 与三档 HIA/GPU 资格。

独立 adapter 审查还纠正了状态到期范围：只把实际消费记录及继承状态的 expiry 纳入租约，避免同 scope 未消费的过期记录误伤合法状态。现有测试覆盖消费到期拒绝、未消费记录不污染、整批失败无 forward、身份变化拒绝旧状态和流式续接。研究接口通过后仍保留 `production_admitted=false`，不会把源码发布自动当作服务启用。

源码已按八个阶段通过 GitHub connector 发布至 `research/hcsn-episodic-direct-memory-20261228-594abcc`。本报告引用的固定源码快照为 `39667d08f13e7c7d77930aaa3500a43188afa6ee`；它是源码发布阶段快照，后续报告和证据提交会继续推进分支，不将其标成最终 HEAD。各阶段 local/remote SHA 与原始运行回执保存于 `EXECUTION_RECEIPTS.json`。[S09][S11][S12]

## 十一、下一轮独立验证应怎样设计

后续评价应把三类问题分开计分。构造资格检查公式是否真的成为了参数、实际机器表示是否满足规定功能；编辑资格检查新知识进入、旧知识保持、冲突与来源撤销；任务资格检查对未见事件的预测、决策和实际结果。前两类通过是进入第三类的前提，不能直接累加为通用智能得分。本轮 64 对 GPU 回忆、独立 256 条干扰与 4,096 条容量上限也应保持各自含义：容量上限是合同，尚不是全部容量的三档压力测试成绩。

**先冻结构造器、目标范围和评价规则，再取得独立输入。** 新键、干扰顺序和旧任务抽样由独立评测过程提供；expected value 使用外部 oracle，不能调用模型初始化或同一解码函数生成答案。对精确关联，测试新键证明可写入性；对语义泛化，还必须改变表达、上下文和任务组合，而不仅是替换数值。对于由文本或图像产生的键，grounding 错误应计入总结果，不能只在人工给定正确键时报告成功。

一个适合立即推进的有限任务是带来源变化的资源队列调度：系统先接收设备状态和规则，之后出现延迟观测、费用变化与部分撤销，Cell 必须在预算和 deadline 内选择查询、等待、执行或 abstain。事实 bank 存设备与合同，事件 stem 保留历史，projective 模块维护不确定状态，CTRL 选择动作，独立环境给出结果，Evaluator 计算效用和违规，Plasticity 提出可回滚补丁。初始环境可解析、之后使用未见参数与事件组合，能够分别测已知算法执行和真实迁移。这是建议的下一阶段任务设计，未列入本轮通过统计。

同一输入与外部结果应同时喂给紧凑规则、精确记忆、无动态状态、未编辑 stem、仅编辑 head 和完整候选。若知识一样而 dense 仍无收益，默认保持 compact；若优势只出现在给定正确路由的 oracle 条件，应继续定位实际路由误差。评价要按任务 slice 保存收益和失败，避免总体平均掩盖少数关键场景退化。独立未来集在候选冻结后才使用，依据结果反复调参后的集合转为开发集。

顺序编辑应包含新事实、同键纠正、来源升级、删除、撤销后再建立和跨 scope 同键，并交错运行完整旧轨迹。每一步都记录修改坐标、bank 代际、实际读出、拒绝状态和资源代价；编辑后的旧循环状态按合同 reset，若未来允许状态迁移，就把迁移算子单独作为候选验证。重复修订的净效果应按最终有效事实计算，不把互相矛盾的历史版本都算作已掌握知识。

对 RSI 还需要把“模型更好”与“改进器更好”拆开。分别用旧／新 improver 改进旧／新模型，冻结可用信息、调用预算和评价器，在新的任务序列上比较学习速度、最终效用与旧任务保持。全部提案、被拒候选、CPU 求解、加载、GPU 测试、HIA 编译、通信和等待都进入成本。只有相同约束下多轮独立净增益，才支持继续扩大自主改进范围。

## 十二、距离整体 RSI 仍需闭合的真实 blocker

本轮已关闭任意新 exact-key K/V 写入、真实 MEM 编辑、三档完整前向、冷恢复、来源绑定角色知识与有限 HIA 选行这些具体缺口。后续工作应按能力和采用的因果链推进；每项都有可验证完成条件。

| 优先项 | 当前实际缺口 | 闭合条件 |
| --- | --- | --- |
| 语义 grounding | key32 和角色码本由显式编码提供，缺开放语言／多模态到键与状态的可靠映射 | 冻结前端后，在未见表达、实体、噪声和 OOD 上测正确检索、拒答与真实任务效果 |
| dense 的必要性 | 精确回忆和已知 projective 控制均未显示稠密主体增益 | 同信息、同预算比较 compact、无状态、初始 body、编辑 body；证明至少一类任务净效用正增益 |
| 十一角色分化 | 已写入十一种角色事实，实际能力和互相迁移未验收 | 各角色独立任务、跨角色组合、合法动作和完整费用；同函数换标签不计新能力 |
| 普通 provider 接入 | 最新分支已有受控 canonical CAS 与 generation 2 实际消费，普通任务完整路径仍不足 | 真实 source/model/Memory/NDU owner 从普通请求进入，并产生可重放 receipt 和冷 next-use |
| 大模型发布协议 | 0.5B/1B 超过 PFT shard V1，旧 wire 无完整宽 latent 合同 | native V2 多 chunk admission、全部字节 readback、版本化投影／consumer、故障恢复 |
| outcome 到采用 | 参数候选、Policy codec、lineage 与实际后续请求未形成完整常规链 | 独立 outcome→信用→数据→候选→评价→选择→发布→不同请求消费，保留拒绝和回滚 |
| 全轨迹保持 | 变更早期事件会改变后续循环状态；局部锚点保护不足 | 长序列编辑、完整旧任务 slices、来源撤销、状态迁移与反事实轨迹保持门 |
| HIA 扩展 | 有限完整小模型已有成果；三档全前向与旧 MUL/DIV 检查仍分开开放 | 声明相同参数／状态语义，取得完整 native 执行与独立 refinement，再分别验收采用 |
| 持续 RSI | 版本增加和一次自编辑无法区分模型改进、固定改进器适应与评价泄漏 | parent/new model × parent/new improver 的 2×2 交换，未来任务、旧任务保持、全部提案与评价成本、多轮净收益 |
| 审计完整度 | 组织和名称索引全量，历史内容未全部语义审读 | 对剩余分支按提交活动、谱系与源码差异继续去重核验，保留实际覆盖深度 |

最新 Cell federation 的受控采用、持久 Memory 漂移界和 HIA 小模型更新应成为这些闭合工作的起点，而不是重新报告“仓库没有实现”。同时，未知未来任务成绩必须由真实执行取得，不能由现有检查数量或参数总量推算。[S17][S13]

下一阶段最有价值的研究对象是**有持久新知识、跨事件状态、明确 NDU 成本并能产生独立结果的 Cell 小任务**。在同一个任务上串起新事实写入、延迟检索、预测、决策、真实 outcome、局部参数编辑与另一请求采用，保留 compact 强基线和全部失败。这样每一次权重编辑才能同时回答“写入了什么、改变了什么、保留了什么、是否值得采用”，并逐步提供整体 RSI 所缺的因果证据。

## 十三、证据导航与固定来源

本报告的三档数字可由 `RESULTS_SUMMARY.json` 和九份原始 GPU 报告交叉核对；CPU 知识、来源差异、独立测试分别由 `HEPTA_SEED_CPU_V4.json`、`SOURCE_PROVENANCE_AUDIT.json`、`memory_unittest_final_20261228.json` 支持。HIA 原生构建、请求、返回、资格与编译边界见 `HIA_NATIVE_EVIDENCE.zip`；完整范围证据见组织／分支压缩包。下列链接固定 commit 或论文正式页面，避免以后分支推进改变本次结论。

[S01]: https://github.com/TrillionniumFoundation/NDU/blob/419b467c6db6460959e4bf26c6089b1c17861c3f/research/ndu_joint_edit_20261226_27ca91/NDU_ORGANIZATION_AUDIT_AND_RESULTS_ZH.md
[S02]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/README.md
[S03]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/tools/hcsn/direct_stem_20261227/program.py
[S04]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/model.py
[S05]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/dynamics/projective_stem/campaign_v2/compact/QUALIFICATION.json
[S06]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/dynamics/projective_stem/memory_analysis_v2/MEMORY_ABLATION.json
[S07]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-types/src/cell_role.rs
[S08]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/cell_types.rs
[S09]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39667d08f13e7c7d77930aaa3500a43188afa6ee/tools/hcsn/episodic_memory_20261228/memory.py
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/knowledge/KNOWLEDGE_REPORT_ZH.md
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39667d08f13e7c7d77930aaa3500a43188afa6ee/tools/hcsn/episodic_memory_20261228/compile_patch.py
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39667d08f13e7c7d77930aaa3500a43188afa6ee/tools/hcsn/episodic_memory_20261228/hia_README.md
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/85c5b963ca73b41d0a39644d78d67626fd0dbebe/research/cell_system_review_20261227/continuation_r3_f8053/temporal_full_update_v1/RESULT_REVIEW_ZH.md
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/dynamics/hia_lowering_audit/AUDIT_REPORT_ZH.md
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/35d3c729b985037bdf7ddd71f49537a34dac9758/research/pft_boundary_solver_20261214/continuation_20261227_c1ae/RESEARCH_REPORT_ZH.md
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9a236cf2c4c282f31fdb13b6daf3011a4ca2307d/research/cell_federation/continuation_20261228/README.zh-CN.md
[P01]: https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html
[P02]: https://openreview.net/pdf?id=MkbcAHIYgyS
[P03]: https://aclanthology.org/2024.findings-emnlp.903/
[P04]: https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html
[P05]: https://proceedings.neurips.cc/paper_files/paper/2024/hash/60960ad78868fce5c165295fbd895060-Abstract-Conference.html
[P06]: https://aclanthology.org/2025.findings-acl.785/
[P07]: https://papers.neurips.cc/paper_files/paper/2025/hash/809a560bf60984be05180c071c352eaa-Abstract-Conference.html
[P08]: https://arxiv.org/pdf/2505.14679
[P09]: https://proceedings.mlr.press/v306/ma26f.html
[P10]: https://ijcai.org/proceedings/2026/265
[P11]: https://aclanthology.org/2026.findings-acl.728/
[P12]: https://aclanthology.org/2026.emnlp-main.421/
