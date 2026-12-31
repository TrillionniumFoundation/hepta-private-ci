# ABCD 的两阶段评分协议

本程序只使用原始计数的聚合，不读取对话文本。固定的 [ABCD v1.1 上游](https://github.com/asappresearch/abcd/tree/6b8700ce67c6b37b062dd7a60abc76d7ef832a97) 和分割由独立提取器核验。评分器不导入此前语料、预测表或学习得到的先验。

## 预测阶段

输入顶层仅含 train 与 dev。train 是九个已完成窗口，含累计会话数 hi，第 1、2 个窗口各 512 段，其余七个窗口尽量等分，累计不超过 5632。dev 是两个窗口。每个窗口均有 full、distinct 两个 64×3 数组，列为位置数、近命中、远命中。程序检查近、远嵌套及去重前后计数的一致性。只用 train.full 拟合，dev.full 只做两窗联合审查。上游排序、去重和文本提取不在本模块中完成。

父表从手写十二个伪计数开始，按八类语境、四段进度合并，收缩强度依次为 16、24。子地址的四个候选为 fixed24、fixed8、fixed72 和父表 carry，两个视距共享偏好。每轮用原候选在随后已结束训练窗的精确 Brier 总量比较，两视距均严格更低得一票，均更高扣一票。每组不足 16 个位置时不投票。旧偏好乘 3/4 向零取整，再加两倍净票。平分按前述顺序选取，得到 adaptive。hold 保持首窗父表。

唯一主案由 fixed8 向 adaptive 投影。按[历史混合证明](history_cone_zh.md)同时要求两个开发窗的任意非负混合上，近、远的 NLL、Brier、十箱 ECE 分子、误判都不增加。共同步长和每地址步长依次试 4096、2048 至 1，以 4096 为分母。相同地址两个视距步长相同。仅有审查样本的地址可动。proposal 还须通过相对 carry 的同一证书。任一审查窗无有效位置、未产生真实改动或 carry 约束失败时拒绝并把 U 设为 fixed8。这里不对未来未知分布作保证。

另报告三条训练内锥门。coneAdaptive 是 carry 向 adaptive 的投影，coneFixed8 是 carry 向 fixed8 的投影，coneFrom8 是 fixed8 向 adaptive 的投影。firstTick 检查相对 fixed8 的第一整数步是否已经增加累计训练 Brier。其余对照不会替换主案。训练事件超过 65536 时仅作统计回放并标注 physicalCapacity 为假。未超过也只代表计数能容纳，没有执行实体写入。

## 绑定和评分

```bash
sha256sum -c abc_score.sha256
node abc_score.cjs selftest
node abc_score.cjs plan train_dev.json > plan.json
sha256sum plan.json
```

必须先独立存档预测文件及其原始字节 SHA-256，再提取测试聚合。计划内部的 trainingDigest 仅标记使用过的 hi 与 full 表，不能代替外部封存。测试输入为直接包含 full 和 distinct 的单个面板。用封存时已记录的摘要调用下式。

```bash
node abc_score.cjs score plan.json test.json "$SEALED_PLAN_SHA256"
```

命令行先核对计划摘要再打开测试文件。程序本身不能证明摘要登记的时间或保管者独立性。每个方案按近远输出 [NLL 总量，Brier 总量，ECE 分子，错数，Brier 精确 Q64 分子字符串]。NLL 取九位小数比较，Brier 比较整数分子。changes 记录概率改变和 0.5 分类翻转的位置数。passed 要求主案获准且测试 full 与 distinct 都非空，在两个视距上分别相对 carry 和 fixed8 严格降低 NLL、Brier，ECE 与错数均不增。alsoBeatsAdaptive 进一步要求相对未投影的 adaptive 也通过。两项只描述该分割的统计结果，不代表部署或自升级授权。
