# 四模态前沿第二保存读者：五文件独立源码同行审阅

## 结论与责任边界

**结论：对本报告固定的最终五文件，未发现声明范围内尚未修复的确定数学或标量 ABI 阻断；可有条件进入完整外层的审查，不能据此签署实际运行准入。** 初始读本存在两个确定问题，均保留原字、反例和修订差分：选集报告仅比较序号与 CAS 键，未比较完整 entry 与压缩成员 pin；JSON 的 `parse_constant` 未覆盖有限语法中的指数溢出。root 的后继修订已从源级关闭这两项。本报告没有覆盖后续编写的归档、normal、资源控制或前序准入外层。

第二实现作者为 **root**。本报告审阅者为 **ndu_theory_resume，同时也是第一 frontier consumer 的作者**。第二实现未导入第一实现的 bound、geometry、risk 或 decoder；本次作者身份如实披露，不能把本报告包装成两个部署实际均已通过。本次仅阅读源码、保存字节、计算元数据 SHA、进行 AST 解析及纸面代数；没有导入或调用五文件中的任何函数，没有运行测试、第一或第二读者、原 producer、模型、codec、native、目标评分或 H 工具，也没有更新 Git refs。

root 报告的六个本地合成回归用例通过是作者侧信息。本审阅只完整阅读最终测试源码，未重跑、未独立读取其执行封套，因而不把它计入本次 actual。未来 9e producer、其完整保存读者、7727 第一前沿 consumer 和第二保存读者的本报告 actual 槽均为 `null`。

## 1. 精确读集与保全

来源根：`/workspace/library-files/hepta_private_ci_29c21622_work/ndu_root/four_modal_second_reader_v1`。

| 文件 | 初始 bytes / SHA256 | 最终 bytes / SHA256 |
|---|---|---|
| exact_relations.py | 10736 / `66667503df92370e1cd952db9f146766fd0add28b12f0de48060d89ebcb74891` | 10941 / `afc84582911010e644bb0526c44cb66d48e5e20b46f71d8d08387d618af336d5` |
| bound_audit.py | 20316 / `4d927f85b2dbb3e22fc9f57f243b9886c8f1a7fbf5a31b1e1a78b5a4ca6bb28f` | 原字不变 |
| selected_originals.py | 14316 / `c9f3ec351c3225bae1500d0a054f1d95cb3a4494517bffc46ade258f7ea52db6` | 14386 / `2de1a7b5384ce118e5d2a68318a333dffdeddb2dab71fb9bc2f9246fcde63deb` |
| original_joins.py | 15157 / `630c5d91ee9d27276c3adc7d983932288e5e00da59bfd0235da09c610c34289f` | 17345 / `1588d8a199ce165222d06be802a67080e3f0487c36fe9ce081f39fb74d18fbe6` |
| test_exact_relations.py | 4634 / `9db9fc009d98e9c46e61c441c03c7aa0fa9374b6014b648b73af5b6f29045425` | 7265 / `7c2429fff15988fc027ed7c4014830ee31c113df0608e3d7b462db9f65ec764b` |

初始五份在 `originals/`；最终五份在 `corrected_originals/`；完整差分在 `INITIAL_TO_CORRECTED_EXACT.patch`。两个 READSET 保存原路径、全文长度、SHA 和读取前后文件 token。它们不覆盖或重写 root 的源文件。

另保全 22 份依赖读本，逐件身份与阅读范围在 `SUPPORT_READSET.json`：9e 的九份 producer 模块、完整 `saved/jwr_value.py` 与 MF；7727 的四个相关模块、原 `inert/saved_graph.py` 与 MF；原 58b6 的五份生成/费用/记录器源码。原 inert decoder 只阅读前 180 行和标量/限额相关定位，保全全文不等于宣称全文阅读。其余支持正文按 READSET 标示完整阅读；MF 用于来源对应而非科学计算。

固定父资源后继 MF 为 `9e731129c35b742e47ba71fda401d5ec81ca6f5f69192d2525d32bf5d42a806b`；第一 consumer MF 为 `7727c856953f5a59d6a3a3675a2589bf319578eb8abfbbbeec7754c8cf0b615d`。原 58b6 五文件取自既有本地 ZIP：`runtime_hia/legacy_source_three_zip_donors_v1/ITERATIVE_J_DATA_SOURCE_ORIGINALS.original.zip`，5062445 B，SHA `bba10e4a163ab7248b3634fe4a4748cf2d302a3559224436a481415061e3d7d5`；成员前缀为 `dependencies/accepted_parent/dependencies/same_point/`，逐件与 9e 的完整 LEGACY_SOURCE_LOCK 对应。未新取远端来源。

## 2. 两项确定问题及关闭证据

### F1：原选集报告的完整 pin 与 entry 未连接

初始 `original_joins.audit_extraction` 只比较 `selected_records[*].entry.sequence` 与已消费序号，以及 `copied_CAS_members` 的键集合。保持这些序号与键不变，修改报告中的 entry 的 `bytes`、`sha256`、`name`、`label` 或 `phase`，或者修改 CAS 字典的 pin 值，不影响这两条检查。因此该初始版本不能宣称选集报告的完整元数据已连接。

这不是“模型数学随意被替换”的断言：解码器另有原 INDEX、entry 和实际 CAS 字节核验，数学输入本身有独立约束。问题在于报告完整性和所声明的来源闭合比实际检查强。完整 ZIP 的一个 SHA 也不能代替该语义连接。

最终修订包含三条必要接线：

1. `OriginalGraphs.__init__` 以完整 `INDEX.original.json` 原字计算并保存 `index_pin`。
2. 新 `audit_selected_report` 限定 schema 和完整字段集合；逐条比较原完整 entry，而非只比较 sequence；比较报告的 INDEX pin 和强制父读者/零科学/零 live constructor 的精确类型声明。
3. 所有已消费 CAS 成员的期望 pin 来自 `originals.archive.read_pins[name]`，逐项与报告的压缩成员 pin 比较，不信任同一报告自给的值。选集长度、完整字典和键集合相等也排除多项、遗漏和顺序替换。

`identical` 经过 `plain` 的严格类型正规化再以 JSON 比较：整数、布尔和浮点词不相同。因而 `1`→`True` 或 `bytes`→浮点数也不会在新连接中凭 Python 的数值相等混过。实际读取 pin 的产生与不可覆盖性仍是**外层 Archive 对象的明确输入合同**；本五文件只消费该接口，不证明其尚未审阅的实现。

**源级关闭：成立。** `typed_validation`、`dense_expansion` 的父统计内容和 `embedded_original_ACKs_checked` 数值没有被同一算法逐个重算；后者只检查是非负精确整数。最终返回明确写 `parent_typed_validation_summary_counts_recomputed_here=False`，不再借完整字段存在声称统计已重算。独立解码、ACK、数学关系本身仍执行其自己的检查。外层必须绑定这些父记录的完整原字。

### F2：JSON 指数溢出的非有限值

初始 `canonical_json` 使用 `parse_constant=bad`。它覆盖非标准字面量 `NaN`、`Infinity`，不覆盖标准 JSON 数词 `1e999` 经默认浮点转换产生的无穷值。纸面反例为 `{"x":1e999}` 或嵌套列表中的同值；这是 Python JSON 转换接口的区别，不是本次调用解析器得到的实测。

最终 `parse_float=finite_float` 先转换，再以 `math.isfinite` 明确拒绝非有限结果；保留 Python 整数解析，不把 u64 经过浮点或 JavaScript。常量拒绝与重复键拒绝保持。合法极小有限浮点仍可作为有限词解析，但后续精确有理金额/概率接口仅接规范 `n/d`，不把普通浮点当有理数。

**源级关闭：成立。** 最终测试源码加入正负溢出、嵌套溢出和有限小数例，并加入 F1 的保序/保键篡改例。测试源码的存在不等于本报告执行了它。

## 3. 数学核：区间、两个风险层与固定费用

### 3.1 精确数词与独立平方验收

`decimal` 拒绝前导零、`-0`、非 ASCII 数字及超限长串；分块九位读取而非依赖全长 `int` 转换。`number` 要求正分母、约分及固定 bit 上限，拒绝 float/bool 代替精确分数。区间要求下界不大于上界；与证明盒的交集为空直接拒绝，绝不交换端点或静默扩盒。

第二实现以原始二阶矩

\[
\mu=\sum_i p_i v_i,\qquad \operatorname{Var}=\sum_i p_i v_i^2-\mu^2
\]

重算保存关系，与第一实现的中心平方求和不同。概率严格正且归一；值在共同现金盒 \(K=[-1/16,1]\)。它验证保存平方根端点的平方不等式，不寻找新根：

\[
S_-^2\le 1+\operatorname{Var}/h\le S_+^2,
\quad S_\pm\ge1.
\]

新前沿 96-bit 记录须为精确根，或严格夹住根的相邻 dyadic 格点；原 producer 的 72-bit 记录只要求原合同允许的有向包络与宽度，不冒称重算原 root finder 的每一步。原字来源由 parent/outer 另行固定。这一差别是明确的验收域，不是把新 96-bit 格点强加给历史输出。

两层不能混用：flow 是 16 原子、\(h=1/4,\beta=1/2\)；initial 是两个请求权重、\(h_0=1/2,\beta_0=1/4\)。风险值为

\[
G=\mu+h\beta(1-S),\quad
[G_-,G_+]=[\mu+h\beta(1-S_+),\mu+h\beta(1-S_-)].
\]

区间裁到 min/max child 或现金盒的依据是盒内保序、现金可加和常量保持；不是假定平方根风险在任意实向量上都保序。盒宽 \(17/16\) 在两层满足所用条件。每个新平方记录的标签、序号、一用性与全部消费均受检查，拒绝复用别的节点或风险层的一个“正确根”。

### 3.2 费用与 cash 不是同一对象重复扣除

精确费用源包括 emit、refine、root、flow、entry、reset、decision；其中 \(P=1/2000\)、flow=refine+4P，金额须来自原 F64 词精确提升后的原记录。原 record 经独立来源连接后再用于几何；不从文稿小数近似重新造值。

非终端节点的效用顺序是：先计算各动作 Q，按固定顺序 Stop→Flow→Reset 的 lower-greedy 规则选自身 policy，再减 decision P。Flow 为

\[
Q_f=\tfrac45\{G(F_1,\ldots,F_{16})-c_f\}-P\,1_{\neg entry\_paid};
\]

Reset 为 \(Q_r=F_r-P\)，不乘 \(4/5\)；Stop 为实际 hard joint 减 emit。根公共费用在 row 层减一次，initial 层不再重扣。预算现金用未经效用折扣的实际路径金额递推；现金不是另一个要从效用中再次减去的项。第二实现重现 parent 每次 72-bit 向外取整及裁盒顺序。

## 4. 83 子图、818 完整树和包络

### 4.1 几何独立重建

`geometry` 直接从 cash、剩余两次 flow、一次 reset、entry 标记及历史重建有限树。满合法现金的完整树为 818 节点、50 flow、17 reset；稀疏 83 节点、5 flow、2 reset。完整树包含 273 节点的 root-reset 子树，不能把第一层 root reset 跟随稀疏 mask 一起删掉。终端剩余 flow 为零时无 decision、无 reset。

闭式计数可纸面分解为

\[
818=1+16(1+16+1+16)+(1+16+16^2),
\quad83=1+14+2(1+16+1+16).
\]

若现金不足，几何依法减少动作并保留可支付 Stop；818 是上界而非不顾 cash 强塞的固定节点数。两树必须由同一原费表重建；summary 中 key/history/t/k/cash/entry/ticks/前驱及完整 children 逐项连接，不能只比较节点数量。

### 4.2 可达 own lower 与矩形 full upper

已生成节点使用该 W、row、head、请求与原 hard 表；未生成 hard quality 仅取 \([0,1]\)。已知原 law 用同一保存 p 和 96-bit 上下风险值；未知 law 只用常量保持及保序给出 min-child-lower/max-child-upper，不偷取邻居节点的 p，也不假装在缺失物理分支已有条件概率。

每个完整合法动作都计算上下 Q，再分别取动作 lower 的 max 与 upper 的 max。这里 upper 属于允许逐状态动作选择的完整矩形策略类；不是共享 actor 已实现值。由原现金推导的区间 \([-cash,1]\) 和共同 K 交空即拒绝。Reset 与 flow 两条路径都保持完整 own continuation 关系。

原保存的 own-policy upper 从不当作 83-optimal upper；实现明确把未知的 `restricted_optimal_upper` 保持空。原 own lower 可作为允许该有限离线表、且容许未访问状态 Stop 扩展的矩形全类可行 lower。它不是没有可实现性证据的 shared-actor lower，后者和相应 regret 槽保持 `null`。

设完整值区间为 \([L_f,U_f]\)，原自身 policy 区间为 \([L_\pi,U_\pi]\)。条件改进余量区间

\[
[\max(0,L_f-U_\pi),\ U_f-L_\pi]
\]

方向正确。对 83-optimal 到 full-optimal 的差只能安全给 \([0,U_f-L_\pi]\)，不能把 own upper 填进去制造更小差。超过预定 \(1/1000\) 则 `BUDGET_HOLD`，不因完整遍历了一个未知分支几何就声称求出了其真实物理最优值。

### 4.3 两个 Lipschitz 权重常数与扩展优先级

flow 盒内梯度比例上界为 \(49/32\)，initial 为 \(81/64\)。第二实现分别使用，不把初始层常数移到 16 原子 flow。已知 p 的 flow 宽度可取

\[
\min\{\max_i w_i,\ (49/32)\sum_i p_i w_i\}
\]

再计入保存平方端点的有向舍入宽度，并乘 \(4/5\)。Reset 宽度直接传递。未知 law 不使用这条已知 p 的加权界。initial 单列自己的 \(81/64\) 与两请求权重。

前沿为首次未知节点组成的反链，按完整遗漏动作分组，组内未知子孙与其他组不重叠；root reset 保留。优先分数以原已观察前缀的风险敏感权重、折扣、遗漏动作宽度和确定的 work proxy 排序。`1+324*flows+resets` 是扩展规划量，不是已发生 wall time、worker 或目标调用的实测值。该排序没有发起任何扩展，也不能作为忽略其他分支的证明；预算耗尽保持 HOLD。

## 5. 原 scalar/tuple ABI：为什么 1040 上限不要求 numpy 解码

`OriginalGraphs` 只接受七类完整保存图；拒绝 ndarray、numpy scalar、活类等是有意的 inert 域。本次没有未来实际保存图可抽样，兼容性结论来自对**固定来源构造器的完整静态追踪**，依赖完整 parent reader 后续实际准入，不能泛化为“所有项目 typed 图都是标量”。

| 允许标签 | 原构造内容与类型闭包 | 实际物理对象所在位置 |
|---|---|---|
| jw.complete_generation_row_index | current summary、标识、history/cash/count、ledger 页描述与 ACK | 完整 current/state/cache/raw 在其他图；summary 不嵌入它们 |
| jw.original_and_new_fee_contract | `gc_budget`/`mm4_fees` 的 Fraction、整数、字符串、dict/tuple/flags | 不嵌入价格求值器或 numpy 数组 |
| jw.bound_hard_return | 四个 Fraction hard quality、Fraction joint、原 Recorder row 与 ACK、目标 digest | Recorder row 保存 request/return ACK，不把原 args/return 数组内嵌 |
| jw.complete_node_value | 子值 ACK、风险有理词、区间、Q、动作、cash/fuel/flags | 不嵌入物理状态、head 或反向种子 ndarray |
| jw.complete_row_value | root ACK、原费用、policy 字符串表、区间与 owner | 不内嵌全部 forward 图 |
| jw.actual_initial_law | 原 F64 原词的 hex、精确有理 law、schema/flags | 编码数组另存，需 parent 完整桥接 |
| jw.complete_initial_value | row values、initial law/风险区间、ACK、owner | 不内嵌 W 或 embedding ndarray |

原 `natural400_media.exact_reward` 的返回确为 tuple Fraction 与普通元数据；`natural400_kernel.source_id` 是字符串身份。原 `PrimitiveRecorder` header/page row 不把被调用函数的数组参数内嵌到这些索引记录。`jw_ledger.keep`、`jw_current.summary`、`jw_codec`、`jw_value` 和 `jw_law_risk` 均与此闭包吻合。

对一个 endpoint，七类最大记录数为

\[
2\text{ generation}+2\text{ fees}+166\text{ hard}+166\text{ node value}
+2\text{ row value}+1\text{ initial law}+1\text{ initial value}=340.
\]

current 加最多两 trial 得 **1020**；1040 是预留上限，不是未来已读的实测图数。该静态计算同样不把 full818 假装成已生成83。

解码器完整核 entry 原字、压缩/解压 CAS SHA、EOF、node stream、节点全集、cycle/未使用引用、所有嵌入 ACK 的严格前序与 owner/phase/label。Fraction 类型、F64 原词及 signed zero 保留；u64 由 Python 整数承接，不经 JS number。tuple/list 在需要原类型的检查处仍保持原类型，在 JSON 对照 `plain` 中统一只是序列表示；不是恢复任意对象。

1040 图、每图 8 parts/2MiB node lines、262144 nodes、16MiB 单 CAS、32MiB raw cache 等是本核局部界。整个输入的解压预算、byte-pool 总内存、递归别名造成的展平工作和 absolute deadline，不能由“raw cache 32MiB”单独保证。实际来源闭包无数组/大 byte pool 仍不免除外层资源与失败保全。此处不把尚未审阅的 outer 记为通过。

## 6. 哪些原关系是重查，哪些仍由完整 parent 负责

本核重查：实际 endpoint 集、两个 row、同请求与 fixed head、各 W owner、原83所有 history/cash/children/前驱、四 H 到 joint 的精确 \((mean+min)/2\)、目标 digest、所有 child/hard/row/initial ACK、原自身 policy 下的每个72-bit Q 与选择顺序、初始权重域及 initial U；再将它们逐项连到第一提取表和 parent saved RESULT。

两条最重要的物理来源桥没有在本 scalar 核中重新实现：

* flow p 到同节点实际 kernel/physics signals 的桥，由原 `saved/jwr_value.endpoint` 使用完整 `R.joint(signal['law'])` 及原 signal ACK 证明；本核只检查从该原记录取得的 p 和正确前序 law ACK。
* initial \(\nu\) 到原同 W 的两个 embedding F64 词的桥，由原 parent 的 `R.initial` 及完整数组来源承担；本核重查原 law、对应 row/initial 风险与保存 RESULT，不重新计算 encoder。

因此不能用本核输出的 `original_joins_passed=True` 替代完整 parent consumer actual。它是已固定输入前提下的一个逻辑关系结果，不是自给身份的准入令牌。第二 reader 必须先由外层证明以下来源闭包：

1. 精确 9e 源身份、原 producer 完整 successful normal/exit/日志/原归档、固定源前后；不得接受旧 failed f4 前缀或任意“兼容” MF。
2. 9e 完整独立 parent reader 的实际成功、完整输出及 root admission，不把 source-only peer 当 actual。
3. 精确 7727 的实际 INPUT/ROOT review、完整源/normal/进程/receipt/输出归档和原 parent 身份；不得用调用方自由填写的 passed 位代替。
4. 被消费 subset 的 INDEX、entry 和 compressed CAS 与原 producer 完整成员清单及实际成员原字相连；不得只相信 subset 自己的 pin 表。
5. `Archive.read_pins` 来自完整实际读回字节，覆盖每个被读取的压缩成员；所有 pin/name/type/路径安全、压缩界、CRC/EOF、无重复成员及原件顺序由外层独立验证。
6. 当前第二 reader 的源前后、准确 normal、一次运行、失败前缀、资源终态及完整输出独立准入。只有五函数的自述或 relation count 不构成这些事实。

这些是明确输入和执行合同，不是要求扩大为再实现全物理 producer。外层作者 repo_audit 已表示将连接 compressed member pins，但本报告没有审阅其尚未交付的外层代码。

## 7. 边界与有针对性的拒绝设计

`REFUSAL_CASES.paper.json` 保存纸面反例和应拒绝关系；没有通过构造不存在的未来 producer 数据来宣称实际测试。两个已关闭问题保留在其中，便于后续对最终 outer 做真实有限保存关系回归。

其他重要拒绝情形包括：删去完整树 root reset；把 flow 与 initial h/beta 混用；将 unknown flow 的 p 换成别处 p；以 own-policy upper 冒充最优上界；cash 交空后交换上下端点；跨 W/row/head 借用 child ACK；在 actor 实现性为空时填 shared-actor lower；用完整 selected_report 的 SHA 替代 entry/CAS 的语义连接；把原72风险允许区间扩大为未声明的任意方差范围。

部分非关键报告计数仍用 Python 数值相等检查，对 `1` 与 `1.0`/`True` 的类型硬化应在外层严格 JSON schema 中统一。现有 exact-rational 数学 operands、原 seq/id 的关键读取、修订后的完整 entry/CAS 连接和几何字段已有更严格路径；本次没有据此发现可改变受审数学结论的确定反例，因此不将其升级为未关闭科学阻断。

测试源码的五个原用例加新增选集篡改例，覆盖完美风险根、已保存 irrational 根端点、两个风险层/归一化、闭式几何/cash、JSON/u64 和选集 pin。它们不覆盖未来整档、真实 typed 图或 runtime 生命周期。测试临时使 `math.isqrt` 抛错，能约束测试范围内的根求值调用；源码审阅也未发现本核 root finder，但不能用该测试声称模型从未被外层调用。

## 8. 对研究结论的限制

这是一项**同一已保存 W 的有限图上界检查**。它不求新 W、不训练 actor、不执行动态 allocation，不把固定 quarter 四模态份额说成连续 Merton 优化。当前 shared projection 的反向路径仍在 hard/policy frozen 条件下，不是不可微 hard codec 或全 foundation tower 的梯度。本核也不把两个请求的可训练参考权重等同固定外部任务测度或真实部署 encoder law。

合法结论只可能是：在已准入真实83图、已证明现金/效用盒、原 law/目标/费用/initial 权重和矩形可行类前提下，保存的上下界与 full818 乐观包络相符；足够小的 gap 可关闭这个固定 W、有限图的阈值问题，否则应保留 BUDGET_HOLD。当前报告只关闭源码中的确定问题，**不预填任何该数学实验的成功、最优值或部署可行性**。

## 9. 交付状态

本包包含初始/最终五读本、完整差分、22份支持原文及读集、纸面拒绝设计和本报告。源元数据与 AST 可核；项目函数/模型/H/native/科学执行均为零。root 五源的两个修订已源级核对；原 source/actual 不回写。待 root 和外层作者完成完整程序的独立准入后，才可考虑真正保存读回运行。最终 root approval 与所有实际身份保持空值。
