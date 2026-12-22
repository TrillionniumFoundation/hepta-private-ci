# 305 世界缓存的数值生产者来源：静态核对

这份补充只读取源码、清单与既有失败记录，没有执行新的 Actor、hidden、拟合或DP。v1原失败不变；本轮不按case自适应选择后端，也不重新计算确认64。

## 来源表

| 缓存集合 | 世界 / 状态 | 实际完整 Actor 入口与头部算序 | 缓存转交路径 | 已核清单身份 |
| --- | ---: | --- | --- | --- |
| development177 + previous_validation64 | 241 / 105400 | epoch241/run.py → original_source/source/fresh_interfaces.py → vendor/original.py。原 NumpyPolicy.predict 的两个 `@` 保留，未应用 MM 改写。 | epoch241/output/*_FORWARD50 → six-arm/prepare241.py 字节复制 → 本轮 prepare_inputs.py 字节复制 | epoch241 OUTPUT_MANIFEST：790154 B，fa7bf574516727749a6139996ed1bd7e5e8228ad4420ab5cb96a3914feb9e3f8；六臂最终 CANDIDATE_INPUT_MANIFEST：9f796a544d41a68edc80acb7a879fc5261f004c7de341ed39e6b37fb43b8872d |
| new_confirmation64 | 64 / 28811 | fresh_actor.py → allowed_context.load_allowed(...).Actor。完整 NumpyPolicy 经 checked_replay.MM，头部 `@` 改成 checked_mm 显式乘积求和。 | confirm64/actor/*_FORWARD50 → 本轮 prepare_inputs.py 字节复制 | confirm64 CANDIDATE_INPUT_MANIFEST：96991d7f2187c2607735a7afdfa3e6416e3deb83536782c20c6657758d47f2db |

前241内部又包含development177的76984状态与前64的28416状态。全部305共134211状态。两部分使用同一E6 gzip模型SHA e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4，但没有同一执行算子树。

## 关键源码证据

| 文件 | SHA256 | 源级事实 |
| --- | --- | --- |
| epoch241/run.py | 595a60c202e3c948627e3b9bb93992ebb311560618b04e8ee214a8fab4e6be5b | `I=load_interfaces(...)` 后构造 `I.Actor(model)`；保存Q6、belief、logit、mass33、bank9的50字输出以及E6_X85。 |
| fresh_interfaces.py | 0929b489f76f7673cc2990d58b91a4ca57082a13dbc46e44636fb390cb7a91c1 | 使用原vendor/original.py的load_context返回Actor。 |
| vendor/original.py | 76932656db062610375356037a9dd131390ea1ec2ee8ab4022bc89e324eecc76 | 检查predict内恰好两个ast.MatMult；直接compile原类，没有调用MM变换。 |
| six-arm/prepare241.py | 4ac68c826e9dc55949a46c3a2f40efbf3aa9f0b7df3723c4ec98dbdad53be390 | 根据原OUTPUT_MANIFEST核验后复制E6/R3 forward与actions；不重算Actor。 |
| confirm64/fresh_actor.py | 2f0d95880df9c20ba664adc3db7f549eb5ec8b12754865473014b11748a34586 | 直接通过allowed_context.load_allowed返回的Actor生成新64的完整forward。 |
| confirm64/prepare_fresh.py | 2ea5b4cd0eba946f08c6016d88ce2225cd1f592b1506c6b21f562499dc0d188f | 逐字复制开发六臂的allowed_context.py等固定候选源。 |
| allowed_context.py | 36235e747a7b5992aee74e7909c346d17fceb6c4596b905e364fffbdbff600eb | 将checked_replay.MM传入joint_deploy的AST定义加载。 |
| checked_replay.py | d0922ab0c458d9d382e1f9c851c52731c4a71256870000862dbebf5d38366b24 | MM把MatMult改为checked_mm；2D×1D返回显式np.sum乘积，BLAS只作独立容差审核。 |
| joint_deploy.py | c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26 | 两边拥有相同原始源码字节，但实际加载变换不同。 |

完整原文件路径与字节身份保存在 PRODUCER_SOURCE_READBACK.json 及 producer_static_sources。所有源码仅静读，没有调用vendor的truth加载、采样或Actor入口。

## 对范围的修正

共享Python、NumPy及BLAS库文件哈希，不足以证明共享实际数学算序。v1使用checked_mm重建全部305缓存，从第一个前241 case的父out4逐字门开始失败，符合上述源级不一致；由于原失败没有保存不等字与行号，目前不对差异幅度或所有行作数值推断。

既有241与64的六臂评价仍各自在本事件固定数据、支付和协议下作matched比较。本补充不把它们的内部结果作废，但撤回“305统一Actor/数学producer”的合并表述。未来候选必须与对应组的baseline同kernel，跨kernel结论单列；不能按case任意切换后端来通过门限。

下一项只拟准备首个368状态case：两个固定头实现、同一缓存X85，各重建一次，记录public重建检查、preactivation/hidden/out原字、首不同行、动作以及实际profile和调用成本。它不是v1重跑，也不产教师目标或新权重；其执行仍需根审阅新的固定协议。
