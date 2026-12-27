# 同一 HIA owner 的真实一字工件链

V8 原控制器 `1a29d94404b-d253-9f37` 权威 succeeded / exit 0，原 RESULT 为 `OWNED_HIA_ONE_WORD_RETAINED_CONTINUATION_COMPLETED`。实际完成1次inspect、1次patch、2次status、1次restore。没有再次evaluate、verify、emit、worker namespace创建、模型forward、训练或安装。

## 原来源与完整恢复

原评估仍是 `1a29d7377ac-161c-b`。原measurements只读job `1a29d8b3940-fcd7-1` 只经一次wait/read收齐9476字节报告，没有重发hia_read。规范化原请求、完整profile/catalog/worker/backend及全部7843字节measurements SHA均匹配。已有2142字节receipt直接复用；cost ledger首次读取3003字节。

客户端核4个实际返回字，映射一个F32字；Rust参数入口再次在内部认证同一retained evaluation owner。客户端摘要不是原生认证权限。实际来源为legacy_evaluation_entry_v1，不冒称selected release lease。

现有 `model.scorer.1.A`、shape `[4,768]`、index 0、文件偏移936，从 `89d712bd` 改为 `3174d1bd`。正向完整16364字节SHA为 `33b2c68e180a980cffa03667af8e76bac25bbccd278642b27b96daf65d7a7159`；逆工件完整SHA恢复为原 `4b519b1bd8c4939810ddf75eab341f0b9c61fcd990d5723762143db22599b306`。两者分别与冻结期望及原基线逐字相等。除936、937、938三个实际变化字节外，全文件、头部和其他tensor均相同。

## 失败、费用与资格边界

V6缺目录失败及V7同步读取拒绝保持原件。V7原控制器 `1a29d8b2579-d253-9ded` failed / exit 2，5.517747430130839秒、2次只读、0参数。V8只是按实际异步接口收尾原job，原request IDs和累计预算未重置。

V8实际9.63726107776165秒；三次已记录active driver wall合计66.94396499078721秒。该数不抹去控制器间闲置时间，也不代表全部搜索/基础设施成本。未知结果不自动重发。

本次只闭合一字来源、内部认证、不可变参数工件与完整逆工件机制。stored参数预算经过原生精确整数门；有效父权重BA与行为未评价。子集仍为 `UNQUALIFIED_PARTIAL_EDIT / NO_SCIENTIFIC_EVALUATION`，full_3072、quality、production均false，没有生产指针修改。

HIA执行数学核，Rust处理认证/不可变事务，Python处理驱动/收集；不能称整套系统已由HIA自举。后继完整3072写集须复用分页核与全写集成本owner，在一事务中预留前向和完整inverse，绑定全父对象、非编辑区、头部、shape和代际。catalog28673页/selector与本轮61325来源不同，旧owner/lease不可迁移。

source为实际驱动、未改验证器/stdio、协议和V7差异；执行仍需绑定的获准私有配置。报告/原回执保持原字，完整参数载荷只保留私有原件。本次公开整理新增远端、HIA、参数、模型调用均0。
