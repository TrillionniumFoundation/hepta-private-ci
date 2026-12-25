# USPS 外部固定三候选 A–F/Q/G：独立源码审阅

## 结论与适用范围

本次完整阅读冻结 A、B、C、D、E、F、Q、G 共 60 件、342045 B，以及 16 件固定邻接原件、147650 B；合计 76 件、489695 B。首末全文、字节数和 SHA256 相同；ROG 原件的文件版本也相同。

在这些源码及明确复用接口的范围内，未发现新增的确定正常路径阻断。新 child/parent/outer/资格/装配之间的字段、模块加载、固定候选及费用接线相容。这个结论是源审结论，不是装配、24 例资格或外部模型的实际通过记录。

独立操作仅为 Git blob/native 文件读取、文本差分重构、JSON/字节身份比较，以及本报告不可变 blob 保存。没有 H process dispatch、候选 import/AST、NPZ 解码、模型、AD、exp/log、求解、下载、安装、Git tree/commit/ref 写入，也没有读取工具控制载荷。

当前审阅的 EVALUATION_INPUTS 与 publication 是保留 null 的模板。Root 已另报曝光 index/cohort 完成，但本审没有用该口头状态替代这些实际原件的逐项核收，也没有读取活动模型输出。

## 固定来源

- 总源码索引 SOURCE_BLOBS.json：11724 B，SHA256 06717a1b4a863dbf34fd7000cf9297d49f05a6b12227a9e54a5d6bd2c4c8cb42，blob 1cd18529f6a03436816779df0f6f44e7c24f7184。
- 装配 SOURCE_MANIFEST.json：3638 B，SHA256 9be8bfe7e5339b1ef3daf28a6debeae93332db5cebbc1fff3af4258e3f78d65e，blob 484c84601947951e89e7e467294a82a19f6da44c。
- Q SOURCE_MANIFEST.json：1488 B，SHA256 055ab1fab032eada0c52b263144146bcf63d2be29805ca1ffa38b081ed46e81c，blob b4c1fcae1b21de6a5f196c4dea6c4393b0ebf3b7。
- 原物理树为 /home/qian-qi/.cache/ndu-e96-robust-first-feasible-runtime-282018167c22-v2/frozen_v1；原 SOURCE_FREEZE.json 25834 B / f02a718936db5566bc774c8a6b51867598f2c17779daf8da8164c6b250ea30af。
- 候选源根为 /home/qian-qi/.cache/ndu-usps-train-external-candidate-source-282018167c22-v1；拟运行根为 /home/qian-qi/.cache/ndu-usps-train-external-evaluation-runtime-282018167c22-v1。

A–D 的绝对源路径在 parent_integration_v1，E/F 在 outer_integration_v1，Q 在 interface_qualification_v1，G 在 assembly_review_v1。每件完整 blob、路径和摘要均在随附身份表；没有把作者自述“全文回读”当作本次独立读取。

## 1. 候选与实际输入

external_inputs.Inputs 固定且只接受 7103/k4、8207/k6、9301/k4。这里的 8207/k6 来自当前已冻结的 robust-first-feasible 实际选择，不能混用早期 pure-interior 的 k3 或更早 k5。

FIXED_MODEL_PAIRS.json 为 23389 B / af312a861b20a85b76df4b555a22c06043047edaf84b0595853f3db1c3643145。三组 STEP600、proposal、MODEL_ROLES、两 bias NPZ、完整 baseline/candidate 21-role 身份以及原 parent/search 都有固定全文件 pin。Inputs 交叉核 selected_k、旧 checkpoint、96 字 proposal、64+32 原字和候选字，确认仅这两 bias 改变；不重新形成参数或方向。

输入链先核实际 H 的整数 exit0、完整/持久/终态和双 EOF，再核 raw/index/cohort 原结果、manifest、输出 SHA 及来源字段。raw 固定为 6579383 B / 3771e9dd6ba685185f89867b6e249233dd74652389f263963b3b741e994b034f。已知曝光仅覆盖声明的 1797+3823+2007+512=8139 行，不外推未知私有历史。

cohort 固定原 archive 首512，即 [0,512)，总源7291、未用6779，重复即拒绝，不替换或 padding。IDs 为 4000000..4000511。新公开 x 是 F64(512,128)，target 为 F64(512,64)，labels/IDs 为 i64；逐行核固定 checkerboard mask、目标范围和公开输入哈希。标签和目标仅用于离线评分，没有传入 endpoint_row.attempt 的实时特征参数。

child 与 parent 各自使用同一 Inputs，但各自完整读取、解包、核对和末次重读：成功各24件两遍48读，4次NPZ/10个NPY。两个 IO 账仅去掉明确四个时间字段后严格相等，实际字节、调用、失败和返回记录不被抹去。两侧原模型9个 NPZ 加载事件另计；原10训练来源仍保留身份快照，不冒充新域行。

## 2. 新 baseline、原物理路径与恢复

external_pair_support.FreshBaseline 每点真实计算512个 baseline endpoint，按16卷原顺序完成；标记必须是 fresh_external_forward，历史 cache/hit 禁止。三个候选全部评估；指标不通过仍继续其他固定点，技术错误才停止并保留未开始项。

原 endpoint_row、权重 witness、E96BiasEdit、算子和工作计量保持。每点10个真实 witness 与完整 endpoint 对照，随后512对 baseline/candidate。父端 independently refold Dense/节点/MAC/返回状态；没有把“请求了 forward”当作实际返回。

每点2069次 role assignment、4138次参数 copy；最终恢复原21角色、gradient 状态和 linear observer。候选定义的旧 analytic_proposals=1 仅以明确注释保留，同时 new_analytic_proposals=0；不能解释为本次方向求解。

完整新执行上界为3102次 forward attempts、1179894 Dense、1986174720 forward MAC、433254 q+ nodes。新 reverse/optimizer/sampler 均0；历史9216 reverse（原64与E96各4608）单独保存。父端 baseline 统计为1536个当前物理行、0历史 origin 行、0 hit 行，不重复收取旧 forward。

## 3. 保存数据与父端独立复核

父端先核 child whole inventory/MANIFEST、DRIVER/RESULT、三个固定 pair 顺序和 source/runtime before/after，再重新做上述 input admission。

A/B/D 保留每点512行、16卷、10 witnesses、完整负项、count words、所有叶 MAC、原 reward payload 和当前公开输入哈希。每卷37个选中 NPY；三点48卷/1776个 member，39936次26-array哈希、264118272 B physical array哈希、3072 payload和1443840个 law integer product。这里核的是本次保存 baseline 数组，不虚构旧 origin 对照。

完整输出严格是130+16×实际CE点数，最多178 child文件；gzip流51+16×CE点数，记录1566+512×CE点数。父附件9件，外层另6件，最终最多193件。旧 schema 入口没有误用：external_saved_outputs 只取得原 saved_outputs 四个纯算术函数，转入新 external_saved_pairs。

parent 的 saved_work、registry、两端21-role、37-member NPZ、payload及DECISION互链共同核查；并不以 child 自报的通过布尔值替代行级复核。父端不运行模型或再次 exp/log。

close_checks、iterator close、array close 和 input-final-read 保留首错并追加 cleanup；外层原 owner 的 leader/adopted-child/ECHILD、原始流及最终 H 非零门保留。部分失败不伪装成完整比较。

## 4. 八比较、CE 未计算与数值语义

新域只报告四个均匀比较和四个 epsilon=1/512 比较；eta=5，512个上下文权重在 baseline/candidate 两端相同。根 CE 来自完整 moment 混合再取根，不用平均 conditional CE 代替。

保留原 full512 cheap→必要CE 顺序。quality/pixel/MAC 的均匀 cheap 条件任一拒绝时，根 CE 与鲁棒根保持 None/not_evaluated，不补0或通过；硬量的所有负行及支持量仍保留。CE 若运行，逐行 fresh cache 和实际唯一 reward key 费用沿原实现，额外四个鲁棒门不新增 exp/log。

paired_predicates 使用已审 canonical bounded decimal 解析，保持16384-bit帽与160-bit区间。root lo>0 才证严格正；ratio 上界<1才证鲁棒根严格正，下界>=1可证非正，跨界为None。parent 从原全512 moment 和 signed vectors 重算 certificate 后再调用同一纯谓词，不只相信 certificate 摘要。

新域 Armijo 始终 null/not_evaluated，旧训练域 slope/Armijo 不迁移；没有新九门通过、重新选k、训练采纳、生产采用或“未暴露 holdout”声明。技术 passed 表示比较及证据完整，不等于八项指标通过。

## 5. 模块、旧资格与新24例

run_once 在 scientific import 之前显式加载 execution/e96_saved_roles.py，解除了 external_inputs 的实际依赖顺序；parent 独立走同一纯模块。新 gate 对 source/execution/references 的文件位置检查与原运行库/21-role 输入身份保留。

旧 baseline115 的60目标映射和 mixed20的9个数学目标与原 policy 逐字段相同；新增/替换模块明确列入 not_covered。旧 word12 qualification 与实际 stdlib-word 来源表仍分开，不能把旧32界面资格当成当前外部24例。

Q 的24固定用例顺序与 policy 完全相同，涵盖 decimal producer、区间跨零/ratio未知、same-weight pixel反例、错误slot/ID/MAC/epsilon、真实H类型、130/178库存、首错+close/save、仅时间字段剔除及部分读失败。它们调用实际纯接口；有限IO替身只用于明确失败用例。没有真实archive/NPZ/model/CE资格结论。

原 stdlib 入口只做最小差分；完整冻结源及158-file runtime两遍读取、100秒checkpoint、1MiB唯一RESULT和post-stdout检查保留。任何全局deadline/原始H失败不能被预期拒绝用例吞掉。

注意一条沿用说明字段：旧 e96_prerequisites 返回的 full_66_file_3_alpha_zero_checks_and_24_slot_admission 文本仍提到 e96_endpoint_inputs。当前外部入口实际执行的是新 Inputs 的24来源/48读和固定三点核对，不调用旧66件逐项入口。该字段不能当作本轮重读66件的证据；旧 word stage 的完整成功来源和本轮读集合应分开报告。这不影响当前源码实际比较条件，也不是新增运行阻断。

## 6. 装配与精确差分

独立与原134成员 SOURCE_FREEZE 比对：
- 125件原字节保留；
- 8件明确替换；
- 20件新增；
- 唯一移出的原件是 execution/RUNTIME_EXTRA.json，由metadata自然重采；
- pre-metadata153，新增extra和freeze后155。

152条预装配文件 pin 已固定；唯一空条为 EVALUATION_INPUTS.actual.json，要求正整数字节<=65536。实际 map 的 true 标志只是Root已核实际配置的声明；child/parent还需重新完整消费该配置指向的真实原件。模板没有被当作执行资格。

四份patch共20 hunks，+56/-50，精确逆构七个原文件，全部与原freeze或指定旧assembler摘要相等：
E contract/gate 7hunks +19/-15；
F run/collect 4hunks +4/-5；
Q boundary entry 3hunks +13/-14；
G assembler/metadata 6hunks +20/-16。
没有 fuzzy 应用，也没有修改 Cargo/owner/运行库来绕过门。

三种物理阶段 metadata/prelaunch/science 必须用原恢复 venv/bin/python，S解释器只用于字节装配和24例。collector 用当前 sys.executable 创建唯一 child。五请求中原 -I/-S/-B 与要求的 -X pycache_prefix 都保留；不能漏掉flags后把失败归因源码。

装配原 Book 768读/32MiB、8MiB写、45/55秒；声明成功路径467 Book reads/7020289 B，helper初读和最终artifact读另列。写上界6507845 B；postmetadata155件上界2379077 B。数值只是固定字节/预算算术，不是实际读写结果。

科学原2400/2640/2990/3000秒、2GiB、CPU200、4GiB输出、6GiB初始空闲/256MiB保留不扩大；parent32MiB头部空间、普通输入64MiB与NPY2MiB、父数组4GiB读/3GiB解压等边界保留。实际原runtime/source身份读账与新增评分/CE/解析/父核不混称为forward MAC。

## 7. 尚需实际结果及阅读边界

本次未独立执行或核收新 map、实际SOURCE_PLAN、最终155物化树、metadata、新24 H、正常publication、prelaunch或三点外部模型结果。后续必须绑定真实同freeze资格与原H终态，不能只凭stdout passed或本文无阻断结论派生成功。

76件全文读取不等于重审原完整125件算法闭包：125件复用关系是对完整旧freeze逐项 pin 比较；本轮另阅读全文的邻接原件仅随附16件。七个原修改文件的字节是由新全文件与patch精确逆构并核原摘要，其中未直接重新读的原文件不冒称native全文读。

本轮没有打开实际cohort/模型/NPZ/TRACE输出。父端全行、数组、数值费用的结论是对固定代码的静态审核，不是对未来数据的独立重算。未知输入、输出耗尽、运行库变更或晚期收尾失败仍只能由实际结果与完整H识别。

首末身份、全部 manifest joins、旧125/新8+20映射、资格/计划文本一致性和精确patch结果随 READ_IDENTITIES.json 保存。