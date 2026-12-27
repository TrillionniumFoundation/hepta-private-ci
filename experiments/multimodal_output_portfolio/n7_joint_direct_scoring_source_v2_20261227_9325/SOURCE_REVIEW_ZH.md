# 新七行评分 v2 最终源码独审

## 结论

源码准入通过，绑定 SOURCE_MANIFEST b5d505caa296524028fa8638a149f7960a04a0fc87645b6d59f892cad98d0395。审查覆盖八个 Python 文件和协议；未改变的四个 Python 文件按已完整审阅的相同 SHA 绑定，修改的 common、run、readback、qualification 及协议逐项重新审查。源根为 /home/qian-qi/work/ndu-new7-candidate-scoring-93254713-20261227-v2/frozen_source。

REVIEW.json 给出运行门要求的五项：passed=true、精确 source_manifest_sha256、canonical_string_to_int_binding_reviewed=true、private_target_reads=0、science_calls=0。这是源码审查结论，不冒充尚未执行的评分成功。实际原/新 G/R、原 T、root 既定屏障及最终 S normal/双原档仍独立必需。

## 发现并在 T 前闭合的两类接口问题

原 G/R 登记的 numerator / denominator 是字符串，原 scorer 只接受 Python int。最终 common 先核原 REGISTRATION 的完整 55936 字节 SHA、候选、基座、逐行 episode / participant / observation，再仅接受 canonical "1" 与对应 "8"/"6"。它新建整数 binding，保留原与派生身份、逐项映射，并复验原记录未改变。新 derived 值在任何 target admission 和 score_row 前产生。实际零科学资格还拒绝 int 原分子、字符串 "08" 和替换观察身份。

原完整评分 helper 的 score_identity 不包括 score_receipt。最终 reader 现在把 score_receipt 通过 receipt_matches 对到唯一 new7.<candidate>.score.qualified_complete_return 的真实 typed entry，并比较该原 entry 与去掉 score_receipt、保留 score_identity 的整份 score 完全相等。目标、行、aggregate、公开数值表也分别与实际 typed 返回链接。

## 保存上限问题的独立负结论和 v2 修复

v1 的 AST/接口可以通过，但把十四份完整生成恢复证明塞进一个最终 study。独立读取已成功新 R 的十四个 ROW 原件，实际有 319173 个值节点；仅 all_complete_typed_originals 子树就有 307839 个节点，超过原 project 的 300000 上限。这个问题是在 T 前发现，v1 没有运行科学评分或读取目标。其源码 75a77d…、源资格、独立 passed=false 审查与计数 normal 原件均保留，不把它写成模型实验失败。

v2 仅改变证据保存组织：每份完整 RESTORE 单独写原文件，study 保存 path/bytes/SHA、row identity 和 phase identity；每行 typed admission 继续保存整份恢复证明。reader 读取每个精确文件 pin，并逐字段比较到对应 typed admission。十六份完整 S typed/native 读回证明也逐 phase 保存，最终总表只绑定完整文件 pins。没有删掉任何原证明，没有扩大通用 project 上限，也没有改模型、目标、费用、逻辑调用矩阵或评分公式。

实际唯一 v2 源资格 job 1a2b90201c2-49c7-d5b 已 authoritative succeeded、exit0、stderr0、输出完整且持久。它对十四份既有 R 元数据原件共 11445711 字节做完整往返，旧大图确实被原 project 拒绝，新 pin 索引通过。该资格不读取公共 payload 或私有目标，不调用 score、模型、encoder、native、codec 或优化器。结果为 17569 字节，SHA256 8860e1f9cf364fd8f354d5d4f7853a6951c1cdc1df8e079d3d2c5f2ef4a4f238。它解决的是具体保存风险，不替代未来真实科学返回。

## 数学、费用、推理规则和调用矩阵

纯评分 new7_score.py 保持 d3f3a0daddc269ee220b0c042ab568eaec7c2f65a91f4e84ea9afffb438b859b 的全部原字节。Joint 的固定可见五行动 policy 和四个事件律来自目标释放前封存的实际 G。Direct 主规则预先固定 static15；所有十六个静态 mask 仅诊断，风险倾斜 posterior 也只诊断。

每行 Joint 的 terminal fee 先进入两个 C0 子值，current fee 在 C0 外扣除，dynamic_root 随后扣除，公共 critic 在行动 CE 外扣除；external CE 使用实际九条路径、相同 law 和完整费用。Direct 使用自己候选的 hard static15 减同一行原 static15 fee。跨七行 alpha 为四个 1/8 和三个 1/6，主比较 external CE，Joint recursive NDU 另列。不得把这个普通 F64 raw-log 计算升级成严格归一化实数律或全图 IEEE 区间验证。

矩阵保持 77 个目标读取/解析/解码 named 加 2596 个评分 named，共 2673；十六个封闭 phase、280 bundles、1120 个硬模态 payload、目标 decode28 与评分 decode1120。七个 FreshFour session 产生28 LINEARIZE、0 VJP、161 个原 native callbacks、42 组请求/返回。完整枚举与 source/integrity IO 的成本要实际记录；固定 normative fee 不是硬件实测价格。

## 运行与读回门

入口只接受 S，固定 v2 root、once key、Python3.14.4、单线程环境、CPU/内存/时间/磁盘/原档上限。它先准入真实新 G/R 的 normal、科学/控制双 ZIP 和 R→同一G关系，再核原 G/R 的目标承诺和实际原 T。没有重新生成或重新对齐入口。native 使用已冻结二进制的全字节独立副本，零编译，只有 binary_path 改变。

完整返回先保留再检查。失败前缀、native abort、source/environment 后置检查、科学与控制原档均有固定保存路径；任一失败不自动重试或选择另一个候选。R 恢复允许的数据类，不能把它表述为未进行任何 live-class restoration；正确范围是没有 forward、codec 或 native 重放。

## T operator 独立出处

另完整审查了 /home/qian-qi/work/ndu-n7-target-operator-source-review-93254713-v2 的 target_operator.py、read_target_originals.js、prepare_original_n7_stage.py 和协议。其首个私有源请求前验证同一实际 gate 的 request/start/status/logs/job ID、完整 stdout、实际 RESULT pin、完整文件及35个固定请求。请求前有 attempted/unknown 标志，逐请求保存开始与原返回，未知中断不能自动重取。assembler 再绑定实际 gate pin、全部35返回和生成前 descriptor 承诺。跨主机时间只作诊断，源 link count 未独测的限制明确保留。

这些四份已审源的精确 pins 随 REVIEW.json 一起保存。正式 RELEASE_PLAN 尚须绑定真实新 R、最终 v2 S 源和本审查文件。后续拟将 controls 的公开 normal 整体内容改为私有完整原件 pins；这项 v3 窄修另行核验，不改变本 S 源码认可。未改的正式副本须等于已审原件；本审查没有触发 T 或目标访问。

## 结论范围

这是两个 participant 的固定七行加权前瞻比较，不能称七个独立受试者或总体泛化显著性。T 后不再改参数、目标、费用、超参、DP 或选择候选。完整实际 S 结果、同规则比较和独立数值读回仍需后续返回；源码审查不会提前替结果签结论。
