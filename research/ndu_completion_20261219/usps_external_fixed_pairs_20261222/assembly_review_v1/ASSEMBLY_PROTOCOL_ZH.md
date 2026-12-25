# 固定外部三对评估：装配、真实配置与一次请求合同
## 当前状态与边界
A–F、Q、装配代码 G 均是已完整回读的不可变源码 blobs；本文和地图不声称已在 ROG 物化或执行它们。
本组不改这些源码，也不改 installed runtime、Final Native 或既有科学结果。作者没有 H、AST、import、模型、AD、下载、Git tree/commit/ref 操作。
当前 USPS 原 archive 和曝光 index 已由 Root 报告实际完成；cohort 仍需按独立固定合同实际成功。这里没有把未见到的 cohort 结果预填为通过。
这是固定三候选的独立外部比较；没有重新选参数、选槽、拟合新方向或自动 adopt。
指标仍是四个均匀域比较和四个 epsilon=1/512 支持条件；eta=5，输入数512，96个最终参数字不改。
新域 Armijo 保留 not_evaluated/null；训练域 Armijo 不迁移，不能称新域九门全通过。
7291 是原 archive 总行数，本次只评估预定原顺序首512。第一512若触及任何已知精确重复则拒绝，不换行、不padding。
精确 canonical 样本去重只覆盖已声明8139条历史来源，不能证明 writer、语义或未知私有历史独立。
## 拟目录与物化次序
装配源根：/home/qian-qi/.cache/ndu-usps-train-external-candidate-source-282018167c22-v1/assembly_review_v1
新 owned runtime 根：/home/qian-qi/.cache/ndu-usps-train-external-evaluation-runtime-282018167c22-v1
原完整父树：/home/qian-qi/.cache/ndu-e96-robust-first-feasible-runtime-282018167c22-v2/frozen_v1
SOURCE_BLOBS.json 给出 A–G/Q 的实际不可变 blob SHA、完整字节摘要和预定路径；Root 可以仅做字节物化。
MATERIALIZATION_MAP.template.json 逐条绑定153件 pre-metadata 源；125旧原件、8明确替换、20新增。
152条已固定 bytes/SHA；唯一空条是新 EVALUATION_INPUTS.actual.json，大小上界65536。
Root 必须从实际 archive acquisition、完整曝光 index 及完整 cohort 原件/H 建立该配置，先读审，再create-only写出。
配置的schema/字段来自原 BATCH_C 的 EVALUATION_INPUTS.template.json；所有 H 必须真实integer0、complete/durable/terminal和双EOF。
配置精确绑定 raw archive、index/RESULT/OUTPUT_MANIFEST、COHORT/COHORT_RECEIPT/RESULT/OUTPUT_MANIFEST。
child 与 parent 各自重新完整读取上述原件，并核actual source/H/输出互链、512原顺序、数组字节、3组完整21角色、原STEP600和选中96字。
Root 只把地图中该条 bytes/SHA 填入，并将 actual_external_input_binding_complete 从 false 改为 true；其他153条来源、限额、入口pin不得静默改动。
实际地图文件名为 MATERIALIZATION_MAP.json，另保留模板；实际地图SHA作为第一请求参数。
模板不是实际SOURCE_FREEZE，也不是科学资格。输入缺失或任何实际收据失败时不派第一请求。
## 五个固定请求及解释器
1. byte_assembly：/usr/bin/python3.14；新 assemble_external.py；H60s/256MiB/CPU100。
2. metadata：原物理 venv/bin/python；新树 prepare_identity.py；H90s/256MiB/CPU100。
3. external_interfaces24：/usr/bin/python3.14；同树 external_boundaries.py；H120s/512MiB/CPU100。
4. prelaunch：原物理 venv/bin/python；原 prelaunch.py；H90s/256MiB/CPU100。
5. fixed_external_three_pairs：原物理 venv/bin/python；同树 collect_once.py；H3000s/2GiB/CPU200。
五请求均固定 cwd=/home/qian-qi/.cache、-I/-S/-B；有cache参数的请求同时绑定同一 -X pycache_prefix。
物理解释器的完整路径是 /home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1/venv/bin/python。
metadata/prelaunch/science 使用它以保持 recovered_runtime 的同显式 physical epoch；不能以标准库解释器代替后再改检查。
collect_once 使用当前 sys.executable 启动唯一原 owner child，因此 parent/child 的解释器一致。
没有将 child直接派发：CHILD_REQUEST和绝对deadline由原collector产生并保存。
原科学 child2400s、owner2640s、final2990s、H3000s、2GiB、CPU200、4GiB输出、6GiB初始空闲/256MiB保留均未改变。
新24资格的512MiB是本新合同，不借旧32资格的内存/通过记录充作实际覆盖。
## 完整字节、资源与失败闭合
装配使用同已审 byte Book 和原45/55秒门，预153件成功路径467 Book reads、至多7020289 returned bytes；实际caps仍768次/32MiB。
全payload含配置上界1264965B；含SOURCE_PLAN及最终两原件的总写上界6507845B，小于原8MiB。
helper首次原始读和最终两个artifact原始读不混入Book数字，分别列在BUDGET.json。
metadata重新采集自然 RUNTIME_EXTRA <=1MiB，SOURCE_FREEZE <=65536B，最终155件上界2379077B，小于原8MiB。
所有源首次/末次完整字节、目标全回读、final库存仍由原实现执行；源/费用/首错失败不能凭stdout passed覆盖。
技术失败保留 partial work、首错、cleanup和未开始的固定pair；指标失败则是完整比较，继续其他两个固定pair。
完整流、leader return/ECHILD、全原始数据和父端独立重折叠仍为最终成功条件；Root仍须读取原H终态和双EOF。
任何上游失败/UNKNOWN都保留原输出且不自动重试、更换key、延长预算或清理原件。
## 正常发布与实际资格
metadata成功后Root正常发布完整155件并按normal ref逐件读回bytes/SHA/blob；SOURCE_FREEZE不能仅凭某个HEAD声称整树相等。
PUBLICATION.template.json只有空的未来identity；Root填实际commit、完整155文件表、freeze摘要和真实connector观察语义。
没有伪造git子进程exit。actual_ref必须为github_connector的正常ref更新及全文/blob回读事实。
随后同一freeze执行新24接口资格；receipt追加其真实RESULT path/bytes/SHA与实际H，再完整冻结publication receipt。
原115只复用60逐字相同target，原20数学只复用9逐字相同target；相关word实际来源保持。新17Python不继承旧115/32的整体资格。
24接口case只覆盖真实纯函数/记录格式/拒绝/清理的小型边界；不证明转换器、真实cohort、前向、CE或完整父端数值已通过。
prelaunch和science都完整消费同freeze、当前runtime、原组件证据以及新24 RESULT/H。
完成科学H也只描述这三个固定模型/这512输入上的结果，不证明完整7291、未暴露总体、多模态训练或HIA whole-lowering。
