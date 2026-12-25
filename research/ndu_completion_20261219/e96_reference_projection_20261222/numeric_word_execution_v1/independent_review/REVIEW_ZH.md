# 数值见证至 binary64 字值：薄入口独立静态审阅

## 结论与身份

所列十五件完整薄入口源及共享保存/输入调用链内，未发现确定阻断。
没有 import、AST、H 进程、LP、AD、模型、exp/log、NPZ、USPS、HIA、字值形成或 Git 操作。
本阶段形成并独立分类三 seed×八字值槽，不包括模型 Search/cache/五门的完整新接线。
formed、verified、qualified、实际 endpoint accepted 必须保持不同含义。

源根 /home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/numeric_word_execution_review_v1。
SOURCE_MANIFEST.json：2153 B，SHA256 5419f67b480c29fb5b00d3be074952813bdbdadf71d07d99a69c31b27feb7809。
十五件共 101865 B，全文首末大小/SHA/文本相同，均匹配清单。
九个 patch hunk 从实际 numeric v2 的 23768 B 原入口逐字重建 25618 B 新入口，56 增、33 删。
bootstrap/source_tree/Metadata 前段逐字不变，原 21 个精确控制名的 metadata-only 边界未扩大。

## 原证据与真实 checkpoint

word_lineage 要求固定 numeric H 的完整 typed 投影、退出 0、完整/持久/终态/双 EOF。
固定 RESULT/MANIFEST、三独立 check 和整个 CHECK_PRODUCTS 字节身份参与准入。
本轮独立全文读取三个 check（11461/11518/11580 B）与 2187 B 原 MF，全部匹配 INPUT_PLAN。
三个产品区间为 [0,2144)、[2144,4288)、[4288,6432)，各含 1536 hard、512 root、96 dual residual。
消费者逐条核 api/group/index、规范 Fraction、上下界、原符号，并合成保存上界与 gap。
这是保存证明一致性；对实际新 step 的 2048 行重算另由每次 word verify 完成。

原大 RESULT 542977 B 和产品 gzip 393978 B 的身份由已读 MF、固定 producer/consumer 接线核对；
本独审没有重读大 RESULT 正文或解压产品，不能声称新执行过其中的代数。
实际 H 与完整来源由 Root 保存，后继实际入口仍须完整读取、哈希并核它们。

原 origin 继续消费十项矩阵输入、512 ID 顺序、三 seed、旧 64 梯度/叶值/矩及 MAC 来源。
六项新增输入只是三 ORIGINAL_WORDS 和三 numeric check，没有外部标签或新的参考求解。
三 ORIGINAL_WORDS 的精确 pin 与先前已完整读到的字值一致：
7103 a6640ab5e049f0cf9dcf635773f36cdf8f73cdc31a237ff128970bc79f31cc3b；
8207 3e189a7c17e005e6cf90d14fe2f60a2387c4d206815dd626cf73a340acfccca4；
9301 d430eea07fb0fdca721ecc56e81cbf8ffc62ee7fd4da3a9e9cc5d7c5892410ff。
本轮核了计划到上述既读原件及三个 checkpoint pin 的精确一致，没有重读/解码原 NPZ。
后继实际模型仍须核 checkpoint、全部 21 roles 和两段 bias；本字值阶段不能代替它。

## 保存后独验与实际步长

每 seed 从同一原 gzip prepare producer，再按固定 k=0..7 形成八份完整 form。
原 Calls 对每份保存、fsync、完整 JSON 回读；随后重新 prepare verifier，独立重读磁盘 form。
producer/verifier 不共享 prepared matrix，也不把保存 bounds 直接作为独立答案。
同一 gzip 字节可复用，但两次解析、48 次实际步扫描分别计费。

沿用已独审 robust_word_slot：精确 b+(2^-k/16)z、一次 RN-even、必要时最多一次朝原字内缩。
实际 s=最终保存字值−原字值；所有 H/R 包围、精确 p=g·s 与 p/4 从 s 重算。
未把 t 乘旧预测冒充实际步，没有重归一化 z 或修改八步格；零方向保留原负零。
单 g 系数 4096 位、共同分母 16384 位、返回/有向整数 32768 位门保留。
小核独审的 p/p4 小于 22000 位保守界与旧非 raw read_record 32768 位模式相容，不需放宽旧帽。

完整形成/验证仍可能 qualified=false。
已证违反为 reference_rejected，外包未能定号为 reference_bounds_unresolved；
IO/费用/位帽/close/deadline 异常为 incomplete，不冒充几何拒绝或原 q+ 不可改善。
study.passed 指固定协议完整分类，all_slots_qualified 另列；没有保证有限网格成功。

## 费用、保存与终态

实际 6 prepare+24 form+24 verify=54 API，正常完整输出 9 基本件+54 API 件=63。
每个完整 form/check 扫描 2048×96 项，五个注册标量/项；精确 p/p4、RN/nearest/nextafter、LCM、解析和 IO 分列。
六次 matrix prepare 共 1180224 系数；48 次 witness 消费共 4608 坐标。
保存证明读数 6432×2+3×4=12876；每 seed 的 96 次 Work.add 各两次 sub，加 gap 一次 sub，共 579 注册原语。
没有将这些窄计数称全部 Python/GCD/序列化或硬件工作。

ReadSet 十六输入首末 32 次，共 123010878 B，低于原 128 MiB；三 metadata 首末 1878284 B 另计 Book。
六矩阵 replay+一产品 replay，每流 128 MiB 数据及独立 1 B EOF 探针；正常七流返回上界 939524103 B。
这不是压缩输入字节或实际 CPU 数。Book 4000 reads/512 MiB，输出 192 MiB/64 件，metadata 8 MiB 保持。
word API JSON 新子帽 1 MiB 位于原通用 8 MiB 内；超帽只能 incomplete，不能删减为成功摘要。

WordCalls 先持久 reservation，完整/失败 observation 均保留；独验只消费实际保存回读字节。
lineage、prepare、reader.recheck 的 close 错单列并保留主错；全局错误停止后续 API/seed。
源/runtime 首末、最终库存、RESULT/MF 完整读回及 stdout 后 deadline 门沿用原入口。
晚于 RESULT 的收尾失败仍须由真实 H 非零/不完整阻止下游，不能单取中间 passed=true。

资格 H 300 s/1 GiB、work/final 240/280 s；actual H 900 s/4 GiB、work/final 840/880 s；CPU 100%。
这里只核预声明上限，没有资格或科学实际耗时结果。
原 H、原 exact LP 超位失败、旧来源和所有原负项不变。

## 十二项资格的静态范围

三完整路径：正例、2^53 原字抹去小步、真实 hard 零点积但向外包围未决。
四指定拒绝：末 root bound 篡改、p/4 篡改、RN 字篡改、k=8。
五原语：偶半途、奇半途一次内缩、负奇半途一次内缩、负零零方向、subnormal 半途归零。
合计 12 outcome；4 prepare+3 返回 form+3 返回 check+4 拒绝+5 原语=19 API。
完整 2048 行扫描为 8 次，含两个末字段篡改的晚拒；RN 篡改和 k=8 在扫描前拒。
完整文件 9 基本+QUALIFICATION+19 API=29，未漏最终 metadata。
只捕获指定 ValueError 类型/标签，先检查全局 deadline，cleanup 错不能算预期负例。
合成 witness 明示 fixture_only/无真实 H 来源；本独审没有执行其中任何例。

## 未由本包闭合的模型入口

仍须同步改 child/parent 对 compact slot 的 schema、精确 p/p4 消费及真实费用。
两段真实参数 copy、19 个其他 role 固定、失败恢复、24 槽分类与 first-five-pass 不能省略。
cache 只能要求实际启动 seed 的 origin，不得为填足三 seed 额外跑无资格候选。
原 root CE、quality、pixel、quarter-Armijo、actual mean MAC 五门不由本阶段更换。
固定 epsilon=1/512 的真实 robust 报告与五门及首过选择分开，不能事后据它重挑槽或用 USPS 调参。
Root 仍唯一发布与派发，真实资格和实际 word 阶段各自需要完整终态；本报告不提供执行授权。

文件完整读取身份及 patch 结果见 READ_IDENTITIES.json。
既有小核报告在同父目录 numeric_word_bridge_v1；本次没有重复执行数学。
