# R4 cold-v3：固定 producer INPUT 身份修复

## 1. 结论与实际故障

本修复消除一个确定的准入身份错误。原 cold source `5c1c5b100cf377730cf9a6fc4c3f264ceddd0348` 第42行仍将 producer INPUT SHA 固定为 `b5db209b803659d7c11a9b41446afb845fffbdfface5a48950c9c7e4b7770153`，而已完成的 producer-v2 INPUT `4a6d0ad7cec87af3758858c51896354a223cf4d4` 的真实 SHA 为 `e37ad235b128840ad3902ff3f6692c2b78386e25b9aae70dfde88b3cef7ac59d`。两者字节数同为37,511，不能用长度相同代替身份一致。

ROOT 实际 cold job `1a299eda2fa-d253-5295` 正常到达已知失败终态：exit1，非取消、非超时。完整失败 RESULT `e60a0e4ef43427859b635bab645072743943edaa` 显示 `ValueError: frozen producer input`、publication_complete=true、fixed_menu_completed=false、resource_failure=false；actual_trees_entered/returned、bank_codec_decodes、cohort_assessments 均为0。该错误发生在 cold 的 Torch 导入、RoundContext 导入及科学 run 之前。失败 manifest `3d3ad0a5aa2b7b97d878148c4af922721bc50fd6` 和 native exit `1cc287a75e6e197f5038630720978d5bf8bb0b6b` 已完整读取并保留。

此前 T 对 v2 location/pin 增量的审阅未检查到该源码内消费者，不能继续将那个审阅结论解释为所有身份已闭合。本报告记录这个遗漏，并增加覆盖两处实际消费者的闭包。新作者工作仅为静态文字/JSON/身份核验，没有 H、Python、import、AST、模型、solver、cold、项目测试或 ref 写入。

## 2. 最小科学源码差分

新 source `4e3125b3c2c93ff5304b9a9964b9e57a318be47a`，78,485 B，SHA256 `b8cbe368334be01bc562a99cd72c0344a12c6ed48c5e39edb1e3f58b7a9db178`。

完整两 hunk patch 为 `9bd300efb96c4d6599951e7343992b9225f47412`。不同内容行严格只有：

- 第29行：独立 cold TASK 从 cold-v2 改为 cold-v3；PRODUCER_ROOT 仍是已完成的 producer-v2。
- 第42行：PRODUCER_INPUT_PIN 的 SHA 改为真实 e37ad235…；字节数37,511不变。

完整反向替换逐字等于旧78,485 B源码。没有改动任何函数体、数值公式、参数更新/比较、三点循环、质量阈值、选择规则、错误处理或限额。第819–821行的 producer INPUT 准入与第875–876行的 producer RESULT.input_sha256 检查共同消费这个常量；一次定义修复同时闭合两处，严格完整 SHA 检查保持。

## 3. 消费者闭包

本次不是只扫描 root 字符串。IDENTITY_CLOSURE.json 记录448项普通静态身份/JSON检查，范围如下：

| 消费者 | 核对结果与边界 |
|---|---|
| cold 自身 TASK / __file__ / argv | 全部指向新 cold-v3；PRODUCER_ROOT 保持原 producer-v2。 |
| PRODUCER_INPUT_PIN | 新定义等于完整实际 producer INPUT；实际 producer RESULT 的 input_sha256 也等于该值。旧定义不匹配的反例被保留。 |
| cold EXPECTED_SOURCE_PINS | 全11项 bytes/SHA 与 cold INPUT、已完成 producer INPUT 完全一致；其中 RoundContext `9bbd75d259013e2e354e5e7ceac4cc755fa97136` 与 invariance `0806de0774c7d6ee95a5893a8922dd42f4785070` 原字保留。 |
| 完整 producer 源表 | 全20源码538,851 B按完整文本重核 SHA/Git；父源码的19个 helper 硬针与该表逐项相等；parent `65751830ba03a057b4e270a43654d402091d8e9d` 不变。 |
| child/core | child `147600cec2c1cc5e8715b62e00b661c53835643b`、core `261a52849f2c2caa0eebdec82b88da83e37fdea0` 的有效身份在已完成 producer INPUT/父表中相等；child 双声明相等。cold 不导入这两个模块，也不重跑 LP/范数核/Gram；这条身份传递不冒充 cold 对其数值正确性的独立证明。 |
| RoundContext | 实际 contract `8c48dbe4696b504df77eca554cdc9645c91a7ec1` 的 task_root 与 producer-v2、完整 evidence 表与 producer.previous_partial 相等；677d 原范数中心、acac full93 proposal、129e quarter filter、d082 历史功能点各自一致。源码全263行读回，原 R3 历史 job/receipt 是有意保留的前驱证据。 |
| 其他固定常量 | BANK/BUNDLE/布局/mapping、科学 schema、train ids、lambda、保护块均未改；它们不因新 cold 命名空间换值。 |
| 实际 producer 发布 | 正常 native exit、RESULT/manifest完整字节针相等；137条 manifest payload 名称/大小/SHA合法且唯一，总400,156,365 B与原声明一致；manifest 自身不被误计为 payload。所有 cold 直接读取的冻结表/模型报告/三点文件/24树路径均在完整manifest中。 |
| 载体与控制 | 具体 PROCESS 内联 bootstrap 逐字等于独立blob；声明 bytes/SHA/Git、source、INPUT-template、具体 INPUT、最终3个argv、cwd、新key一致。未以元数据声明替代 ROOT 的真实 stage/执行。 |

cold 对 FRESH_BASIS_AND_MATRIX、ANCHORED_PROPOSAL、PARENT_EXACT_MODEL_CHECK 的读取仍为既有保存数据身份和 support/flags 准入；未新增 K/VJP/Gram/nullspace/方向的独立重算，也没有给出新的数值真实性保证。原 full93 proposal、quarter H/S、原θ0总半径、全部96 κ、text等式和所有实际端点规则保持原样。

## 4. 可审阅的具体入口

| 文件 | 完整 Git blob | 字节 |
|---|---|---:|
| verify_cold_endpoints.py | 4e3125b3c2c93ff5304b9a9964b9e57a318be47a | 78485 |
| COLD_INPUT_TEMPLATE.json | 73f66895278c7d1c540445329a85db59a24fd3f6 | 9066 |
| COLD_PROCESS_TEMPLATE.json | a976edb39a47e16e3b75b9fddee9d6e90274b762 | 11450 |
| INPUT.json | e44ace1e7cd12463d1209c5ea38332630e8cd3b5 | 9385 |
| PROCESS.json | d19066e0ed7590fca1ab2a205ee47bfcb0686f5b | 12086 |
| ROOT_COLD_BOOTSTRAP.py | 6d7d41789a478f12bdc72aa09d3a8768d2e35bbd | 3892 |

具体 INPUT 是 ROOT 已运行失败 cold-v2 的完整 INPUT `881b7cc52afa044e02d7a759a417e92f0e90ff58` 的最小新副本：仅所有 cold 自身路径切到 v3，以及冷验入口源码的 SHA/Git 两字段联动。producer三份实际原件保持原字：

- 原成功 producer job：`1a299e2fb33-d253-51d9`；
- native exit：`7491dcb762ebcc7c1eb48dc586ff7e7dc71e3b56`，502 B；
- manifest：`47d7633ffda8877e593c950998888491cd98b495`，17,714 B；
- RESULT：`82baafe429881b86d78cba68a3432b10167b56be`，15,655 B。

新具体 INPUT SHA256 为 `cf79960ff9a10e8c96f1e0eaaef69c3a59488ae4babcca275ed951793bed42da`。原模板允许的11个实际绑定字段没有扩张；按这些字段清空可还原新模板。PROCESS 只有一个 `request`，由 ROOT 审完后唯一调度；T 没有调度它。新 key 为 `ndu-full-theta-phase1-video-null-tail-cold-direct-H-v3`。

资源仍为 work90 CPU/140 wall，publication99 CPU/150 wall，RLIMIT_CPU99/100，H155，1 GiB、CPU5/100%、nice15、swap0；同一新H unit计费。bootstrap仅对自身新unit收紧swap，不声称设置了不支持的 systemd RuntimeMaxUSec。原 budget 中 service_runtime_max_seconds 的155由此direct-H监督期限实现，不宣称修改旧unit。0新增科学child、0重新producer。

## 5. 惰性 stage

STAGE_PLAN.json `86305c30bde739893b5826475c808c14cc1b660c` 固定14件318,112 B：

- 11个 helper 从已完成 producer-v2/source 按完整针只读复制；
- 3份新运输：新coldsource、具体INPUT、原producer terminal，共88,372 B；
- bootstrap是PROCESS内联正文，不需要再运行或产生另一科学入口。

只允许新根独占创建或在独立 ROOT stage 回执下核验已相同字节；不覆盖更改，不触碰旧cold-v2/producer-v2。每件正常完整回读后，由ROOT核源码常量与producerINPUT/RESULT身份，再执行唯一新request。stage计划本身不是执行或实际成功回执。

## 6. 独立审阅与保留历史

N 的独立短审 REVIEW `a1089981e3d871d9c1bdd4a63706172fc17786eb`（3,394 B）及 STATIC `4623a6f50130b1e8f90d924a228427a176259c9f` 已正常全文取回。N核105项普通文本/身份关系，没有发现本次两行及具体合同的新静态阻断；该意见不是一次新的全科学函数人工重审，更不是执行结论。

本侧控制差分生成中，一次 metadata 检查错误地用 JSON.stringify 对象插入顺序当作 JSON 值等价，在 process_template 的纯键顺序差异处拒绝；未创建该轮 metadata产物、未改科学源码或合同。随后改为递归排序对象键、保留数组顺序和精确标量比较，完整正反 JSON 值重建通过；所有完整原文字节分别保留 SHA/Git。该记录写入 CONTROL_DELTA/IDENTITY_CLOSURE，不隐去失败。

此前两个已知问题也不覆盖：原R4 internal rational失败与focused修复证据保持；producer-v2未被重跑或改写。此次cold-v2失败保持已知exit1，不重命名为UNKNOWN，也不把producer正常完成或静态peer当作cold成功。只有ROOT实际完成新v3全部24树及所有三点完整比较，才能产生新的冷验事实；θF或研究成功仍按原门判定。

本包是T作者静态修复，N独立短peer，ROOT最终审阅/执行。local_exact=false；项目原件按既有Git存储例外正常create/full-fetch封存，不声称本地文件已落盘。
