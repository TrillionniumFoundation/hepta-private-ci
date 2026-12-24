# 固定真实输入的 encoder.0 单层 Native 数值资格（v2 来源修订）
## 1. 范围与真实输入
本 v2 仅为来源接线的 SOURCE ONLY 修订，未执行资格、编译、Native、SMT或模型。v1 原实际资格在任何编译/case之前因 model_layout_source 失败，原件保持。原 lowering_refinement 要求不变，本程序当前不在其可证明子集内。本请求不 adopt、不发布生产slot、不改 installed/repaired tree 或 Final Native V3。
新入口只替换固定库 f0；f1–f14 后缀24393 B逐字保留，SHA a62fcd803b32b6ae67adc8d03b6655c14eec40a62995cc6924cad7bf18a1ddab。机械预览29964 B/cf68384259202610de61344d2d19ac146fa882b2c2e84b45f4cf2be132319a7f不是已经编译的artifact。
输入事前固定 seed7103、原顺序第0行，实际ID1059。来自既存data.npz的x.npy首行<f4，精确升<f8；未解码target.npy/label.npy，没有合成主输入。archive/member/512 B原行/1024 B升精度行及120888 B完整wire的SHA均在INPUT_BINDINGS。
wire前119864 B是原实际HIA96事务的完整模型父快照。历史 MODEL_INPUTS 的21角色布局仍逐字匹配，full_flat_parent_sha256=null 保持原意；生成身份改由固定实际 HIA96 RESULT、OUTPUT_MANIFEST、transaction/RESULT、MODEL_MAPPING、INITIAL_HEAD 五件交叉绑定。核实际 child0/完整EOF与收尾、13检查、完整父artifact清单、initial ready head、原checkpoint身份和21角色，再逐件核实际模型字节/shape/SHA。五件135545 B均经原Bytes登记并首末完整回读，不重做旧事务。encoder.0 bias=[6424,6680)，weight=[6680,39448)，其余模型角色一并绑定且不修改。
| ABI参数 | 固定含义 |
|---|---|
| readbuf | 恰120888 B，模型119864 B + 128个LE binary64输入字 |
| output mutbuf | 至少256 B；成功发布32字 |
| workspace mutbuf | 至少288 B：前32 B计数，后256 B暂存输出 |
| 外部借用 | 原三buffer ABI；原byte runner实际分配互不重叠私有缓冲区 |
旧计划的256 B workspace在本源明确增至288 B；新增32 B仅计已返回multiply/accumulation/bias-add和完成标志，不是硬件指令数。
## 2. 数值、有限性和输出发布
每j=0..31按k=0..127：acc=+0，p=RN-even(W[j,k]×x[k])，acc=RN-even(acc+p)；末尾再RN-even(acc+b[j])。无FMA、不改次序，不含tanh/后层，不宣称与Torch/BLAS逐字等价。
输入NaN/±Inf拒绝；有限输入overflow由原helper返回±Inf后，新入口立即拒绝。每个输入及每次返回中间结果都核finite。保留±0/subnormal：精确抵消为+0，两-0相加为-0，零乘法符号为异或。独立Fraction参照给出规则，未用HIA解释器作为oracle。
新入口错误：长度0xffffffff；output/workspace容量0xfffffffe；非finite输入0xfffffffb；非finite中间结果0xfffffffa。原24 B标量入口错误码和源字节不变，单独验证。
全部正常错误返回发生在output首次写入前；32行完成后才用既有buffer.copy_range发布256 B，再置完成标志1并返回256。这里是完整成功receipt下的事务式发布，不是跨256 B硬件原子性。trap/进程中止/无receipt为未完成，不能采用部分数据。
workspace偏移0/8/16记录三种已返回算术helper数，24为完成标志。长度/容量错误早于初始化，预填字不能解读成调用数。Native无返回的内部工作不能从缺日志推成0。
## 3. 固定28次有限验证
16个literal scalar边界：±0、偶/奇半ULP、次正规相加、正常边界、抵消、add/mul overflow、正负下溢、NaN/Inf输入拒绝。源码固定literal expected，再由独立exact-rational规则核对。
4个真实模型scalar固定为W[0,0]x[0]、W[0,64]x[64]、W[31,127]x[127]、b[0]+首乘积；不按结果挑坐标。
1个真实完整仿射逐字比较32输出。7个明确改字节反例为short input/output/workspace、首输入NaN、末权重NaN、末bias Inf、末乘积finite overflow。它们不是新增真实模型样本；全部拒绝都核完整output预填值及实际计数。
读取时核原encoder权重/bias绝对值≤65536、原x∈[0,1]。最后overflow反例只将x[127]变2和最后W变max-finite；前述宽界保证其他普通前缀不会更早overflow。不满足原字节宽界则在Native前失败，不换输入。
计划8242次exact reference操作；正常主行4096 registered Linear MAC+32 bias-add。4个到达长前缀的Native调用合计返回16383乘、16382累加、125 bias-add；这不代表整资格CPU费用。源码检查、helper内部循环、编译、IO、参考、实际CPU/wall/native耗时另列。
无随机case、重试、SGD、Torch/NumPy模型实例或CE评估。原库若有数值缺陷，本次会保留具体原始输出及差异。
## 4. 原执行链及缺失依赖
复用hepta-runtime 4e0225固定NativeBuild，standalone=None，仅产flat image。编译器固定Hepta d3e2c90173cf733e42b299d0c4274df4b593a12f、tree8d8b0fb8d015fb7edab302498bb9ed4c74ab6f49；不能把17a repaired树当该依赖。
原check_dependency逐字核实际Git blob/冷源闭包，执行前后复核；本包不写编译器树。fresh B0一次、B1/B2/B3三次、两个module编译，总计最多5次编译器Native调用，28次数值调用。
直接调用该编译器原tools.qualify_hia_selfhost.invoke及hia_selfhost_child.py；不重写Popen/loader/owner。每次20s wall/10s CPU/256MiB address/8MiB stack；原request/output/完整stdout/stderr/receipt原路径保留。
原workspace_header含0/8/16/24四计数，不声称保存完整workspace。NativeBuild的linker观测仅按其原receipt范围，不把它说成原始linker双流。
Root 已正常取得 exact d3e2 checkout；v1 的 DEPENDENCY_PLAN、UPSTREAM_BINDINGS 和空 selection 模板按原字节保留为当时来源计划，不再表示当前可用性。Root 将既有实际 RUNTIME_SELECTION.json 原字节绑定到本新根，并填请求的实际 Python/selection SHA；入口仍以原 runtime/book 门首末核依赖，不自行取仓或重建依赖。
## 5. 有界失败、完整记录和接受
H1020s/1GiB/CPU100；work900s，final1000s，stdout flush后再检查期限。原build/link/Git保留各自期限；所有新迭代检查截止时间。这些是失败界限，不是完成时长保证。
全run最终≤512文件/64MiB，包含RESULT和OUTPUT_MANIFEST；单件≤16MiB。新薄入口IO局部读128MiB/写8MiB，原builder/byte-runner IO另存原件，不假称已纳入此局部计数。
传输/Native不返回、来源变化、IO/额度/期限或参考错误即停止余项。已返回但数值不匹配保留负项并继续其余独立case。case finally保原异常并附证据保存错误；最终保存失败也向stderr保首错与收尾错。未完成保not_run，不换key重试。
成功需28项字值/拒绝/来源/计数全部匹配，源、模型、数据、工具首末同一，完整最终库存和期限成立，还需Root独立核实际H0、完整双EOF与持久终态。RESULT不能代替外层H；metadata前快照与最终stdout窗口不相加。
本轮明确 prior_165810_qualification_inherited=false。当前固定树缺少旧qualifier引用的完整驱动/记录，不能把旧165810 PASS作为本次先验。
有限数值PASS仍不完成原lowering_refinement、外部buffer机器证明、全域binary64正确性、Torch误差界、完整非线性encoder/模型、四模态或NDU收益。
