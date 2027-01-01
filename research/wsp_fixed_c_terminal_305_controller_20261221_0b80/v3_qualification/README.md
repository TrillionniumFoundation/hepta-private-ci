# 固定 C 控制器 v3 与有界聚合资格

v3 修复跨世界 Fraction 聚合的位数、时间和输出预算问题。首次纯合成资格 **498/498 通过、exit 0**。真实 305 世界固定 C 科学任务尚未派发，不能把本项通过解释为真实收益或生产 NDU 改善。

完整说明见 [Hepta_FixedC_305_V3_Bounded_Aggregation_Qualification_20261221_0b80_ZH.md](Hepta_FixedC_305_V3_Bounded_Aggregation_Qualification_20261221_0b80_ZH.md)。

## 完整工件与可读投影

[Hepta_FixedC_305_V3_Bounded_Aggregation_Full_Qualification_20261221_0b80.private.zip](Hepta_FixedC_305_V3_Bounded_Aggregation_Full_Qualification_20261221_0b80.private.zip) 保留65个成员：完整v3源码、未执行资格v1、唯一执行资格v2、两份独审、原机械失败、START/END、完整498项原RESULT、全部原日志和来源记录。包184130字节，SHA256为 fb8e079016a2803359090085599bde257bc05b482f4a0ca5100f5387b2abdab9，所有成员已逐字核验。

本目录仅另列变更源码与审阅所需可读文件；完整依赖闭包以ZIP中的 source manifest 为准。publication/CHECKS.jsonl为原RESULT的498个check对象逐项转成JSONL的可读投影，顺序与值不变；publication/RESULT_SUMMARY.json省略checks并绑定原RESULT及JSONL身份。原RESULT原字SHA为3b26553e406714467da83ba808e18b162c2859ca6d3eb2414e71b77130cfed8a，保存在完整包中，不拿投影SHA冒充原始SHA。

已执行目录保留排他运行记录。新的复现应另立事件、记录来源和真实成本，不删除原锁或重跑同一事件来改结果。

## 固定范围

- 科学CODE.zip和entry等18份v2源原字保持；实际候选与风险预算不变。
- 四独立 law×baseline 的IID零增益拒绝例通过；162次门对照及人工305行统计均通过。
- 真实执行使用冻结GNU timeout KILL20、CPU10/11秒、AS256MiB、单核nice15。
- RESULT/END时间均为最终写盘前快照；工具wall单列，不充当完整CPU。
- 首个可选计时依赖检查失败发生于零科学启动之前，完整保留；批准机械修正后首次冻结资格通过。
- 旧Tomas UNKNOWN不解除、不重试、不释放资源。新的ROG只读路径查询SSH未确认也单独记录，不能当作科学任务已派发。

## Library

完整包：[Hepta_FixedC_305_V3_Bounded_Aggregation_Full_Qualification_20261221_0b80.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-62be89e938b0819194960069f895d829_8da960a3c0b48191a74898256d846263&account_id=personal)。

独立报告：[Hepta_FixedC_305_V3_Bounded_Aggregation_Qualification_20261221_0b80_ZH.md](https://chatgpt.com/library?file_id=libfile_fde3_f-767e549897808191a23eb21c2c9a6108_8da960a3c0b48191a74898256d846263&account_id=personal)。

原v2保留在commit948ed4d21abe2e5d83c4d46fea1b45608b3cc719的research/wsp_fixed_c_terminal_305_controller_20261221_0b80；其聚合缺陷没有被覆盖或抹去。
