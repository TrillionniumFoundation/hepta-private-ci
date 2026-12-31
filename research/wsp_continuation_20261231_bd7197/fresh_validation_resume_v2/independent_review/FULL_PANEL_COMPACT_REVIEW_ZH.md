# 完整固定面板：精简独审表

完整独审：813505 字节，SHA-256 `d71074b66cd5076937dfcf32889861573c6bbaab3c3b5f877a2bb5ab9bf295fe`。共 1536 条记录、768 个镜像对；每个家族为 256 条。表中为正确数 /256。本表复核保存分数的统计关系；数值资格由后续复合准入单独决定，生产采用为 0。

## Parent、旧控制与新候选，以及全部 12 门

| 家族 | 表示 | Parent | Old | New | 修复 | 回归 | 净变化 | 门槛 | 结果 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| static_iid | hcsn | 200 | 232 | 236 | 36 | 0 | 36 | 13 | 通过 |
| static_iid | ewma | 200 | 232 | 236 | 36 | 0 | 36 | 13 | 通过 |
| markov_iid | hcsn | 216 | 212 | 220 | 6 | 2 | 4 | -5 | 通过 |
| markov_iid | ewma | 216 | 214 | 220 | 6 | 2 | 4 | -5 | 通过 |
| forced_iid | hcsn | 244 | 238 | 242 | 2 | 4 | -2 | -5 | 通过 |
| forced_iid | ewma | 244 | 238 | 244 | 2 | 2 | 0 | -5 | 通过 |
| static_long_shift | hcsn | 184 | 234 | 230 | 48 | 2 | 46 | 13 | 通过 |
| static_long_shift | ewma | 184 | 232 | 232 | 50 | 2 | 48 | 13 | 通过 |
| markov_high_hazard | hcsn | 186 | 166 | 180 | 6 | 12 | -6 | -5 | 失败 |
| markov_high_hazard | ewma | 188 | 166 | 180 | 4 | 12 | -8 | -5 | 失败 |
| double_switch | hcsn | 246 | 246 | 250 | 6 | 2 | 4 | -5 | 通过 |
| double_switch | ewma | 246 | 246 | 252 | 6 | 0 | 6 | -5 | 通过 |

## 可用基线与特权诊断分列

“最强可用”是对原已声明基线的逐家族描述性比较，不把已知家族标签送给一个新选择器。

| 家族 | 最强可用无特权基线 | 正确数 | 特权 known-process Bayes |
|---|---|---:|---:|
| static_iid | majority | 253 | 253 |
| markov_iid | hcsn_fast, unknown_bayes, ewma_fast | 216 | 212 |
| forced_iid | hcsn_fast, ewma_fast | 244 | 256 |
| static_long_shift | majority | 254 | 254 |
| markov_high_hazard | last | 202 | 202 |
| double_switch | unknown_bayes | 250 | 256 |

### 全部无特权基线

| 方法 | static_iid | markov_iid | forced_iid | static_long_shift | markov_high_hazard | double_switch |
|---|---:|---:|---:|---:|---:|---:|
| hcsn_fast | 200 | 216 | 244 | 184 | 186 | 246 |
| hcsn_slow | 252 | 176 | 152 | 246 | 150 | 168 |
| hcsn_equal | 226 | 212 | 226 | 206 | 180 | 234 |
| clock_gate | 242 | 212 | 238 | 244 | 170 | 244 |
| unknown_bayes | 238 | 216 | 242 | 228 | 186 | 250 |
| ewma_fast | 200 | 216 | 244 | 184 | 188 | 246 |
| ewma_slow | 252 | 180 | 130 | 246 | 148 | 160 |
| last | 154 | 212 | 208 | 160 | 202 | 212 |
| majority | 253 | 156 | 0 | 254 | 144 | 123 |
| uniform | 128 | 128 | 128 | 128 | 128 | 128 |

## hcsn 的五种终端消融

单元格为正确数，括号内为相对该表示完整 New 的净变化。

| 消融 | static_iid | markov_iid | forced_iid | static_long_shift | markov_high_hazard | double_switch |
|---|---:|---:|---:|---:|---:|---:|
| erase_fast | 236 (+0) | 214 (-6) | 242 (+0) | 242 (+12) | 174 (-6) | 256 (+6) |
| erase_slow | 244 (+8) | 218 (-2) | 238 (-4) | 234 (+4) | 168 (-12) | 252 (+2) |
| erase_both | 246 (+10) | 214 (-6) | 242 (+0) | 246 (+16) | 166 (-14) | 256 (+6) |
| reset_belief | 178 (-58) | 202 (-18) | 168 (-74) | 170 (-60) | 180 (+0) | 172 (-78) |
| erase_both_reset_belief | 128 (-108) | 128 (-92) | 128 (-114) | 128 (-102) | 128 (-52) | 128 (-122) |

## ewma 的五种终端消融

单元格为正确数，括号内为相对该表示完整 New 的净变化。

| 消融 | static_iid | markov_iid | forced_iid | static_long_shift | markov_high_hazard | double_switch |
|---|---:|---:|---:|---:|---:|---:|
| erase_fast | 234 (-2) | 220 (+0) | 244 (+0) | 242 (+10) | 174 (-6) | 256 (+4) |
| erase_slow | 240 (+4) | 220 (+0) | 242 (-2) | 234 (+2) | 170 (-10) | 250 (-2) |
| erase_both | 246 (+10) | 216 (-4) | 240 (-4) | 244 (+12) | 168 (-12) | 252 (+0) |
| reset_belief | 186 (-50) | 204 (-16) | 166 (-78) | 168 (-64) | 180 (+0) | 176 (-76) |
| erase_both_reset_belief | 128 (-108) | 128 (-92) | 128 (-116) | 128 (-104) | 128 (-52) | 128 (-124) |

## 解释边界

高 hazard 的 HCSN 与 EWMA 两门分别净回归 6 和 8，均超出允许的净回归 5；其余十门通过。静态家族中，终端 erase_both 确实提高了保存面板上的正确数，但该操作只清除终端 HCSN/EWMA 状态特征，保留已经产生的观测历史和 belief。它不是全程删除状态之后重新执行动力学，也不是可直接采用的新模型。动态 high-hazard 的同一消融反而降低正确数，说明不能由静态改善推出全局删除有效。

这些消融仅定位可能的末端状态干扰及 belief 贡献，不能据此事后改候选、门槛或选择新的评价样本。known-process Bayes 使用真实生成参数，不能作为普通无特权系统可获得的信息。全部表格产生过程中新增模型、样本、随机数、LP 与 native 调用均为 0。
