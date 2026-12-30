# 固定有限图的 Bellman 误差求解与独立验证

本包把已审的 `bellman_gap_and_encoder_sufficiency_v1/THEORY_ZH.md` 落实为可执行参考。输入是完整、固定、有限无环控制图；输出包含当前策略的所有动作备份、最优值区间、Bellman 剩余误差、保留事件概率的误差递推和同特征状态的动作冲突。八个图明确为合成数学输入；实际 DS 接入尚需独立适配与完整 producer/reader 结果。

## 数学与实现

所有备选动作使用同一张 own-policy 子值表。Stop 扣 emit 和 decision；reset 扣 P=1/2000 和 decision，后继系数1；flow 以 h=1/4、β=1/2 算 NDU，扣 flow fee 后乘4/5，再扣 entry 和 decision。root 最后扣一次固定前缀。固定请求 μ=(1/2,1/2)，initial h=1/2、β=1/4。4/5对应既有代码的1/ALPHA，并非待优化的模态 exposure。

程序先递推覆盖全部策略的值区间，要求全部动作与 root 值均在 K=[−1/16,1]。平方根用128-bit二进有理外向格；不静默修复负的残差上界，不把下端最大的动作称为精确 argmax。flow 误差通过15p/32≤q≤min(1,49p/32)、Σq=1传播，reset系数保持1。初始误差界为(81 max E+47 min E)/128，并与直接最优值区间的界取较紧者。

策略改进仅切换“新动作下界严格大于旧值上界”的节点；相等或重叠时保留旧动作。同九维特征与 mask 的组计算共同动作的最大局部后悔和 η 区间。η下界>0证明没有共同最优动作；没有正下界时不反推共同最优存在，也不声称5×9线性头可表达任意特征表。

## 独立验证

`verify_control.py` 不导入 producer、fixture、控制核或求根算法；它核根端点的平方不等式，以原始二阶矩计算方差，以不存在改善质量转移的交换条件核 q-box 优化，并逐项接全图子值。`reference_enumeration.py` 用另一套160-bit整数二分根，完整保存八图168个合法策略，包括较差策略，同时枚举特征可测策略。

| 图 | 核心关系 |
|---|---|
| equal_stops | 精确零差距 |
| all_action_own_children | own和optimal子值备份不同 |
| alias_opposite_reset | 同特征/mask的严格冲突和全局表示损失 |
| shared_reset | 共享入边完整，reset不折扣 |
| unreachable_local_improvement | 局部严格改善而全局不变 |
| reset_exact_tie | 保留原动作 |
| skew_probability | 概率敏感界更紧 |
| skew_atom_permutation | 16事件同步置换不变 |

18个完整错误结果预注册为未来拒绝检查，覆盖原16项子值混用、漏动作/事件、错误残差/费用/折扣/概率/根界、请求权重漂移、冲突抹除、并列切换和越界结论，并新增 False 冒充 Fraction(0) 方差、True 冒充 Fraction(1) radical 的两项精确类型负控。该集合不穷尽所有错误输入；源码冻结时尚未执行任何正负例。

独立 `saved_registry.py` 固定八图顺序、唯一全集和每图36/36/4/8/8/4/36/36策略，总数168。每份负例的 kind/case/input_file/base_analysis_file 四元标识、完整base和完整mutation均核对；重建函数不调用producer的negative。`verify_control.exact()`递归保持dict/list/tuple/Fraction/bool/int的精确类型，防止0/1值相等掩盖类型变化。所有保存检查结果也作全对象严格类型比较。

## 执行和保存

云资源的真实检查保存在 `root_hard_codec_finite_execution_v1`，当前有忙碌、已有实例或启动未确认。此包另定义 HeptaRuntime operator host `rog`，不调用云入口、伪造云 attestation 或修改注册资源档位。

producer和fresh saved reader各为work120秒、close最多60秒、absolute180秒；CPU90/120秒、AS256MiB、单CPU、nice≥15、NOFILE64、CORE0。H请求210秒，producer外层512MiB、reader1GiB。单文件4MiB、原件累计32MiB、压缩归档4MiB；读取≤96成员、展开32MiB。create-only写、fsync、全字回读保留完整源、输入、枚举、反例和失败前缀；硬终止与介质错误仍可能阻止完整关闭。

`READ_SAVED.py` 新进程核同一H job的完整normal/start/status/全部日志与receipt/归档，再核全图、168策略和18反例。它不导入producer/fixture；重跑同一个独立算法不称为第三种算法。root另核真实服务回执与全量归档。

H输入保留原服务body的JSON字符串，拒绝重复键和非有限metadata浮点，保留u64整数精度。exit_code、offset、next_offset、size、seen/stored和协议计数必须严格int，EOF必须bool。REQUEST.argv逐字接normal.args[3:]；source/provider/host/no-retry完整相等。producer receipt的archive.bytes与sha256都接完整ZIP，receipt原文与实际stdout分别保留、语义严格相等。所有source ZIP成员（含其MF）完整展开、核CRC/长度/SHA/EOF，并与source-before/after及当前安装文件全文相等。实际耗时float仅留原PROCESS/receipt与普通LIFECYCLE.json；精确数学RESULT只保存LIFECYCLE字节pin。

成功producer预注册58个归档成员：8个控制/来源原件、8×4案例原件、18个完整负例。FILE_INDEX不自哈希，完整ORIGINALS.zip与末RECEIPT在ZIP之外。非成功仍保全实际形成的前缀，不把缺失最终ZIP或关闭失败写成PASS。

完整外部安装器只用标准库解包、校验和AST，不import任何数值模块。它以新任务目录O_EXCL创建全部源，逐件fsync和全字读回，保存完整请求/结果/前缀/receipt。安装work90+close30/absolute120、CPU30/45、AS256MiB；安装H normal150秒/512MiB。既有目录或不同字节均拒绝，不自动清理或重试。该安装预算不改变producer/reader的120+60/180合同。

任务root仍为已明确选择但尚未安装/执行的 `/home/qian-qi/HeptaRuntimeTasks/ndu-bellman-gap-finite-29c21622-v1`；本地源revision为v1r1，新MF为唯一允许来源。沿用从未执行的原task/key不是重跑失败请求。后续若出现实际失败，必须保留原key与前缀，不自动换key。外部delivery提供完整install/run normal、saved normal模板、原文INPUT模板和待审flags；尚未获得的actual字段都是null。

## 源码冻结时的状态

9个活跃Python文件已写入和静态解析，外部installer另列。实际数学执行、完整回收和fresh reader尚未发生。未来actual单独保存。源码检查不计数值PASS；本包不证明真实模型NDU增益、W/encoder/exposure梯度、连续控制全局最优、HIA性能或部署的信息充分性。

旧DRAFT01完整源码ZIP、MF和独立peer HOLD原文均在provenance，未修改旧目录。本次关闭的是该HOLD提出的保存验收来源与精确类型问题；新独立peer/root源审批/实际均仍待完成，不能将本实现自检写成旧版或新版科学PASS。
