# 固定源码核查与待审交接

这是准备阶段记录，0次科学执行、0次新body forward。全部新源码只写在独立目录，不修改原publication_002、Git分支、模型参数或现有原生证据。

已完整阅读原 network.rs、data.rs、paired_profile_comparison.rs、PROTOCOL、INPUT_IDENTITIES、ARCHIVE_INPUT_VERIFICATION 和既有结果说明。确认：

1. 原 features为8维，读出10类；weights位置76+i*10+c，bias156+c；每类按i=0..7顺序累加。
2. 原预测首个最大值，非最后最大值；本参考相同。
3. paired CSV精确列顺序为6个前置字段、8个af、8个rf、10个al、10个rl。因此特征读取列14..21，独立原logit读取列32..41。
4. 此次只使用反射型rf/rl列；不把吸收与反射profile互换，也不重复原10498次body前向。
5. 原始CSV路径为execution_linux_001/{fit,development,official_test}.csv，输入目录为inputs/（不是inputs_001）。
6. 三CSV及原ID清单身份、166参数initializer、原模型和源模块均写入INPUT_PINS，不根据输出重新选择。
7. 所有目标与分bit规则在首次科学运行前固定；原logits/预测没有进入FeatureRow、make_encoder或allocate_bits的参数。
8. 参考接收端以Fraction计算compressed head；未来原生浮点解码不继承当前误差账本。

本次新文件：
- codec_core.py：数值合同、逐点误差预算、bit allocation、真实frame/payload、十二组合成控制。
- run_feature_codec.py：原字节检查、范围估计、3预定方案、先封存后oracle验证、完整费用与失败回执。
- run_owned_feature_codec.py：一次受界child、原输出新建、wall/文件门和自有进程回收。
- PROTOCOL.json / INPUT_PINS.json：目标、资源、数据和来源。
- METHOD_ZH.md：完整假设、舍入递推、量化证明、统计/性能边界。

待根独立审阅后才能首次执行。AST语法解析只检查源是否可解析，不导入或执行这些模块，不记为测试通过。首次运行即使margin回退多、净字节为负收益或原f64互操作失败，也保留原目标和全部结果，不放宽门。
