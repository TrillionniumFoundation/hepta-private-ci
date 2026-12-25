# 纯内点 alpha=0：stdlib 字值阶段实际结果限定独审

## 结论与读取范围

在本报告列明的完整读取范围内，未发现确定的来源、保存字值、API 顺序、计量或终态分类阻断。三份新 alpha=0 证书均保留原 2048 参考约束；24 个小检查均为 word_reference_qualified。这个结论是固定参考行与 binary64 字值阶段的资格，不是实际 q+ 端点、像素或 MAC 改善。

实际结果根：/home/qian-qi/.cache/ndu-e96-pure-interior-stdlib-word-result-282018167c22-v1。本次完整读取该根 40/66 件、2,850,076 B：RESULT、MANIFEST、3 大内点检查、24 小字值检查、6 producer/verifier matrix 记录、AUTHORIZATION_COPY、SOURCE_BEFORE/AFTER、RUNTIME_BEFORE/AFTER。另完整读取 3 个固定 ORIGINAL_WORDS（8,166 B）及 vertex_lp_fields.py（3,295 B），合计 44 件、2,861,537 B。

没有读取 24 个大 form JSON，也没有读取或解压 EVENTS/RESERVATIONS 两个 gzip；没有复算原 2048 行矩阵乘积、解码 NPZ、重做候选形成或运行模型/AD/LP/exp/log。已读取小件 40 件首末全文、SHA 与 version 相同；4 个大件首次全分片、完整 EOF、整档 SHA 校验，末次 file_info 的整档 SHA/长度/version 相同。每件方法与精确身份在 READ_IDENTITIES.json。

Root 提供的实际 H：1a2a9ce605a-d253-20178；digest d6b59ac160ba2333af52f7194dfe1f2ff87839714f15e3784634ff355d85574d；exit 0、complete/durable/terminal confirmed、双 EOF；墙钟约 79.377 s。本审没有另发或轮询 H，该控制面事实与本审独立完整读取的业务原件范围分开。

## 三份新证书：保存区间的精确复核

三份 S{seed}_pure_interior_check.json 均为 interior_certified_only、alpha=0/1、单次候选扫描；positive_direction_verified、verified_witness_all_2048_original_rows、original_rational_rows_preserved 均真；primary_proposal_used、copied_old_mixed_gap、reference_optimality_claimed 均假。各自 source_interior_proposal 与原 INPUT_PLAN 中对应已保存 I 提案的完整 pin 相同。

按固定 vertex_lp_fields.py 的顺序，前 512 行为 negative_quality_delta，接着 512 行 pixel_delta，再 512 行 MAC_delta，最后 512 行为严格 root 行。独立逐项比较全部保存的 lo/hi：三 seed 共 6,144 条约束区间均 lo≤hi；每 seed 1,536 个 hard 上端严格小于 0，512 个 root 下端严格大于 0；最大 hard 上端、最小 root 下端与 observation.scans[0] 精确相等。此为保存区间一致性复核，不是再次计算区间所包围的点积。

下表使用单位盒方向 z_I（||z_I||∞=1）；hard 栏是各 512 行中 min(-hi)，root 栏是 min(lo)，均为可比较的同类参考量。三种 hard 栏的单位不同，不能把其数值合并当作无量纲共同裕量。各列的精确十六进制有理数、达到最小值的零基 vertex_index 和原矩阵 record 编号均随 READ_IDENTITIES 保存；十进制仅用于展示。

| seed | quality 参考裕量 | pixel 参考裕量 | MAC 参考裕量 | root 参考最小下界 | 均匀 g·z_I 下界 |
|---:|---:|---:|---:|---:|---:|
| 7103 | 1.0068104004e-6 | 4.3283927820e-7 | 1.1080685522e-4 | 5.4104909774e-8 | 6.1141666045e-8 |
| 8207 | 7.1933854535e-7 | 1.0366548560e-7 | 5.1333884185e-5 | 2.5065373137e-8 | 3.7253928181e-8 |
| 9301 | 1.0704730663e-6 | 4.1969819108e-7 | 1.0744273692e-4 | 5.2462273886e-8 | 5.6855625338e-8 |

最小值所在 vertex_index：quality 分别 503/503/38，pixel 为 153/304/153，MAC 为 472/73/472，root 为 296/101/231；这些索引沿已固定的 512 输入顺序，不在本审臆造新的输入标签。三个方向都触及单位盒边界，分别 60/67/57 个坐标绝对值为 1；“纯内点”指 hard/root 参考不等式的严格性，不代表盒约束的几何内点。

独立复核 closed_root_upper − uniform_root_lower == objective_gap_upper。三个上界约为 5.4555335053e−6、7.3619281379e−6、4.4519946067e−6，间隙均严格正；该上界是原闭参考问题的零对偶乘子界，不是精确最优证明，也没有复制旧 mixed 提案的 gap。

## 24 个实际字值槽

对三份固定 ORIGINAL_WORDS 的 old_bias_hex[64] 与 new_bias_hex[32]，逐字解析有限 binary64 的十六进制值；只以精确 dyadic 算术减去 24 个已保存小 check 的 partial_words.proposed[96]。没有调用浮点舍入器或形成新槽。

| k | 每个 seed 的实际 ||s||∞（精确） | 十进制 |
|---:|---:|---:|
| 0 | 1/16 | 0.0625 |
| 1 | 1/32 | 0.03125 |
| 2 | 1/64 | 0.015625 |
| 3 | 1/128 | 0.0078125 |
| 4 | 1/256 | 0.00390625 |
| 5 | 1/512 | 0.001953125 |
| 6 | 1/1024 | 0.0009765625 |
| 7 | 1/2048 | 0.00048828125 |

全部 24 槽恰好达到预声明半径 2^(−4−k)，每槽 96 个坐标均与原 checkpoint 字值不同。三个 seed 的独立 check inward 索引总数为 20/25/25；加上 producer 的同项工作，账本 inward attempted=returned=140。round 和 nearest 各 2,304，不能把 producer 与 checker 的重复计量说成 140 个不同参数改动。

全部小 check 的 seed/k、qualified、reference_status、complete、independent_full_2048_rows、source_form 均与 study、API 输出 pin 和 MANIFEST 相接，且 actual_endpoints_evaluated=false。小 check 不保存全部逐行 bound 或完整 p/4；本审未读 24 大 form，故不声称独立复核了每槽完整 p/4 和 2,048 个实际 s 点积。后续物理入口须消费同一完整 form/check、原始字值和来源，不能用本表半径或 alpha=0 的理想缩放裕量替代实际 s 的完整证明。

## API、来源、runtime 与失败边界

固定调用顺序逐 seed 为：1 次新 interior_reference_check，1 次 producer matrix，k0…7 的 8 次 form，1 次 verifier matrix，再 k0…7 的 8 次 check；每 seed 19 次，共 57 次。57 个 output_file 唯一，全部 attempted/returned/saved 真，输出 pin 与 MANIFEST 相等；实际完整读过的 33 个 API 结果 observation 与 RESULT.word_API_observations 逐字段相等，57 个 compact observation 都是对应完整 observation 的准确投影。

三 seed 均完整，24 槽无删选、无 not_run、无 unresolved；study.seed_outcomes 与 progress.seed_outcomes 相同，failure=null、active_observation=null、cleanup_failures=[]。本次不涉及首过后停的物理搜索：这里是固定全 24 个字值槽形成/验证；后续模型 Search 仍必须按原固定顺序与首过规则。

19 个固定输入首末两遍恰 38 读、124,797,928 B，与 INPUT_PLAN 每个 bytes/SHA 相同。三份 ORIGINAL_WORDS 的 STEP600 pins、64/32 role 信息和原字值保持；本审实际另读三个小原件确认其 pin。原 numeric H/manifest/result/products 与三份 interior proposal 的 lineage 保留，6,432 个旧产品仅属来源证明，新增 alpha=0 三证书不是旧 mixed 检查的改名。

完整 SOURCE_BEFORE 与 SOURCE_AFTER 字节相同，含 143 个业务文件 pin 与 10 个仅元数据控制条目；本审没有打开任何 .hepta 控制载荷。完整 RUNTIME_BEFORE/AFTER 字节相同，158 文件与固定 27,507 B / 990268d3a715d13303127cdc29367a21e3afb6831ece3e76ae5635d16defd50e profile 逐项相等，Python 3.14.4。实际加载模块/文件映射全部落在声明集合内，没有 NumPy、Torch、模型或数值求解器模块。

初次 runtime snapshot 位于业务模块 import 前，含 69 个文件模块；随后 modules_before 与 modules_after 都是相同的 96 项。初次 69 项是后者同路径子集，新增 27 项由固定导入顺序解释；不能误把不同阶段的模块集合要求相等。两次 maps 读都有明确 EOF，合计 6 个 read 调用、请求 24,576 B、返回 12,933 B，11 个映射文件均属于 158 profile。

AUTH 明确只授权 actual word stage，model_or_AD_authorized=false，11 份 source publication 绑定与原 12-case/19-API word 数学资格在保存结果中逐项保留。资格字段明确 new_caller_qualification_claimed=false；本次 stdlib caller 的成功不把原资格重新包装为新 caller 资格，也不把缺失旧 venv 的 H127 改成成功。

## 实际费用与完整输出

| 范围 | 保存的实际值 |
|---|---:|
| 57 API registered scalar attempted / returned | 50,188,083 / 50,188,083 |
| 57 API checked_values / parsed_records | 72,048,867 / 1,774,944 |
| directed term products / shifts / floor divisions | 各 10,027,584 |
| LCM attempted / returned | 576 / 576 |
| 最大 checked directed integer / Fraction 位数 | 3,876 / 3,734 |
| 独立旧来源 join scalar attempted / returned | 579 / 579 |
| 独立旧来源 join checked_values / parsed_records | 13,746 / 12,876 |
| 新模型 / AD / LP / 字典初始化 / pivot | 全部 0 |
| API CPU / API wall 累计 | 77.791935135 s / 78.479823583 s |
| RESULT 写入前整个脚本 CPU / wall | 78.317152388 s / 79.35807035095058 s |

上述 scalar、checked、整数、word、LCM 计数按原不同登记范围分别汇总；不是 Python 全操作或压缩/GCD/IO 的总代价。来源 join 与 57 API 合计 registered scalar 为 50,188,662，不能漏掉前者，也不能把同一费用再重复计入。

普通固定数据读取 124,797,928 B；owner metadata 716 次完整关闭、返回 93,127,343 B；另两项 bootstrap 返回 13,132 B，maps 返回 12,933 B。10 个 gzip API 流保存记录为全部 EOF/closed、无错误，合计返回解压字节 492,843,029；其中 9 次完整矩阵回放各 2,049 行，旧产品流 6,432 行。本审未解压这些流，所列是 RESULT 中逐流账本的内部一致性核对；不能把解压返回量冒称额外磁盘读取。

metadata 仍在原 512 MiB/4,000 次范围内，maps 事先预约 2,097,154 B 与 2 次文件尝试；普通 metadata 子额度 534,773,758 B / 3,998 次。单 API 16,384 输入位帽、32,768 返回/定向整数位帽及低于 1,000,000 normal scalar 门均保留。源合同 H900s、work840s/final880s、4GiB、CPU100、最终192MiB/68件；本报告不把 before_RESULT 时间当作最终 H 时间。

MANIFEST 65 成员加自身共 66 件、15,976,958 B。保存计量精确相接：LPOutput 14,962,196 + 五个 metadata 123,370 + RESULT 883,879 + MANIFEST 7,513 = 15,976,958 B。LPOutput 计数涵盖它管理的 JSON 与压缩流；不是说全 14,962,196 B 都是 gzip。两流在保存账本中 closed，output.errors=[]；原 gzip 的完整字节由 Root 归档，本审未重复读取。

## 后续物理端点可使用的边界

可以把这组固定三 seed × 八槽作为参考字值资格输入，前提是后继显式准入同一 66 件来源中的完整 witness/form/check 与 checkpoint、原 96 字映射、真实 p/4，保留所有机器资格结果和实际 first-feasible 顺序。新恢复的物理 Python/Torch/runtime 仍需自己的真实身份与入口准入；本次 stdlib 158 profile 不证明旧物理 runtime 已恢复。

每个实际端点仍须独立满足原 root CE 严格增加、mean quality 不减、mean pixel error 不增、quarter Armijo、actual expected path MAC 不增五门。若声明 epsilon=1/512 的鲁棒实际可行性，还须完整同权重 512 顶点/保存 moment 与 hard 差分检查；参考线性严格性不控制非线性余项、F64 评价差异或整数 q+ 的阶梯变化。未评价、失败、未决都不得凭本次三份正证书改成接受。

本次只有读取、已保存数值的精确比较/减法/整数汇总及新审计文档写入。无 H、SMT、AST、import、Git、provider、模型、AD、LP 或 exp/log 执行。
