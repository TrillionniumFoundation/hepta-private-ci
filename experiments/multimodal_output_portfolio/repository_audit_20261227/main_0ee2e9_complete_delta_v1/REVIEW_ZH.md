# 固定 main 0ee2e9：未覆盖增量独立审阅

## 结论与身份

已关闭 `beab161a409ec0c621d016065c632a7af905cae3` 到 `0ee2e903989acacb471fdb183b163f6d6208fd88` 的 **42提交、256新增路径**覆盖缺口。固定头树为 `676c713ae14facacf6a364e2d0ad8cfb23341744`，基线树为 `68451fcd6a311fed474b059566fb7e74953cff9e`。不声称报告写成时远端分支仍未前移。

177份正文逐路径、Git blob、SHA256、长度核同此前两份独审；另读79份完整正文、3,189,554字节，25份Python/历史Python只做AST。无候选导入、单元测试、编译、ELF加载、模型、ODE/Core/量化器重算、目标/H调用或Git写入。库存的全部记录已解析核结构，不能将条目指向的其他仓库和分支算作本轮全文语义审阅。

新增能力是**受限Q24标量native子算子和两状态仿射递推**。保存证据支持该有限范围，尚不能替换当前四模态F64、400状态、C0/VJP、owner准入或生成评分链。256路径都在research/tools，没有生产Rust、CPU28/N7冻结源变动。

最终只读校验 **10,103项通过**：原件身份、保存返回、普通有理关系和计数，不是新增实验。三次本地读回器元数据错误及其原失败均保留，见末节；原科学数据、运行状态和阈值未变。

## 一、完整覆盖的准确口径

`runtime_hia_latest_hia_main_f62e010_v1`原67正文加`runtime_hia_main_0b508_remaining_v1`原118正文，共185；其中6份Rust依赖不在本次增量，ARCHITECTURE与README两文已变化，本轮重新读，因此同字继承177份。

本轮79份包括foundation table/compact/editor/model/benchmark/资格源码和全部相关测试、两套native Core/封装/ELF、两版历史资格源、完整工作负载和返回、正常进程记录、HIA discovery/build/proof/evaluation、研究文稿及库存。READ_LIST逐件区分全文源码/文稿语义阅读、保存数值关系和库存结构阅读；COMPLETE_DELTA_COVERAGE列全部256路径。

旧三状态隐式/RK4、phase native、budget、稀疏残差、dense event stem等沿用此前限定审阅，未重做资格。它们不自动证明全NDU收缩、学习收益或生产采用。两份inventory的2021路径、381refs、8跨仓heads、22有界查询、20来源引用只按元数据核验，不追认所有引用正文已读。

## 二、两状态Q24 native的数学、调用和实际证据

入口`tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py`及同目录Core/profile/workload已全文读。Q=2^24，两个函数使用同一旧b/a做仿射更新，后一个不是消费已更新的新b。包装器在FFI前拒绝bool、非整数、状态越界和系数域失败；原整数行和门保留`db+g<=floor((122/125)Q)`、`da<=floor((122/125)Q)`及含常量项的单位盒门。系数向下取整，不clamp或投影。

初次Torch float32比较出现`da+ra-1=2^-25`，原ValueError完整保留。后续显式系数准备层float32预算2^-23，float64仍0，整数门未放宽。原实系数一步误差≤3.5/Q、收缩≤122/125，统一界`3.5/(Q*(1-122/125))`约8.692344029744458e-6；此界不包括外部矩阵/归一化/指数/通道/gate/head的完整浮点误差，也不自动适用负风险C0。

ELF13800字节，SHA `2f2ee4cbc8bb4f4cd9b1c4589057ca07f61b5c16e79a02ab7efc84ddd642e028`；本轮仅base64/整SHA/ELF头核验。Core原JSON SHA `07daac375ee9eb88502d45febe2612028bf8eced53cd5cf9b64edc494f7213e9`与canonical Core SHA `03bdddf15090268f1a4893aa629d7e149e641a448857cc8eecdde9c9785d8410`分别绑定。

保存证据完整核对：

- 服务268case，256返回/12trap。每项参数、函数、序号、期望与baseline/candidate native、baseline/candidate VM四方一致。两侧12trap均-6/SIGABRT且确认终止；正常批次和完整reference process report也与逐项记录一致。VM零资源ledger不等同native全域资源证明。
- 12条×512步=6144步保存轨迹。Q24整数除Q后与保存F64做exact Fraction差，最大值为`6027378301/4503599627370496`和`2869959015/2251799813685248`，显示约1.3383468335792514e-6、1.274517831273414e-6。保存F64与保存RK4最大差`118111/4503599627370496`约2.6225910332300373e-11，与原汇总一致，未重新求解一步。
- 12852调用分账为`2*6144+2*128+2*(77+77)`。Torch两dtype各77点只留汇总；6144步独立整数reference序列没有另存。本轮不宣称自己重算或完整读到这些未单独保存的返回。
- 最终资格normal `1a2b8b4dabc-49c7-83d`成功0、完整持久2796/110；pre-explicit `1a2b8a2aca8-49c7-69e`成功0、2423/110。**110字节是实际外部ROCm/libnuma警告**，内部redirect两日志0字节不能代替外部stderr。
- gate normal `1a2b8b4e010-49c7-83f`成功0、4517/0；两个被测子进程预期exit1：-O在创建输出前拒绝，已有输出拒绝且bytes/SHA/mtime不变。

### 后续执行合同的实质缺口

native_renewal.py的197–208行先取得native返回、比较整数/范围，再append内存trace；266–272行在所有轨迹、服务序列和Torch比较完成后才落TRAJECTORIES/QUALIFICATION。162–178行异常处理保存traceback，但不保存全部已返回native prefix。**现有成功结果仍有效；未来接入本团队逐返回先持久化合同需新版本修正**，不能把此PASS追认为已经具备完整失败前沿保全。

## 三、lerp与HIA证据适用范围

`hia_field_operator.py`仅做归一化Q24 lerp。ELF13712B/SHA `1e2641a032a2dab4b0ddd262bcbce80ff1c9c512a15b4213c423792538a12536`。表257×65×2u32=133640B，每次两字段查询6个lerp。保存资格1000随机+4接触查询=6024native calls；有限样本Call/Risk最大误差约0.00011145600915041243与0.0000245515775828542，不是统一插值误差证明或完整phase native化。

服务196case含189返回/7trap，全部四方保存状态/值、正常批次和SIGABRT已核。本地NATIVE_MEASUREMENTS明确是projection：完整native_runs、逐case observations及header在内，冗余reference_runs仍仅在远端。原artifact SHA `68fb345084a21580bd3ca00506b999e0ec24990fc43675617653095801d38253`，本地projection SHA `024ad441e9b8829e971335c7453cf66de3fea172f6fcef7d602bab74d8af0020`，不是同一文件。

两套HIA全文证据只证Core admission及同实现re-emission/encoding check；没有独立ISA/native refinement、whole-language soundness、生产adopted或执行授权。直接机器码仍依赖已识别linker/libc/loader/FFI，不是自举证明。

两套evaluate的baseline/candidate是**同一ELF**，metric=artifact_bytes、outcome=unchanged、net_optimization_benefit_proved=false。不同计时不能变成优化收益。renewal总reference elapsed3335730988ns，与两个子进程wall和3330359262ns差5371726ns；未发现这两个字段必须同一stopwatch的合同，故分别保存，不伪造相等或编造原因。

lerp的pretty JSON原文件SHA与issued receipt SHA不同，已验证后者恰为原JSON内容的sorted compact UTF8无LF序列化；两层身份分别保留。renewal对应原文件则直接与issued SHA相等。discovery只表示当时固定安装，不是本轮实时服务可用性观察。

## 四、foundation、compact、编辑与benchmark

相关全部源码/测试全文已读。foundation输入是四个受限标量、七角色、14通道，规则构造不是当前四模态生成器。这里target是合成控制参考量，不可借此放松本团队私有目标门。大参数表有真实存储，但规模不等于知识；compact为1438系数/5NPY。head编辑在保护span正交补求最小范数解并复核F32/F64残差；局部digest/generation/rollback不等于生产owner/fencing。

高阶表插值可含负权，不能继承正概率核NDU比较性质。benchmark_reference对通道用独立标量表达式，但轨迹共享旧物理solver，协议已明确。1694字段probe和56×48=2688轨迹step的冻结/计数可核，未重跑或推成自然任务泛化。旧budget四胜十二负、旧Cell零动作等负结果保留。

旧foundation保存合同同样不能替代逐调用完整记录：qualify.py 200–238行字段数组在整轮evaluate结束后写，轨迹为汇总；295–300行异常仅stage/type/message。compare_implementations主报告也到完成后才写。不能把另一个direct_stem资格器的failure-recording修复算到这些文件。requirements版本范围也不是exact environment lock。

## 五、文稿结论与原负结果

ARCHITECTURE/README明确当前主要候选为输入驱动两状态event stem，旧foundation三状态另列。FINAL_DELIVERY保留full_hia_forward、general_foundation_quality、production_adoption均false，以及未关闭的语义输入、自然任务、PFT容量/owner、全HIA和NDU收益要求；numeric coordinate probes未证明学得七类智能能力。

旧adapter6测试1失败，最终6通过，六份source pins中只有test_hcsn_adapter改变，其余adapter/物理源原字。旧失败未删。WEIGHT_PROGRAMMING_RESEARCH的局部保护空间/低秩编辑有明确数学范围，不能跳到共享神经网络全局最优；本轮未重新联网核外部论文，不以书目代替证明。有限跨仓搜索命中/未命中都不能推出全组织完整覆盖或能力不存在。

## 六、明确未建立的事项

| 证据 | 本轮支持 | 不能外推 |
|---|---|---|
| 256路径 | 177同字继承+79新读及分类 | 全仓所有分支全文已审 |
| 464服务case | 保存参数/四方返回/陷阱全核 | 任意输入全域等价 |
| 6144保存步 | 原词有理差与汇总一致 | 新RK4/整数递推/Torch重算 |
| 2门回归 | -O和已有目录拒绝 | 全durable失败prefix |
| HIA记录 | 固定安装和有限执行 | 实时可用/生产owner激活 |
| 规则与大表 | 数字功能/参数/存储 | 自然质量、全模态语义、全NDU收益 |

原normal、初失败、轨迹和测量不变。没有因此重复CPU28、N7、Direct或text-v2的理由。

## 七、读回器自身的三次失败

V1在469检查后因历史lerp TSV指早期HCSN_PFT_AUDIT而拒绝；从已fetch的bb62cf0历史blob取得原18946B后绑定，未改manifest。V2在1939检查后误用source_artifact平坦字段，正确为嵌套sha256。V3在10041检查前缀后误漏模型路径/upstream/，另对未声明同区间的wall字段加了不成立的相等断言。V4只修这些读回假设，报告wall真实差异，10103项通过约0.325秒。四版源、结果、检查流和三份revision全部保留。没有把前三版伪改为通过，也没有科学重跑。
