# 三政策逐叶快照与 Q52：独立对抗静审

## 结论

在本次指定的冻结来源及接口前提内，未发现可定位的确定源码或数学阻断；没有要求修改该冻结包。此结论不等于 18 例已经执行，也不等于真实物理策略通过。新外层 Owner／AUTH 仍由作者与 Root 单独装配，本审没有重复审查或实现该部分。

对象为 DELIVERY_INDEX blob d688dd7acbf8371da697c417c177ca949c58100c，6286 B，SHA256 b3ba62770043bb842f8c83cd9a028ec368569ced13c66ed83d67efea293cdff7。候选 19 件、索引与 8 个必要原依赖，共 28 个对象、218746 B，全部两次完整取回相同，且 SHA256 与清单相等。逐件身份和语义范围在 READ_IDENTITIES.json。两个原训练依赖只核本次实际消费接口；不把全文字节取得扩大为重审其训练流程。

## 核查结果及具体位置

### 1. reserve-one counts 与完整叶 law

核过 source/exact_law.py::reference_node、source/positive_midpoint.py::compile_positive_midpoint 及 saved_internal_law.py::node_registry/paths/saved_row。两种实现都先按保存 binary64 权重的精确比值归一、为每个正权重保留一格，再以同一 ceil(R F−1/2) 规则分配剩余格；新核确实逐节点比较 counts，没有只比较概率和。

141 个节点、570 个节点输入字与原 tree/actions 形状一致；at 的第二动作和 ai 的第三动作必须精确为零。五路 10／100／100／10／100 叶与原 terminal_mass、flat_rewards 的 token/image 索引一致。短路径以 Q 的幂补齐至统一 Q^4 分母，全部 320 叶唯一且计数和精确为 Q^4。每行 1250 次路径整数乘法、320 次累计、1600 次投影与实际循环相符。正次正规数用例保留一个格，没有把 F64 的正支持误当作理想实数 softmax 的正支持。

### 2. TV 与同 μ 行

INTERNAL_LAW_ZH.md §3 的节点界成立：去掉零项后，端点舍入误差为零，内部误差绝对值不超过 1/2；由两项 L1 界得到 3(K−1)/(2Q)。合法路径的支持宽度给出 Σ(K−1)≤21，因此完整政策界为 63/(2Q)。固定根 Q32 凸组合保留此界；代码没有重复加原根舍入的 1/D。

saved_row 的 TV 格上界另保留 320 个向上投影造成的 160/2^160 余量。finite_catalog 的顶点是 511·ΣΔ/512²＋Δ_k/512，确为同一污染权重下的候选减基线。ratio 分子和分母分别用同一顶点折叠，未换成逐行 ratio 的均值。law envelope 使用实际保存叶值的振幅，允许原 F64 容差，没有在可接受范围略超 [0,1] 时仍强行套单位振幅。

### 3. 保存值与数学／物理结论分界

saved_row 分别保存 L（保存 mass/payoff 精确乘加）、逐节点归一 P* 的格包围、Q+ 精确期望，以及它们与新捕获聚合表的差。leaf_exp 只被当作保存的 F64 字值；leaf_argument 与 −5(Q_word−C/200000) 的差单独记录。没有把 torch.exp、F64 fee 字面值与数学 exp／精确 fee 偷换。

finite_catalog 的四个直接差列为 M、−Q、pixel、raw MAC；其 normalized_MAC_vertices 是 Q+ raw MAC／18000 的数学缩放，不能读作原保存 normalized F64 列的独立验收。逐行另有 normalized_qplus_minus_saved；正文 §5 将未来五列充分门独立列出。当前所有 physical_accepted 均 false，certified_CE_interval 为 null，conditional_acceptance 明示误差界是未认证假设。故没有发现将当前四列表结论冒充旧五门或物理 CE 的确定表述错误。

### 4. 捕获、布局、费用与负例

FULL_METRICS_CAPTURE.patch 两处、+11/−3 已从原 044bd132… 原文正反零模糊重构到 c6da8542…。默认原数值运算、先后次序及返回 Tensor 字段保持；新增仅 bool 门和现成中间值容器。capture_policy 在原 check_outcome 前移除该容器，原 Tensor 检查不会收到 dict。

原 tree 的每 context MAC 为 5792＋10·3200＋10·4928＋10·3200＋100·4928＋120·288＝646432。三政策各 1078、每批至多 64，得到 51 批、2090561088 MAC、1034880 次叶 exp、112585392 个原 metric scalar。独立复核快照 payload 56201664 B、显式数组复制 113094192 B、六次完整参数／buffer 身份 719184 B 与计划一致；这些不是机器全费用。

严格 14 成员解码器覆盖 at 的四维和单叶 344960 元素，未套用旧 2 MiB／rank≤3 门。每成员、三档累计、行切片、输入 hash 及结果序列化均有独立上限。源码 14 law＋4 layout 用例的手算预期相容，包括极小正概率、已用动作、非有限值、缺／长成员、第二行预算、未知 C ID、F-order、短 payload 与 dtype 拒绝。合成叶 exp 刻意不满足数学 exp 关系且仍不授予 physical acceptance，这与测试名称及范围一致。

## 执行与剩余范围

本审只做原文审阅、JSON／字节身份核对、精确文本补丁重构及固定费用整数核算。未执行候选 Python、import、AST、模型、AD、LP、H 或旧资格；未修改冻结文件、宿主、Git ref。18 例和三政策快照实际均仍未执行。本报告不保证计划时限内完成；未重新认证旧完整运行时、真实单路径节点／输出、数学 exp 误差、加载／sampler／decoder 全费用或实际输出。未发现确定缺陷，因此不附源码修复。
