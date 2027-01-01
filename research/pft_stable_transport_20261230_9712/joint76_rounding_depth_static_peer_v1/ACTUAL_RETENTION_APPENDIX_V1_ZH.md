# Depth8 唯一实际：原件留存核对附录 V1

本附录只读取 Root 已保存的唯一实际原件，解析 JSON 元数据、检查字节身份、字段完整性和已存计数；没有再次调用生产核、计算界/深度/商、解析科学 BigInt 或重新验证数值方程。静态 peer tree 为 0227308640e70de7396fcdc53051a4cf6a03ecb0。

## 原件身份

实际 tree b595a01b4762fadc57daea2edf318bda311b50a9，目录 joint76_rounding_depth_v1/actual_v1：

| 文件 | blob | 字节 | SHA-256 |
|---|---|---:|---|
| RESULTS.private.json | edcd1d85eb67f2e79e180d7bed01a7d0035c4ded | 88734 | 91f1a5b30909a0f9c898aae5beb38473b9573d20c35eb66bfe4648095c0911f4 |
| INVOCATION_RECEIPT.json | bbc2dc6ea8e71f784f714f1363fe57e3fe25e4e7 | 658 | 984ab453330bcf3c1f547d3701506cbe641c7ec93c1dd359d926a92a8d5895eb |

两件均由 Git 完整取回。结果等于 compact JSON 加一个末尾 LF，88734B 小于131072B；receipt 的结果长度/SHA与实际文字匹配。receipt 绑定原 core blob1c9eacff…、20087B/e9b9ca8c…及原source tree，无新源替换。

## 记录结果与边界

保存状态 conditional_depth8_protection_sufficient；h8保护192/192、共同 h_max=48。三个64列已存h_max矩阵都在48..128，包含48；此处只核已有记录之间一致，没有重算floor或最小值。

全部228个h8分子和共同分母(16777208)×2^298完整。192个见证含row/原76列column、A/C/floor_quotient/Euclidean remainder/h_max。保护顺序为每行old32后exposed32，teacher12列跳过，文字规范且h_max与矩阵对应。数值方程的通过由Root唯一实际执行及已审源码支持，本附录未再做数值验证。

旧h128仍not_established、0/192，legacy_result_rewritten=false。228分子/1分母缩放身份检查记为完成；继承456防溢出与noDAZ为true。实际kernel深度/native/body/hidden/outside/teacher margin/argmax/EOS验证均false，teacher迁移未执行。192/192只是预先固定深度合同下的充分界，不是新native结果，也非新留出或总体保证。

## 计数与费用

84项元数据留存核对全部通过。原trace保存：
- 1次check，attempted/returned/validated皆1，正常output终态。
- 2次SHA、114596逻辑输入字节、2次JSON；四类各228整数，共912。
- 主要动作attempted/admitted/returned/validated皆5172，by_kind之和一致；对应4980+0×2+192。
- 192个Euclid阶段、192最大点/后继、三套各192的h8检查；负余数调整0。这个实例没有覆盖负余数分支，其正确性来自源码静态证明，不能写成实际已覆盖。
- dot/F32/RNE/solver/model/NPZ/file读的本核计数为0。

receipt记1次compile、factory、core的attempted/returned，无自动重试。Date.now为140ms，CPU/RSS为null；Root另报告函数工具观察0.4s，该值不在此658B receipt中，也不是CPU或完整进程计量。本附录不补造OS费用。

结论：完整原结果/见证/trace已保留且内部元数据一致，无新增留存缺口；没有重跑科学或改写旧失败。仅新增未引用peer产物，ref更新由Root负责。
