# 组织观测合流：固定源码／结果与 Phase 接口静态审阅

固定提交：`1280afc35628e336d3e2e5347fb243460d31d6f6`，仓库 `TrillionniumFoundation/hepta-private-ci`。目标六文件逐字保留；为核对接口，只另读同提交 `phase_belief_cell.rs`。七份 Git blob 均与 API 一致，SHA256、长度和固定链接见 `CONFLUENCE_SOURCE_MANIFEST.json`。

本轮未导入或执行两份 Python 程序，未跑模型、Rust、HIA 或新资格门。下列结论来自源码、已保留 JSON 和代数／组合核对；不把历史结果改称本轮复现。JSON 没有执行环境或源码哈希回执，因此本轮能确认固定文件相互一致，不能额外认证运行环境。

## 1. 结论

声明的有限有理数合流例、反例及统计与保留结果一致，未发现推翻其显式假设内结论的漏洞。可作为 Phase forecast 子细胞**只读、受限重放视图**的数学规格；当前材料尚不是该生产接口或真实观测来源接线的资格。

两处措辞应更精确：独立审阅第70行的“Phase step要求dt≥1”须加“已有 previous 的后续事件”；实际首事件 `elapsed=0` 并锚定时间。144项是循环次数，其中第3、第4个因子行完全相同，归一化后仅两种 likelihood ratio，不是144个独立数值条件。

## 2. 源码和保留统计

| 项目 | 静态核对及边界 |
|---|---|
| 到达排列 | `6!/(2!2!)=180`；每条6前缀，合计1080；每条2次重复，合计360 no-op。四唯一事件的非空集合仅15种。 |
| 原时刻逆序 | 只有25条首见时刻不逆序：首符号为0，余序要求2先于3且至少一个1先于3，共30−5；故逆序180−25=155。 |
| oracle | 固定二元、终点3，共`2^4=16`条潜路径；不调用 materialize/advance，但与其共享 normalize 和可信常量。 |
| 最终 posterior | 发生时刻0后为(27/31,4/31)，时刻1合并两因子后为(224/267,43/267)，时刻2后为(313/577,264/577)，推进到3为保留的(1516/2885,1369/2885)。 |
| 分支／冲突 | 三分支6种排列；检查集合幂等。显式冲突案只改 occurred；dataclass整体比较覆盖字段不一致的逻辑，但不能声称每字段均已执行负控。 |
| 原反例 | 改名误差18/205；改发生时刻误差4/5；同端点两历史正确补入结果差24/125，均与源码/JSON一致。 |
| 有界因子 | 5×33=165网格检查；5个达界构造包含ratio=1平凡例。不是165个真实传感器资格。 |
| 异步包络 | 64个六位周期延迟模式×24事件=1536；q=1/2、R=1/8、S=1/4。首个历史窗仍含初始最大值1，故观测/界峰值1合理。β和q是声明输入。 |
| 独立投影 | 4×3×3×4=144；所有转移概率严格正、两旧状态倾斜异号，因此各当前边缘内都有抵消，144次严格收缩与JSON相容。因子数组含重复，见上文。 |

三个声明标志在两份JSON中均为false：`agentd_qualified`、`native_hia_executed`、`rsi_demonstrated`。独立JSON仍保留 `requires_theory_addendum` 的历史发现；固定主文已补假设7，并非当前仍缺该条。

## 3. 语义检查与实现缺口

`union_records` 对 origin→完整Event作一致性检查，重复保留原键，同键异内容拒绝；`materialize` 按 occurred 而非 arrival 重放，同刻按 origin 排序。`trajectory_oracle` 在原发生时刻给潜路径乘因子，方向与列随机转移一致。

相关sensor反例有效：可补成每态各自marginal=1/2的联合表；同态“++”为9/20或1/20，联合更新为(9/10,1/10)，乘marginal却为均匀，TV=2/5。不同来源键不证明噪声独立，两个 encoder 槽也不自动成为独立sensor。

动作／到达选择的两条 likelihood 反例均给TV=2/5。主文对固定动作字符串、非到达、生存及运输顺序的条件已有明确补充。代码只演示这些反例，没有实现这些机制的联合似然；依赖已记录共同历史、独立随机性的可忽略采样，与隐藏状态驱动到达必须分开准入。

三态 rank-deficient 转移例只排除“任意模型仅端点posterior足够”的一般断言；它不是实际四相过滤器的执行结果。即使四相精确转移可逆，也不能由当前p4补出未保存的中间因子、来源及动作选择历史。

原脚本明确是可信常量参考：没有通用 prior/transition 校验、可信来源认证、依赖组、采样机制、真实模型摘要绑定、watermark或撤销协议。`Event.model` 的固定字符串不是权重／运行身份认证；不能直接暴露为生产准入接口。这些是已声明范围外的实现缺口，不是反驳固定例的漏洞。

## 4. 对 forecast 子细胞只读重放的具体兼容合同

1. **依据与来源**：从原owner保留材料产生有界只读视图；保留原 `(stream,epoch,sequence)`、原发生微秒、sensor/原读数及内容摘要、依赖组和采样语义。consumer scope、child operation、input digest不得替代原观测身份。旧材料不能证明来源时返回 `RetainedNumericsOnly`，不补造键。
2. **共同过滤模型**：单独声明并核验 filter identity，包括rate/16发射F32 bits、latent顺序、clock epoch、初始先验/锚点、normalization、数值runtime及max_gap执行域。仅forecast horizon不同可共享过滤后验；完整numeric/model/config摘要仍不同，generation与宿主绑定仍须保留，不能为通过“同模型”门而抹掉horizon或盲信字符串。
3. **重放基点**：基点须有完整p4 bits、原时间及已消费来源集合／可验证覆盖承诺。新迟到因子若早于基点，需要更早有效checkpoint及原后缀；缺历史返回不足以精确重放。不能把已纳入基点的祖先因子再乘一遍。child genesis不是自动的全新均匀先验。
4. **时间和ABI**：初事件无previous时dt=0；后续必须`1≤dt≤max_gap`，检查u64差及forecast绝对时间溢出。同刻两个不同固定sensor可在一个tick组合；同sensor多读数、相关联合因子或更大组不在当前ABI内，应拒绝该重放范围，不能伪造1微秒间隔或新增观测绕过限制。
5. **矩阵和数值**：toy用列随机K左乘列向量；Phase约定是行概率推进，若导出row矩阵T须用`K[j,i]=T[i,j]`。同刻toy逐因子归一化，Rust先乘两因子后归一化，实数等价不代表F64逐bit等价。需固定规范分组／遍历及自己的数值验收，不能继承原toy、旧HIA或Rust测试数。
6. **选择与依赖**：只准入已证可忽略的选择机制与合法因子分解；未知依赖、信息性到达或未建模联合因子返回明确状态，不输出“exact Bayes”。same-origin重复去重；different-origin仍须通过依赖模型，不能由ID判断独立。
7. **输出与权限**：只输出绑定基点、集合版本、过滤身份和查询时间的派生诊断p4，再分别计算各child horizon的forecast。预测不是新观测，不进入证据并集；不写live checkpoint，不改journal/witness/cursor，不授予adoption。实际采取过的动作及其当时证据前缀不得被最终合流结果改写。

主文提出的有界history/watermark、原owner只读扫描、完整性失败fence仍是接线前提；本轮没有独立审计 `witnessed_history` 的生产实现或认证其64查询／1MiB门。未审未来forecast候选，也未读取或重复其他代理的native-TV实现。

建议下一切片仅建立上述 provenance/filter-identity/availability 只读投影与有限重放合同。已有材料支持这一步的设计，不支持声称组织已经实现精确全量合流、实际行动去重、异参filter分化或RSI。
