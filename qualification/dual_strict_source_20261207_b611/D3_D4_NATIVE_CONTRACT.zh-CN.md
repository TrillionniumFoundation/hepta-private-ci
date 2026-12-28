# D3/D4 实际原 owner 集成合同

在 D2 qualified codex tree 4589ba924317bcc54c915a148932b11d019a56bb 之后继续。

- 原 neuron solver、旧 primal64/1024 scalar、原 Memory/旧 lease purposes 保持。新的 signed identity rows/transport/Replay target/ModelUpdate scope 独立。
- 只新增 SharedReplayConsumerEntryV1::check_source_current 原活 entry 的逐原 policy 时间检查；旧 check_current 不改。原 SQLite 排他 writer、真实 wall clock、原30s上限不改。
- 新 HostCurrentCutMemoryV1::with_dual_replay 从公开函数开始一个绝不重置的 deadline；Current mutex、外部 FileFrontier、真实 Registry/HostAnchoredClock 原检查一直保持。原 Memory 自己的预算也保持。初始 native 合同使用 10s。
- 本轮是一个实际 Current owner 的两个原 Memory policy/grant，共同约束完整分片。数值中有两个声明source contexts；不是两个独立用户，不是gen4高维谱系继承。
- 实际数据由受控作者创建，经原 SharedEncoderOwner 真实身份批次，1024维×6动作（另有65维边界）。不把已生成特征冒称在此入口由Qwen生成，不说明标签质量或泛化。
- 初次真实 preview 后才由原 Registry 签发新 ModelUpdate；preview授权先于数值，不从 summary JSON 造私有 batch/permit。
- 两次真实 witness CAS 都使用独立观测连接验证原 SQLite BEGIN IMMEDIATE 拒绝另一个 writer。该观测开销不计纯fit性能。
- 逐原policy撤销、旧 ModelUpdate purpose/撤销/错revision、canonical重标记数据、缺/重复grant、真实ACK后撤销Model或Current、consumer后撤销、单policy到期而另一个仍现行、cold no-refit 都保留实际原记录。
- expired负控的显式等待单独计时，不视作授权系统开销。
- OutcomeRecorded 是历史事实；任何内外后验失败均保留已fit成本和已执行consumer值，同时拒绝qualified completion。Artifact/receipt始终 DENY_ALL，无publication/adoption/ParentUse/Evaluation/ModelUse/FinalUse/奖励/结算。

本文件冻结实施边界，不预言测试成功。失败构建/资格和原始source/log目录全部保留。只有实际完整组合通过后才报告D3/D4资格。
