# 保存字值与逐行接线的独立静态审阅

## 结论

本轮两件新模块及其固定依赖的限定审阅未发现确定阻断。已完整读取并首末核对 14 个文件、88,100 B，全文/长度/SHA256 均相同。没有导入、AST、执行候选、读取活动科学输出或运行模型、AD、LP、exp/log、H、Git。
结论不包括尚未提交的外层 H 准入、文件 IO/解压/最终收尾、实际原件 pin 或有限资格。当前 SOURCE_BINDINGS 的 actual_original_H=null 保持真实，不能把本报告当执行成功。

## 本批身份与兼容来源

| 文件 | 字节 | SHA256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 692 | b29c65219f5c017273a8e728060fb6db5840f7d0903c85ca8ffe4edd7c153690 |
| saved_error_words.py | 5247 | 86192af7cc7fa543d915aa16b4c1bda6c7bebe26b9dec0ca7a1651cff2b96692 |
| saved_error_rows.py | 14688 | fc1d10ead0f5cb2f89df006fa10a89d0b1ec2d9eb85a64da5c3542436fc9b816 |
| EXTRACTION_ZH.md | 2511 | 9e8ed2c617cd9ce70642c4f3794398d71c4fd0d56a2c9785766da8c5bbbb53cc |
| SOURCE_BINDINGS.json | 780 | e8786b02eaaf2cf4444fc60da2f2655853f8084d7521785e03cc7e9cf01d4b74 |

兼容核对使用原 vertex_lp_fields、robust_word_slot、e96_staged_decision、e96_saved_rows、staged_metrics、row_metrics，以及本轮已独审的三个小核。全部准确路径见 READ_IDENTITIES.json。
原 ORDER 确为两个块描述：theta.image_refiner__2__bias[64]、theta.image_refiner__0__bias[32]；不是 96 个坐标名字。本批没有凭空改写原格式。

## 原字值与实际位移

exact_word 只用规范 hex 的整数部分、13 个十六进制尾数字和指数构成精确有理值，不调用 float.fromhex、RN 或 nextafter。
正常数按 m·2^(exponent−52) 解析；非零 subnormal 限定 head=0、exponent=−1022；规范正负零仅允许 0x0.0p+0 的带符号形式。有限范围、规范指数、长度及零规则均明确。
consume 核 r=1/16、t=2^(−k)、k=0..7、实际原 64+32 两块和完整 96 项方向/位移。s 由 proposed−original 精确得到；u=rtz；e=s−u。不把理想 u 当实际 s。
z=0 时要求 proposed、rounded 和 original 字符串相同，保留 signed zero 身份；非零坐标没有声称在此重新验证 RN 或一次向内修正。该部分仍依赖原完整 word form/check 与来源绑定。
全部 1536 hard 上界≤0、512 root 下界>0、原 p>0 与精确 p/4 均消费；这些是已保存证据核对，不是重新计算 2048 个矩阵积。
原 p 的执行准入曾允许更宽位界；本诊断明确采用 8192 位消费 profile。超过该 profile 必须 unresolved/incomplete，不得删去该 trial 或把结果解释为科学拒绝。
没有完整 g 输入，g_dot_rounding_error 保持 null；未用保存 p 反推不存在的 g。

## 完整行、角色与 CE 接线

每个 Fold 固定 512 个唯一整数 ID；add 按下一个 input_index 消费，完成后不允许追加，finish 必须正好 512 行且不可重复。
原物理 TRACE 的 root_mixture_row_moments、qplus_CE、paired_CE_gain 均保持 None/not_evaluated；不能从物理 TRACE 的空值推断后续独立 CE 没有执行。
只有 enabled 时才接 CE_TRACE。两流的 seed/index/identifier/两个 role 完全对齐，CE endpoints 的两个 payload 与原物理 staged_CE_payload 逐类型相等。
每份 payload 明确 reward=2560 B、numerators=10240 B、规范 SHA256。此处只核已保存 pin 的一致；不重新读取原数组。真实原父端完整 NPZ/payload 验证必须由后继入口准入。
CE 未评时 ce 必须为 None，两个 CE 负行集合保持 None，不能写为空列表或零。已评时必须保留正 moment 下端、两端完整 CE 区间、配对 gain 及两种 CE 负标志。
每行五个 cheap 值和 paired 差均重新作精确 dyadic 核对；quality/correct/pixel∈[0,1]、路径 MAC∈[6080,14496]、reward≤quality，与原评分和叶语义一致。
所有 cheap/CE 负行保留 input_index 和 identifier。TV 与 changed_image_slots 仅作为已保存量消费，明确不在本阶段重建 law、图像或 TV。
每行 paired MAC 仍执行已审 141 节点窄恒等式与归一化投影；后续平均只累加公共网格整数，没有跨行异分母之和。

## 原均值、三门与五门

finish 完整核两角色五个均值、五个 mean_delta、integer_MAC_identity_verified 与 mean_integer_MAC_delta。
三个 cheap 门决定原 CE 是否执行；不能因某行失败提前代替平均门，也不能用新 epsilon 结果改变原流程。
原 root moment 由逐行保存区间按原求和/除 512 的向外规则复折叠；conditional gain 另行同规则求均值。两者不混用。
原 root CE 只消费已保存区间并核原差，不新增 log。其与 moment 的可信联系仍来自原已闭合求值图；新 decompose 只给合法包含关系。
SUMMARY 的 independent_acceptance_checks 是旧三门；DECISION 的 checks 是原五门。代码分别核对，Armijo 使用 actual p/4，strict root 使用 gain.lo>0。
accepted、disposition、rejected_by、check_evaluation、actual_root_gain 和四个不外推声明均与原 DECISION 核对。cheap 拒绝时两个 expensive 值为 None。
新的 robust 四条件诊断独立返回；old_acceptance_or_selection_changed=false 不表示此模块自己重验了整份 SEARCH/首过记录，那个全局任务仍属于后继来源入口。

## 手核标量上界

以下是成功路径保守上界，不运行任何案例；abs 计入可能的负值支路，原零/早拒分支只会减少消费。列含被调用小核，但不含外部文件解析、来源准入或额外重复 Fold。

| 调用 | Fraction 返回 | integer_operations | input_integer_checks |
|---|---:|---:|---:|
| exact_word，单个有限非零字最大路径 | 1 | 3 | 5 |
| consume，完整 96 字/2048 bounds | 5066 | 577 | 18141 |
| Fold.__init__，含 consume | 5077 | 577 | 18163 |
| Fold.add，单行 CE 未评 | 217 | 1326 | 2766 |
| Fold.add，单行 CE 已评 | 217 | 1328 | 2778 |
| Fold.finish，CE 未评 | 1597 | 0 | 84 |
| Fold.finish，CE 已评 | 2662 | 11275 | 13445 |

据此，每个 512 行 trial 在已评 CE 的保守路径为 118843 / 691788 / 1453944；24 个 trial 单次完整 Fold 上界为 2852232 / 16602912 / 34894656。
这些分项低于三个原全局帽，但尚未覆盖最终入口的全部解析/资格调用；尤其不能把两次完整数学 Fold 当作纯字节首末复读。完整调用次数须在薄入口预算中明确。

## 保留的边界

1. 原 H 非零、缺件、未关闭流、预算越界不能被此模块的局部 finish 替换为全局成功。
2. 原字段类型/有序区间/正 moment 的解析不能以浮点容差代替；需要显式保留需外层捕获的 need/checkpoint 首错。
3. 实际原件、源/输入/runtime 与父子关闭记录尚未接入本批；没有读取正在运行的 science_run_v1 来提前补值。
4. 此诊断只重新核保存字和有理算术，没有生成新的模型端点、候选、梯度或选择。所有实际效果结论须等 Root 唯一派发并读取完整结果。

本限定审阅没有新增需要修改这两模块的确定问题；薄入口到位后仍须继续独立核查上述来源和预算出口。
