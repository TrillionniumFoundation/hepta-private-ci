# 固定外部 baseline origin 的 RNG 非干扰合同

本件只证明本任务所冻结入口的源级数据依赖，并定义运行时必须逐项成立的条件。它不把“零 sampler”当成证明，也不宣称任意 Torch 后端或任意未来源码都是纯函数。当前交付未执行任何资格或科学调用。

## 1. 两个完整状态均保留

旧来源是原纯内点完整 H、父/子 RESULT、完整 MANIFEST、SOURCE_FREEZE、三个 k0 已闭合 origin。旧 key 包含原 14 字段，三组 Python、NumPy、Torch RNG 记录原样保存且参与旧 key 的 SHA。旧数组必须与这个旧 key 对应；不得把 SOURCE_FREEZE 或旧状态字段替换成新值。

新状态由原 FixedState.capture 建立并逐行前后检查，仍包含全部 RNG 字段。跨运行等价关系仅允许 python_rng、numpy_rng、torch_cpu_rng 不同；其余字段必须相同。允许差异本身不是准入证据，必须同时满足以下固定源码与运行时条件。没有可恢复 RNG 原字节，故不恢复、不重置、不由旧散列伪造状态。

## 2. 已全文审阅的确定性依赖

HISTORY_INPUTS 的 deterministic_dependencies 精确列出 22 件，旧/新 freeze 与实际完整文件字节三方相等。实际 sys.modules 路径、重要导入别名以及 JointLowCost 对象身份必须落在这些已核文件。新的入口只能复用原 run_trial；endpoint_pass 的改变只把 StagedAcceptance 指向原算法的固定鲁棒统计子类。

| 部分 | 可达操作及数值输入 |
|---|---|
| model.JointLowCost 初始化 | 从固定 checkpoint/generator/actor 数组显式构造张量与参数；无随机初始化。constructor 与 load_model 的原文均绑定。 |
| pinned_inputs / weight_inputs / prototype | 固定 512 输入顺序、公开 128 维数组、离线 target/label 与 21 角色；加载和初始化在 forward 外单独计时。target/label 不传入可用动作特征。 |
| model 的 draft/mlp/linear/context/features | 固定参数、buffer、公开输入和明确枚举的 token/history；CPU F64 linear、tanh、softmax、sigmoid、gather、排序、拼接；没有采样函数或 RNG 状态到数值结果的数据边。 |
| endpoint_row / row_ops | 固定 320 叶完整遍历及已登记 actor/图像路径；所有数组起始占位最终须完整填充和有限。无自适应随机探索。 |
| forward_ledger | 包裹原 linear 以登记次数、MAC、输入/输出摘要；时间只写账本，不进入 logits/概率/叶值。observer finally 恢复原绑定。 |
| directed_path / positive_midpoint / exact_law | 精确整数/有理数构造量化表；见证使用固定目标 cell，不取随机数。原 141 个表与完整节点原件保留。 |
| baseline_state / baseline_blocks / bounded_npz | 状态读取、严格 NPY/NPZ 解码和完整数组字节核对；RNG API 只在状态捕获中读取其记录。 |
| e96_bias_edit / weight_witness / e96_backtrack_runtime | 两块显式复制、原全 21 角色恢复、固定十条见证和 finally；不设置 seed，不绘制随机权重。新的 hit 不调用 baseline forward 或 baseline role copy。 |
| endpoint_law / endpoint_metrics / row_metrics / row_evidence / hard_mac_actual / exact_cost | 原精确 law、质量/像素/物理 MAC 及源记录核验。新的评分和必要 CE 仍实际计算；没有借用旧 CE 数值代替本轮候选。 |

上述清单是固定入口的完整已审依赖，不是对任意 Python 源的自动纯性判定器。新出现的依赖、模块位置/别名不符、源字节变化或旧来源缺失均拒绝，不退回 baseline 重算。

## 3. 当前运行的实质门

同一 Root 已审恢复 runtime epoch 的全部固定字段必须相等，包含十四关键文件完整 SHA、完整安装树元数据对既有完整 SHA epoch 的绑定，以及 703 个额外 stdlib/RNG 源的完整自然身份与 SHA。registered_gate_IO 只作为当前实际费用记录，不以旧费用替代；其余 runtime 字段不被投影掉。

模型必须仍是原 JointLowCost；18 参数加 3 buffer 精确覆盖 state_dict 全部 21 项，逐字与实际 STEP600 身份一致。模型及子模块 eval、模块/全局 hooks 为空、参数无 grad/不 requires_grad、无实例方法覆盖。CPU/F64、同 dtype/舍入、单 intraop 与 interop 线程、autocast/inference/grad/确定性配置均依原入口及完整状态检查。恢复后再核全部角色。

源级结论以这些固定 CPU 算子在同一已登记运行时及数值环境下实现其确定性函数语义为前提。这不是全硬件机器证明；若实际环境或实现身份不同即不准入。旧/新物理见证仍按原十次保留，当前基线见证必须逐字匹配缓存的相应完整叶值；这些局部见证不替代全源码依赖论证。

## 4. 等价论证

固定一行公开输入和显式历史标签。构造器直接使用固定的全部参数、buffer 和输入字节；在相同算子语义下，第一算子的结果相同。逐数据依赖归纳，五个模型方法、固定分支/顺序、每一个完整枚举叶及其未舍弃的数组值相同。正中点量化和参考节点由这些值的精确表示唯一确定，故完整 26 数组与 141 节点的物理来源相同。

这条归纳不引用 RNG 状态值：RNG 状态只用于前后完整状态守卫，不被任何可达数值操作读取。因此可在明确核完这条依赖链后投影三个 RNG 字段以比较跨运行的数值语义。它不能用于存在 draw-and-restore、随机 dropout、随机算子、随机初始化未完全覆盖、隐含可变 buffer、hook 或未登记调用的其他程序。

每次实际复用仍核当前完整状态不变，包括三个 RNG 记录。旧记录继续描述历史 origin；新行的 external_origin 单独携带当前前/后状态、桥身份和该范围说明，避免把旧状态伪装成本轮状态。

## 5. 全量 ready 与失败

原三组每组 34 文件首遍完整 SHA：TRIAL_RESULT、MODEL_ROLES、16 NPZ、16 gzip。随后全部 1536 行/48 卷真实有界解包，核原行/节点/状态/输入及每行 26 数组；完整 EOF、原 raw extent 和关闭成功后才 ready。任何部分完成不能产生 ready。

每个新 hit 重读对应原 NPZ/gzip，并重新核整行数组/节点、当前状态；原评分、law、必要 CE、所有五门以及新增四门照算。最后完整复读所有历史来源及两侧 22 源；关闭或复读失败保留第一错误并使整次失败。没有新 baseline forward 的回退路径。
