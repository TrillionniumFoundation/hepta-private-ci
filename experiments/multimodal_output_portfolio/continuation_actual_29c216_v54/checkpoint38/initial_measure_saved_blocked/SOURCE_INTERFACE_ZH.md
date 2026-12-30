# 原字来源、字段与新检查的对应

## 固定原件

| 角色 | 固定来源 |
|---|---|
| 数学条件 | root `THEORY_ZH.md`，9436 B，SHA256 c4349af4f34c8711935923473d1b73eb19f477cecc0f46d5bc6e9e2b7678dc3d |
| 原 producer/完整 reader | f4 SOURCE_MANIFEST SHA256 f4cb89f7522f49060332c1ef4b922f842409444d7af86f7917549a2a9476a3ca |
| 原完整源码 ZIP | 4977410 B / 7030b4852ad4fbd5f9283049c88a2c527c46e00f04f7205f6da9b476a22ae85b，467 成员/4884208 展开字节 |
| V2 接口参照 | joint_target_free_saved_diagnostics_v2，MF 4eb211399a0d5702662006f42215500a5fcda42e1223da4483551649937b4957 |

V2 的 `td_fixed_mu` 会新建 96-bit 风险区间。此次没有调用它，也没有使用其尚未完成的 actual；选择根认可的完整 f4 路线。新报告的 own-policy 数据与 V2 的 `source_anchor.producer_saved_own_U`、`original_own_policy` 两行及 `cross_endpoint` 的 A/B/C 含义对应，但采用 f4 原保存的 72-bit enclosure，不冒称 V2 refined 区间。

## 原完整消费者已证明的前提

| 原完整模块 | 原已核内容 | 本次边界 |
|---|---|---|
| saved/jwr_pipeline.py | 全 retention、原 source/environment、native、ordinary J、joint rows、完整两个候选与选择 | 读取真实通过 RESULT 和四 normal；不重跑 verify |
| saved/jwr_value.py::endpoint/comparison | 两行 actual root、fees、row ACK、initial law、risk/U 与 comparison | 新 am_operands/am_bounds 逐 JSON 字段和原 entry 身份连接 |
| saved/jwr_risk.py::initial/decomposition | exact p、三 enclosure 的原平方不等式、共同 B、所有原区间 | 实际结果必须先由它所属原完整 reader 准入；新程序不 import 或 call |
| dependencies/W/saved/iwt_trust.py | 八 unit、6,144 原 F32 坐标、相同 owner/F/H/mask、gate ACK | 新 am_operands 再以纯整数词差重核，不调用旧函数 |

## 每个新操作数的原保存位置

| 新操作数 | 原 producer standalone 路径/字段 | 联接 |
|---|---|---|
| current U/两行/p | CURRENT.json → joint.value；RESULT.current_joint_endpoint | 两体一致，并与实际旧 reader RESULT.joint_endpoints.current 完整 U/rows/initial_law 相同 |
| trial U/两行/p | candidates/00.json 或 01.json → joint_endpoint.value | 等于 RESULT.attempts 对应整个候选；与旧 reader 对应 joint_endpoints 相同 |
| A/B/C | 候选 U_comparison.value.decomposition → old_U / fixed_old_nu_new_rows / new_U | old/new law 和 row vector 必须等于当前两 endpoint；A/C.value 必须等于原 U；B 使用原旧 p 和完整新两行 |
| 初始 e | endpoint.value.initial_law.e_f64le | 两行 projection_tickets.value.embedding_f64le_hex 首字；再接 raw_unit_pairs_f32le_hex[0] 的 unit 首字 |
| input drift | 候选 input_trust.value.unit_returns | 原八单元按 row/mode 排序；所有 6,144 差值和返回 max/L2 全等；gate/return/request ACK 顺序；旧 reader summary 全等 |
| ACK | evidence/INDEX.json.entries、evidence/entries/NNNNNN.json | 新检查完整 SHA/entry header/sequence/label/phase/run identity；typed payload 与 standalone value 的原等价性由已实际通过的旧 consumer 保证 |
| 原选择 | RESULT.selection/final_selected_owner/final_value_words/final_joint_endpoint 与 owners/SELECTION.json | 对原 reader selection/selected_owner/selected_paid_J_words/selected_joint_U 逐字段一致；新报告原样保留 |

本次不重新访问 old58b6、F 返回、环境树或 target provider 的当前外部路径。其完整来源关系作为这次实际原 reader 的既有准入前提，绑定全部原小件和原全档。不能把本包的字节复核称为一次新的全旧数值证明。

## 新源码职责

`am_admission` 负责双整档和 prior actual normal/source/receipt/result 连接；`am_operands` 负责完整当前/候选/ACK 身份与词差；`am_exact` 只做规范有理数和原词解码；`am_bounds` 负责新三式；`am_verify` 以不同等价表达式核新报告原字；`am_io` 负责界限和保全；`RUN_SAVED` 固定执行序列及零重放 import 边界。`MAKE_METADATA` 只装配真实 descriptor，不运行任何上述诊断函数。
