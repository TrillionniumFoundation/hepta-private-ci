# Laya 配对评价准备与真实数据盘点

此目录含一个冻结后重放的 PRICE7 评价内核、真实目录元数据的有界盘点、以及合成接口资格。没有实际新 Laya holdout、GPU 前向或质量通过结论。

最终执行源码是根目录的 `paired_price_replay.py`。`FINAL_QUALIFICATION.public.json` 绑定该源及两个资格脚本：33 项函数合同检查、4 个真实 CLI 子进程检查全部通过。四个 CLI 分别验证冻结文件、直接消费同一文件评分、冻结阶段拒绝质量路径、评分阶段拒绝不同冻结源码。只有四条合成记录，没有真实市场输入或模型执行。

第一、第二轮合成检查及其准确旧源保存在 `qualification_v1_sources` 和 `qualification_v2_sources`，避免给旧结果绑定新源。最终版本在静态检查中修正了 CLI 冻结文件含计时外包而评分入口直接期望内部对象的问题；该修正发生在首次 CLI 资格之前。字段名称也明确为该任务实际使用的参数字节，避免把 PRICE 不调用的缺失 ACT 参数错误地制造成 PRICE 的前置条件。

## 使用顺序

真实提取器、曝光完整性、拟合结束时刻和任务调用图的外部证据通过审查后，先形成具体的协议和只含身份的数据文件。示例命令只是接口用法，不是执行准入：

```bash
python3 -B paired_price_replay.py freeze \
  --protocol protocol.private.json \
  --corpus identity_corpus.private.json \
  --exposures full_exposures.private.json \
  --out frozen_pairs.private.json

python3 -B paired_price_replay.py score \
  --protocol protocol.private.json \
  --frozen frozen_pairs.private.json \
  --labels frozen_labels.private.json \
  --receipts paired_receipts.private.json \
  --out paired_replay.private.json
```

两个输出都以独占创建写入，已经存在的结果不会覆盖。CPU 和 wall 计时放在语义结果外层，冻结身份不受计时变化影响。最终评分必须来自同一个冻结源码 SHA；任何真实数据或规则修改都应另立协议，不覆盖旧结果。

数据来源缺口和允许结论见 `AVAILABILITY_ZH.md`，完整合同见 `PROTOCOL_ZH.md`。本程序不负责 GPU 准入，不提供新样本的统计独立性证明，不改变任何生产服务、候选或训练参数。
