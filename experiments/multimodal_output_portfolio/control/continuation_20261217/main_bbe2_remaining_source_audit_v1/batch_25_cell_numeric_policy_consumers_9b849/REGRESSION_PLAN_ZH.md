# B25 普通回归与证据缺口

以下仅是设计和源码覆盖核对，未执行项目或测试。

## F25-01：同一种 bundle mode 的四字段一致性

复用原 split fixture 和公开 validate_plan/validate，覆盖 base、organ adapter、cell adapter、head 的 sibling digest 同/异值；SharedImmutable 要求同值，非共享模式保留现行结果；错误 label 要对应部件。必须同时保留 child 集合、兼容性引用、state/ports、评估引用和 generation 检查。无需增加依赖或放松 owner 权限。静态建议见 FUNCTIONAL_FIX_DESIGNS_ZH.md。

## 数值 ABI 到实际 head 的普通 roundtrip

已有数值转换测试覆盖 signed ties-to-even、toward-zero、边界、注册身份和误差界。后续真实 head 集成应将 source/target profile、单位与 normalization 绑定到实际载入的参数和特征；转换前后分别按各自精确值解释，不能只比较 raw bits。误差界是量化正确性，不是生成质量、NDU 增益或全局最优性。现有测试本次未运行。

## supplied score 与真实模型结果分开验收

产品策略 fixture 的一个手工候选和人工 calibration/OOD 值，可以检查 prepare/commit 与当前 pin，不足以检验 scorer 计算。新增集成需要由固定合法的小模型实际 forward 产生候选值，然后让原 owner 消费其结果；若因配置缺失而停止，应保留未完成，不能退回手工评分仍称模型链通过。绑定同一个 numerical weight blob、feature profile、candidate order 和输出身份。

## 冷恢复需要检查正确对象

继续保留 ledger、prompt dispatch、queue replay 的既有正常 cold reopen 用例。数值训练闭环另需验证“更新后的实际参数字节→persist→全新 loader→实际 forward”，并覆盖 optimizer/recurrent 状态按各自合同恢复或明确 Reset。不能把 durable Decision 一条记录、RunStart 语义输入、checkpoint digest 或已有旧模型读取当作新训练完成。

## 持久状态与 owner 当前视图

沿原身份完成 reconcile，保留已存在的 NotDispatched / Indeterminate / terminal 区别；资格、撤销、generation 和租约边界不因回归方便而改变。所有新增正常测试由 ROOT 在隔离副本按仓库 `just test` 与必要的 `just fmt` 入口运行。B25 没有执行网络、故障复现、项目源码、科学或 native 程序。

## 下批源码范围

固定 NEXT_SCOPE_PLAN 的 50 个未读原路径、597,992 字节，主要覆盖 neuron 数值/稀疏更新/checkpoint 回归、inference 与 canonical consumer 回归、剩余 Agentd automation/effect/recovery 和 native gateway。41 个测试/测试支持文件、9 个实现文件。全部身份准备为零语义信用；后续逐文件全文读完才可计入。
