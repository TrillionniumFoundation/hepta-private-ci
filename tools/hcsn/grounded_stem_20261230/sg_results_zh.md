# gSCAN 演示任务首测，主面板成功 755 次，尺寸拒答 594 次

[冻结方法](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d95353079e589a066c64e1082565e60e000d6448)后首次取演示包。整包传输曾断开，改用 GitHub 按三万行一段取 10 段，每段核对相同的 90c3f296f1b1d2f8640a80dcba138821559564c6 blob，用换行符拼接。原始文件 11,619,089 字节，末尾无额外换行。[预测承诺](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a70442550a480c2c02807781a8499a0d5798cbfe)提交并回读后才取目标位置与动作。数据为 Laura Ruis 等的 [Grounded SCAN 演示拆分](https://github.com/LauraRuis/groundedSCAN/tree/29d2247dff8f060f81910092a3bc01eef6874ff7/data/demo_dataset)，[MIT 许可](https://github.com/LauraRuis/groundedSCAN/blob/29d2247dff8f060f81910092a3bc01eef6874ff7/LICENSE)。只使用结构化状态，以下是 V8 结果。

[原判据](sg_protocol_zh.md)的相对比较通过，但**主面板联合成功率只有 55.97%**。演示 README 说没有尺寸修饰，实际 3,050 行中有 1,304 行触发尺寸拒答，其中主面板 594 行。所有拒答计失败，situational_2 有 108 行，全部失败。已支持的 755 行选对了目标，动作和终态都正确。没有零步到达、空转、越界或参考轨迹不一致。保留原始失败。

## 预注册对照

与前七个算术与 BBH 文件和三份 NLVR 原始输入按约定查重，重合为零。去掉训练和开发行后共 1,349 行，没有因重复再排除的记录。主面板和未见地图压力面板相同，不能作两次独立证据。全卷只有 14 个规范命令、一个动词 walk，复合命令 0，不能据此确认对推拉、复合指令和多种动词的能力。

|方法|正确绑定|到达|完整动作匹配|联合成功|空动作|动作总数|
|---|---:|---:|---:|---:|---:|---:|
|transfer|755|755|755|755|594|3920|
|lex|648|648|648|648|594|3699|
|noColor|491|491|491|491|594|3309|
|shift|306|306|306|306|839|2589|
|vertical|755|755|229|229|594|3756|
|idle|755|0|0|0|1349|0|
|direct|755|755|755|755|594|3920|

先垂直也能在相同行到达目标，526 个场景中终点相同而动作不同。动作匹配的增益来自显式写入作者约定。普通布尔逻辑与方向差的直接实现逐项一致。相对早期编号解，合取槽原样迁移后有 107 行改对，无改错。未显示表结构相较同规则的独立优势。

|拆分|总行数|含尺寸词|首测成功|最早编号解成功|
|---|---:|---:|---:|---:|
|adverb_1|0|0|0|0|
|adverb_2|0|0|0|0|
|contextual|0|0|0|0|
|dev|170|85|85|76|
|situational_1|450|190|260|225|
|situational_2|108|108|0|0|
|target_lengths|0|0|0|0|
|test|305|134|171|148|
|train|1531|625|906|781|
|visual|378|162|216|190|
|visual_easier|108|0|108|85|

## 事后核对

原编号对照与新表还有一个不同的端点槽，但首测从未查询该槽。只改第 7 行第 12 列、保持其他 127 个数位不变重放，逐条验证端点差异没有影响。多候选时同用最近者，列 12 由 3 改为 4 得 648→755。两者同用歧义拒答，得 569→755。详见[诊断](sg_diagnose.json)。

按[协议](sg_protocol_zh.md)准备私有原包和预测，设备双表读回须另行记录。

```sh
sha256sum -c sg_frozen.sha256
sha256sum -c sg_seal.sha256
sha256sum -c sg_results.sha256
cmp "$B" sg_seal.json
node sg_score.cjs "$Y" "$P" "$B" "$N" "$T" "$H" "$G" "$S" "$A" "$EN" "$ZH" "$C" "$R" | cmp - sg_results.json
node sg_diagnose.cjs "$Y" "$P" | cmp - sg_diagnose.json
```
