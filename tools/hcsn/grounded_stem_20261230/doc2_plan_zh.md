# Doc2Dial 迁移判据，首次读取前冻结

[IBM 的任务说明](https://research.ibm.com/publications/doc2dial-a-goal-oriented-document-grounded-dialogue-dataset)与[数据卡](https://huggingface.co/datasets/IBM/doc2dial/blob/main/README.md)，英语，CC BY 3.0。作者 Feng 等。使用[共享任务原始 v1.0.1](https://github.com/doc2dial/sharedtask-dialdoc2021/tree/7584ac0c1c617496d644f1ea34a6b812a5771539/data/doc2dial/v1.0.1)两个固定 Git 对象。来源、大小、Git 对象 ID 已在提取器中锁定。仅发布按文档分组的变换计数及评价，不发布原文、标签字符串、文档名称或对话标识。数据卡检索中出现 DMV 演示，预先把该领域从主验证中排除，训练仍使用官方训练集全部四领域。未打开原始数据 JSON。

## 调用与对照

1. 所有预测只用当前及历史角色文本。目标沿用 STAR 的 1 段和 3 段后续用户发言。记录文档分组但不向模型提供领域、文档名、回合总数、文档段落、行为标签或标准答案。验证与训练标识不交叠。训练按预先规定的 SHA256 顺序排列，前 512 初始化，随后 512 反馈，再分七个 350 对话的完整训练窗。使用相同 64 地址词法投影。训练不按分数挑选。保留全部 661 个官方验证样本的统计，整批只读，禁止反馈更新。
2. 验收一 source 是已经从真实 [520ed306 权重](star_isolated_zh.md)读出的 64 对 Q32 概率。经[隔离运行](star_stage_zh.md)逐一与源表核对。此路线不读取目标训练集进行参数更新。对照为 STAR 的 parent 累加和固定细分 8。固定 24 也报告。
3. 验收二 adaptive 在 Doc2Dial 上按 STAR 的四专家投票规则重新写入计数和偏好。对照为目标首批冻结、目标父表完整累加和目标固定细分 8。固定 24 同报。只参与评分的 JS 预测尚不计为物理装载。
4. 验收三 transfer 把源模型每个地址的预测当作 24 次等效观测的先验，使用全部目标训练计数，每项按 floor((24 q + 2³² x)/(24+n)) 写入。与不适配的 source、目标累加、目标固定 8、目标 adaptive 及改用源固定 8 的相同转移公式逐一比较。另报源父表同法转移。24 来自原有细分强度，未使用本次结果选择。
5. 每条候选在近远两个时域都必须严格降低 NLL、Brier，且 ECE 和错数不升，分别对所有对照成立。NLL 总量保留九位小数，Brier 与 ECE 先用整数累计再转实数，ECE 为十个等宽箱。分母相同，比较总量。按完整面板与基于角色文本整段精确去重面板分别判定，先前训练和较早验证均算已见。非 DMV 汇总、其中未见文档子集、各非 DMV 域三种范围均须通过。缺任一分母视为证据不足，整体不放行。另报见过的文档和含 DMV 的全集。任何一次通过只支持这一测量，不能直接取得发布、真实用户消费或 RSI 资格。

提取器只输出汇总。严格检查文档内顺序、域数、文档标识、角色和样本量，失败则保留诊断并在评分前锁定必要的格式更正。事前用虚构计数和对话结构走通两段脚本。

```sh
python3 -IB doc2_test.py > "$OUT/synthetic.json"
node doc2_score.cjs "$OUT/synthetic.json"
python3 -IB doc2_source.py "$ARCHIVE" > "$OUT/doc2.json"
node doc2_score.cjs "$OUT/doc2.json"
```
