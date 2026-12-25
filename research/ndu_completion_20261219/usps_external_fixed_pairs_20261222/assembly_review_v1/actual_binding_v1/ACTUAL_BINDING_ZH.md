# 实际曝光与 cohort 绑定：固定外部三对评估
## 原件范围
本次只做完整字节读取、JSON消费字段核对和不可变 blob 保存。没有新H、模型、AD、NPZ解压、转换、资格、AST/import、tree/commit/ref。
完整读到9件、2589021 B：实际 cohort INPUTS.actual、原 acquisition FETCH_RESULT、曝光 INDEX/RESULT/MANIFEST、cohort NPZ/RECEIPT/RESULT/MANIFEST。
所有文件完整 EOF；多块文件每块固定相同 version，逐块 SHA 和最终整文件 SHA 均匹配 Root 的实际 pins。
cohort NPZ只核原始795526字节；没有重解数组或把本次读取算作新资格。
本次未另读6579383字节 raw archive；它的固定身份由原取得/复制和实际 cohort原结果绑定，后续原child/parent输入门仍各自完整重读。
## 实际三组H
acquisition H和exposure H从实际1916 B INPUTS.actual.json原样复制；该配置完整SHA又被实际cohort RESULT绑定。
cohort H采用Root实际终态投影：1a2ab8f33bb-d253-232eb，digest3a797bcfd6b0bedbd8700931ae960175c971c5ce8e10f714a63be1a79f35cbcd。
三个投影均integer exit0、complete/durable/terminal、两EOF；本作者没有再查询或派发H。
原ROG失败GET及全部原配置/结果不改，未将失败重标为成功。
## 完整实际输入候选
EVALUATION_INPUTS.actual.json严格沿原C模板字段，2670 B，SHA91f31a2923062c2c1fb836d1dccea2cc18adc8fff5daf888b670f504135d4ca4。
它绑定同一6579383B archive、1159045B曝光INDEX及其原RESULT/MANIFEST、795526B COHORT及其原RECEIPT/RESULT/MANIFEST。
完整消费字段核对：来源首末一致、错误为空、source freeze为原dd76/4696，完整输出成员和byte pins互相对应。
实际队列固定原行[0,512)，总源7291行、未评估6779，零替换、零已知精确重复；不是全集评估。
原receipt仍明确 private historical exposure、writer disjointness、real holdout均未认证。
新域Armijo仍not_evaluated；八项外部指标的任何结果尚未计算，没有新候选选择。
## 精确地图差分
MATERIALIZATION_MAP.actual.json仅改模板的三项：EVALUATION_INPUTS.actual.json的bytes、SHA以及预声明complete flag。
其余152行逐字结构相同；所有Python、control pin、source root、153→155计数和预算完全不改。
BINDING_DELTA.json列明旧值与新值，ACTUAL_BINDING_RECORD.json保留实际读取范围和167项字段/地图断言。
现153件payload精确1202099 B，仍低于原1264965 B上界。原467次Book读取和32MiB/768/8MiB以及所有科学预算不变。
## Root物化位置与一次请求
新实际配置应原字节物化到 /home/qian-qi/.cache/ndu-usps-train-external-candidate-source-282018167c22-v1/assembly_review_v1/EVALUATION_INPUTS.actual.json。
实际地图候选保留名MATERIALIZATION_MAP.actual.json；供既有assembler读取的相同字节目标名是 /home/qian-qi/.cache/ndu-usps-train-external-candidate-source-282018167c22-v1/assembly_review_v1/MATERIALIZATION_MAP.json。
不覆盖原MATERIALIZATION_MAP.template.json；Root可同时保留候选名和消费名，两者字节须相同。
MATERIALIZATION_INPUT_INDEX.json给出全部153条精确source path、目标相对名和来源：125旧freeze原件、23不可变blob、5已存在USPS/decimal修订源。
23个blob含本次实际配置；所有新源码必须先按索引物化再派byte assembly，不能把仅存在的Git blob当主机已有文件。
ASSEMBLY_REQUEST.actual.json只把原第一请求的map-SHA占位填为90ce7211acba35e9b3d19e453c73b6c73a54f75f256abe5dbe883bd9e1ee8b6d。
该请求仍由Root唯一审核/派发；其H0只证明字节装配。
之后仍须真实物理metadata、完整155文件正常ref、同freeze24接口资格及其真实H、prelaunch与固定3对科学H/父闭合。
原四个后继请求的SOURCE_PLAN/freeze/publication/receipt值仍必须从实际结果取得；本包没有伪填未来值。
