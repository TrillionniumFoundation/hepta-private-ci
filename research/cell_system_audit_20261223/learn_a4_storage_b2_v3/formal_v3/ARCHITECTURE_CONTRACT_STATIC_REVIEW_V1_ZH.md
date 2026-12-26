# B2 V3 正式准备：字段合同与既有消费者独立静审 V1

结论：**已审范围未见必须修改的静态阻断；最终 recipe、生成器、启动请求及两阶段 metadata 原件尚待增量核对。本文不授权执行。**

本次只读了已落地的3422字节字段合同、23290字节88项源清单，以及20份相关源码/协议/差分。没有导入候选模块，没有执行case、curator、Reader、native、study或Git引用更新。20份实际文件的长度与SHA逐项等于源清单。其余68项不能据此称本次重新全文审阅。

## 1. 固定来源与实际范围

- 字段合同：FORMAL_REVISION_FIELD_CONTRACT_V3_ZH.md，3422 B，SHA256 cb3de6684d725f41a6bbe2985c967dc00f06c40af20efa95cca48aa07c8a90da。
- 科学源根：/home/qian-qi/hepta-cell-fcf2-learn-a4-storage-b2-static-20261223-v3。
- SOURCE_MANIFEST_B2_V3.json：23290 B，SHA256 c9f9a9203ca03f52167c224987823992b84d4d281ab29a4bc1ff22332433a5c6，实际files数组88项。
- 六模块身份修订：B2_V2_TO_V3_IDENTITY_CONSUMPTION.diff，7802 B，SHA256 15907c777f3bccd1925331331347d468084cd9b68c8077665001f6aba1cd5ffd。
- 新recipe/assets/history/生成器目前仅作者缓存草稿，未按“已经冻结”处理。原metadata资格计划自身仍明确PROPOSED_NOT_EXECUTED。

本次既有源的行号以下均相对上述科学源根。逐文件完整绝对路径与SHA见同目录独立输入清单。

## 2. 身份与新启动边界

source/science_gate.py:7逐项读取完整manifest成员，26起绑定新输入与独立root GO。GO必须绑定execution_inputs实际SHA、source_manifest、56个arm-seed原顺序、两代、1200s/512MiB/2GiB、无重试、独立curator GO；资格回执本身不能代替这一授权。

source/study_entry.py:9先取原prospective起点；32附近同时要求新的study和transport目录不存在。48–52在原预算账本内做历史/资产校验与实际复制，然后才允许完整A2资格消费。源码没有把旧study失败目录当成可恢复成功的检查点。

source/runtime_owner.py:38及98要求实际h supervisor/controller同boot、startticks、time namespace、原cgroup、原argv及真实可执行文件；不存在“复制一份旧runtime JSON即可冒充当前owner”的接线。它是对既有受信h运行器的绑定，不是对任意敌对主机的远程真实性保证。

**待最终recipe核对**：新study_id、study_root、transport_root、request/idempotency key与root新GO必须全部明确区分旧B2。它们尚未由本文作为实际冻结对象核验。

## 3. 当前A2与父资格没有混用

source/profile_artifacts.py:43已从旧V9身份改为当前source636b7b3f…；adapter仍须等于该实际manifest中的features.rs源码身份。这里只绑定构造源，没有声称adapter源码本身作为可学习权重执行。

source/raw_projection.py:8–24要求原invocation的完整qualification FilePin、binary SHA、source SHA与显式capacity_config一致，再调用原storage_contract.qualified_a2。六文件diff中全部四处直接调用者及两层包装都传原session.config，没有缺省bool、全局缓存或旧签名fallback。

source/storage_contract.py:46起分别校验当前6次CLI/17 Reader资格和父30阶段/133 Reader资格；父记录仍保留旧source460ca…/binaryf447…。当前原生可执行文件的身份由已留存资格、实际build、wrapper与input共同绑定，不能拿父133调用替代当前容量资格。

source/capacity_admission.py:47/79/108/213核13份内嵌原件的实际字节SHA、原h请求/启动/终态、H/W/R/T/O、唯一原180秒区间、6项顺序及源模块前沿。原数据路径只作为来源，不被当作跨主机可直接打开的本地路径。当前科学profile仍要求har_science；原人工capacity profile不会因这次修订被重标为HAR正例。

## 4. 原租约与资源值

字段合同明确保留owner原区间1798079398968至1798338598968，差值259200000 ms，即72小时。source/profile_artifacts.py:20只提供一般的正区间且至多72小时检查；**该一般检查本身不能证明新recipe没有把起止同时平移**。最终recipe与原recipe的精确对照必须继续检查两端原整数完全相同，不能只检查差值。

source/bindings.py固定7个方法、8个种子、56单元及1200000000000 ns；science_gate、ACCOUNTING_B2及STORAGE_B2共同约束512MiB、2GiB、131072项及同56分摊口径。没有看到本次六身份模块改变这些算法或资源参数。

这些是上限和准入条件，不保证全部研究会在上限内成功。当前源保留超限失败与原字节，未引入在线压缩、删除原件、调整候选数或放宽阈值。

## 5. 资产与历史成本

source/prospective_accounting.py:10给出12个允许复制的角色；112起要求完整role_pins与config一致、每份destination位于新study/assets且不同于origin、origin/destination长度与SHA相同、总量不超过160MiB。normalizer、curator结果及准备数据仍以原pin读取或延迟准入，没有隐含重新拟合。

合同所述“12复制共73742541B、16角色”还须对新实际recipe逐项加总和比较；本文没有从合同字符串推导“已复制”或“实际总量已核”。

source/storage_contract.py:11及admit保留原B1 failure9550…作为既有容量合同的固定先验。新B2失败应另加history/decision_basis，不替换这一字段。source/prospective_accounting.py:33要求历史总量null、raw_to_result未闭合、未知不归零、历史清单不冒称穷尽，且实际重读每份原scope报告。

新B2首次profile失败的shared科学1483332405ns、metadata4647705ns及原观测总1487980110ns来自字段合同引用，**尚须在最终history包中匹配原2072B/1732034f…原件**。末端有限仪器尾部、physical writes和完整历史仍未知；不能将新研究的当前预算合规解释成历史总成本相等。

## 6. 独立curator与learner E

source/catalog_setup.py要求独立root curator GO、固定60秒deadline、一个独立子进程、0模型/Reader/native，仅返回ID/hash。curator对V1/V2/E标签身份的读取明确记入shared prospective费用；这与learner E未解封是两项不同事实。

source/study_driver.py:106先检查56单元各两代终态及费用/剩余预算，再唯一写出E_RELEASE并移交真实chain。source/curator_inputs.py:66和76把E文件读取绑定同一StudyChain、112闭合、原release哈希与E阶段。未见新增recipe可用旧catalog/成功标记直接跳过learner E门的入口。

这些是已审代码路径的信息隔离；并非宣称同一操作系统账户对任何任意Python程序都无法读取已存在的E文件。

## 7. 最终仅需补审的冻结差分

1. 生成器与原recipe的允许字段差分；除新身份路径/必要FilePin和历史追加外，不更改方法、种子、阈值、顺序、租约或资源值。
2. 12份复制origin保持原bytes/SHA、destination全部迁至新study，16角色完整，metadata/normalizer/data保持原语义。
3. 当前source636b…与实际ELF616fe5a9…、当前6/17及父30/133完整原件均被最终配方准确消费；不用“字段声称已资格”代替实际pins。
4. 两主机V3R2原8项检查的真实RESULT/TERMINAL/OBSERVED/h终态、原累计120秒分配及全部失败费用。尚无GO/尚未执行时不得写PASS或费用0。
5. 原B1/B2失败、已有UNKNOWN及本轮metadata费用完整追加；独立curator与study采用各自新root GO。
6. 根代理最终GO绑定实际生成后的完整输入SHA和原运行限额；本审稿不替代执行前实际原件审阅。

当前结论仅覆盖已完成的合同/消费者静审。等待上述实际新冻结文件后，可以做一次增量核对，无需再次通读这些未改源码。
