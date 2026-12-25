# B49 固定过滤教师：独立输入绑定静审

## 结论与范围

当前 `INPUT_INDEX_DRAFT.json` 的选择身份没有发现错误：教师是 **`filtered_direct_belief49`**，不是 raw `direct_belief49`，也不是旧 Q147 教师。已对原全局封存、两个输出 manifest、两个 CASE_INDEX、旧选择清单及已完成父 producer 的元数据作独立连接核对；177 个世界的四角色引用全部一致。

本审阅仅使用既有本地元数据与源码，没有打开清单中的 708 个科学载荷，没有导入目标模块，没有解压科学数组、遍历支持、计算 g 区间、运行模型、LP、DP 或 PMF。元数据计数和 SHA 比较不是新的科学结果。本结论不批准尚未完成的 precheck runner 执行。

审阅对象为准备源 `bfa60d7130c6ac9ce4abe62e36458698c2c47342bf00887edb944df701f2e852`（6,996 B）、输入清单 `a716601b8a2593d6bd30ee2550cb383fb84a61a0f1595568d1687ac18b37249c`（237,851 B），及当前草案协议 `870513d6a70f93372a3098ca1bf178bc3b4cffba8f89d53f29d1c33624e5e3a2`。原文件未修改。

## 已核实的身份链

### 1. 教师来自原过滤封存

本地既存 `saved_pmf_stop_loss_order_v1/complete_archive/metadata/original_global_seal.json` 完整原字为 770,070 B，SHA `92f51b7b1888865146c96423a0d4fa7b1405daf8a8132517736708bedc69efd2`，与新清单、原 filter manifest 和原 filter RESULT 的 seal 身份全部一致。

对每个 ordinal `i`，独立核对：

- 新清单、原 Q147 选择清单、原 seal 的 `ordinal/output_name/case_id/group/split/states` 六字段一致；filter CASE_INDEX 的相应五字段一致。
- 新教师路径恰为 `development_{i:03d}_filtered_direct_belief49_ACTIONS.u8`。
- `seal.cases[i].filtered.direct_belief49` 的 `name/bytes/sha256` 与原 manifest 和新 teacher 引用一致，长度等于该世界的状态数。
- 路径属于原 filter 输出目录；没有采用 `source_actions.direct_belief49` 的 raw 引用。

不能用“每个 raw/filtered SHA 必须不同”当选择门：某些世界的过滤动作本来就可能与 raw 或父动作相同。这里采用原 seal 的角色与名称绑定，不依赖其内容一定发生变化。

### 2. 四角色和完整状态轴

清单每世界仅含 `teacher/hidden48/own/parent_q6`。其中后三者逐项原样继承旧清单里的 reward 导出引用，并与原 reward manifest 相同；reward CASE_INDEX 第 i 项恰是同世界的 OWN 成员。原 seal 中 E6 父动作引用的身份也与 reward 的 `PARENT_ACTIONS.u8` manifest 项一致，检查这项只读了元数据，没有读取父动作载荷。

完整轴为 177 个唯一 case_id、76,984 状态、单世界最大 1,035；split 为 old=1、train=16、validation=16、iid=72、ood=72。四角色共 708 文件，声明字节 28,397,531 B。这些是既存元数据的基数核对，不是本次重新测得的支持状态数量。

准备源明确要求旧清单原角色是 `filtered_direct_q147`，随后重新从 B49 manifest 项选择教师；它并没有把旧 Q147 教师带入新四角色。旧清单中的参数、reference、parent_actions 载荷、求解矩阵和结果也没有被加入新载荷域。

### 3. H/Q 与 Own 的来源关系

原 reward 导出源码逐状态连接同一 world、原 forward50、hidden48 和父动作：H48 原压缩字节直接复制，PARENT_Q6 从该行 forward50 的前六个 F64 字提取；Own 文件同时写入该 case 的轴、masks、root、feature_ref、parent_score_ref 和原 input_roles。它不是重新构造隐藏层。

Own 是同一已绑定世界轴上的解析图导出，**不是神经头 producer 的输出**。原 export 校验完整状态/mask/DAG 行，并保存规范化 own 边；此处只复核它的来源，不重新计算规范化概率或 Bellman 值。

已完成的父 producer RESULT（7,326 B，SHA `f4752d6b576c490cbd01701fbcd1710ce62943e429c4291cfa46c9af31ec1a65`）引用同一 reward manifest、CASE_INDEX 和 RESULT，原输入选择摘要也与 reward export 一致。它记录原 76,984 个父头调用、461,904 个 Q 字及 76,984 个父动作全部相等。其完整 source/AST 保持字段和前后 profile manifest 身份一致；profile SHA 为 `184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8`。

本次沿用的是该事件的**父重放资格**，不沿用它的极小 Q147 候选或改进主张。保存的 H/Q 来源成立，也不能仅凭 profile 身份推出所有缓冲区对齐、未来 producer 或任意 F64 执行路径都具有逐字相同行为。

原 filter / reward export / parent producer 的本地 H 终态和完整日志记录分别绑定 `1a29d46afea-d253-976e`、`1a29c7e04a3-d253-863b`、`1a29d349b3b-d253-95bd`：均为 durable success/exit0，完整日志的 offset、eof、长度、同步、未截断字段一致。本审阅没有重新查询 H 或重派任何旧事件。

## 最小实施要求与当前遗漏

当前准备稿已经明确列出“完整 reader/runner 和原终态绑定待完成”，因此下面是执行前必须落在新代码里的门，不是已证实的输入错误。

1. **不要以教师文件名或 digest 清单替代 seal 的角色连接。**在任何载荷开放前，完整读回固定 770,070 B 原 seal；核 schema/event、完整 177 轴、pre-evaluation 封存字段、filter RESULT→seal→manifest，并逐件比较 `filtered.direct_belief49`。本审阅已经对现有元数据做过该连接，新 runner 仍须自己拒绝不匹配。

2. **补齐 reward CASE_INDEX/RESULT 和 producer 的实际入口。**准备源目前只读了四份元数据，未自己读 reward CASE_INDEX、完整 seal 或三组 durable 回执。最终协议须固定并验证这些源；不能仅复制旧清单中的 `original_producer_result/profile` 两个摘要便声称已检查原运行。可复用旧 `teacher_inputs.bind`、`predecessor_checks` 的连接规则，但必须改成 B49 四角色，不把 Q147 common/reference/parent-actions 载荷加入本事件。

3. **冻结不依赖可变旧清单。**准备源读取旧 `SELECTED_INPUTS_DRAFT.json` 时未传 expected pin，只把实际摘要写入新清单。现有文件已独立核到旧协议的 `d95fdaad…b093`，没有观察到漂移。若今后需要重建准备器，应显式固定这个旧输入；实际 precheck 则可直接以已冻结的新清单和原 filter/reward 元数据连接，不必继续依赖 Q147 求解目录。

4. **字节与状态语义须在新载荷读取后检查，不能由本次静审代替。**对每个 OWN 核六字段轴、schema、root=0、feature_ref/parent_score_ref；H48 与 Q6 解压长度分别必须为 `states×48×8`、`states×6×8`。教师长度、合法 action、完整 masks/edge 行以及 F64 有限性须严格检查。对全状态做身份/结构核验与只对教师正支持施加 g 约束是两件不同的事。无需为此新增原 forward50、PMF、independent law 或模型读取。

5. **读域和限长是新 runner 的责任。**当前 preparation 的 `Path.read_bytes()` 在完整读取之后才检查 2 MiB，不是写前或读前硬帽；本次都是固定小元数据，未观察到越界。最终闭域 reader 应在读取前验证固定身份/extent并限长，拒绝重复 JSON 键、路径别名和多余角色。保持只登记 708 个载荷，不因 metadata 中存在其他 arm 引用就开放它们。

精确读取保存 F64 字并转为 dyadic 本身不需要重放原 BLAS；原 profile 在这里是历史来源身份。若后续构造 B49 权重，则仍需另行审阅实际 producer 的赢家门，不能把本预检当作模型能力或权重可实现性验证。

## 独立元数据检查记录

`METADATA_BINDING_RESULT.json` 保存 13 份元数据输入的完整 SHA/长度和 177 项逐 case 布尔连接结果；所有连接通过，实际载荷读取数为 0。文件为 91,025 B，SHA `f305e4c4abe89a008add31d075294ec590e3cc9d3ff3675824daa6bf3cdbff2d`。相关源和 H 回执的审阅身份另存 `REVIEW_INPUT_PINS.json`。

当前结论限输入清单的身份正确及下一步 reader 所需门。没有计算实际支持、g 区间、同 H 交集或任何新质量指标。
