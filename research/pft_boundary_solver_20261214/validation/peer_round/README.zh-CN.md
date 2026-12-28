# ROG 与 Colab：真实分片统计、双端同解回收

三阶段已在实际宿主执行并完成字节核验。ROG 和 Colab 各自生成预分配的384行，只向对端提供自己的统计消息；最终ROG阶段只接收两份实际统计消息，不含任何角色seed，也不生成原始行。两端对同一768行固定特征目标得到完全相同的候选对象，反向收包顺序也一致。该结果验证有限、合成、固定特征目标的分片统计链条；没有运行大模型训练，也没有证明隐私、拜占庭安全或训练提速。

## 实际执行与身份

| 阶段 | 实际环境与原job | 输入/职责 | 最终状态 |
| --- | --- | --- | --- |
| ROG generate | ROG，`1a274f98f09-10ced-199af` | 本角色seed、共同契约；生成自己384行和统计 | rc0，durable succeeded；3产物/9 ZIP成员全核 |
| Colab generate + merge | Colab CPU，scientific request `pft-peer-colab-own-shard-merge-cpu-20261214-27970-v1`，adapter `7753106a-0277-4987-9e65-6143bc14a5e8` | 本角色seed、实际ROG统计；生成自己384行并解 | COLLECTED，provider succeeded；3产物/10成员全核；官方资源release confirmed |
| ROG merge | ROG，`1a275125e2f-10ced-19adb` | 实际ROG及Colab两份统计，只有共同契约；不含seed或raw rows | rc0，durable succeeded；3产物/9成员全核 |

ROG与Colab是不同执行环境，均由本轮同一授权控制流程调度。此处没有把它们称为独立运营者，也没有把artifact中`execution.mode=local`误读为工作区本机：该字段表示生成角色的算法模式，真实宿主由上述执行回执及provider产物绑定。

三份冻结worker分别为：ROG generate 41,560B/`196b142457171778221c0e8a8e6ce6ce0d16b071bd6cd8c2defee57ca843c111`；Colab generate + merge 78,801B/`96669cdf7267f04b9aac0ba2562f431fb296966f72b17eef8820e3d300eacf9a`；ROG merge 115,793B/`251f5f0a26fd34bbe1aaa84e4c22cc9831203d3d7e595cfba353554aa2fcff20`。每份原worker都已保存于对应阶段目录。

## 实际消息与候选

ROG实际统计消息27,804B，SHA256 `e19a5ea799c42657fe48d202c41d187ada09c615567e8d01bc511a7249b013d4`；Colab实际统计消息27,830B，SHA256 `cfaa075450b9d42e1a70665173f4bde033ba5c5425b2794bf7e033087daabacd`。后续worker逐字节嵌入真实回收消息，没有用local_preflight替代云输入。

两端整个candidate（权重、Gram、RHS、prior precision、n、共同契约与sample-ID绑定）相同，canonical candidate SHA256均为 `a60a6fb871c65f27b35a694d6a1b901801f3e5e5ae472594d4ee6964ae6a3ff5`，精确正规方程残差均为`0/1`。Colab接收顺序为`[colab, rog]`，最终ROG为`[rog, colab]`。独立审阅没有重算solver；它核对实际输入、输出、ZIP成员、源文件与完整candidate。

两端均保留7类拒绝：内容hash不符、重算hash后的错误共同契约、陈旧generation、重复角色、分配外sample ID、矩阵形状错误、缺失参与者。另有明确的负面证据：重新构造合法结构与内容hash、但虚构数值统计的消息仍被接受，并改变权重。这表明内容绑定不证明统计确实来自声明数据，不能据此宣称抗恶意节点。

## 字节与时间口径

两份统计消息合计55,634B，包含sample-ID等元数据。原始本地行JSON的计数分别为32,906B和32,880B；它们不包含sample IDs，而每角色sample-ID JSON另占25,729B。因此不能把这些不同口径的数直接当作总WAN带宽节省。若比较canonical行JSON，ROG为32,906B、Colab为32,952B，也需保留同样的ID口径说明。

三个阶段实际取回的ZIP、manifest、summary合计146,419B：ROG generate 31,150B，Colab阶段58,342B，ROG merge 56,927B。这些包含源码、协议、统计与结果的封装字节；不是总网络流量。SSH/HTTP/TLS/MCP framing、base64、重试及输入上传没有完整网络字节计数。

| 计时范围 | 实测秒数 | 范围说明 |
| --- | ---: | --- |
| ROG generate核心 | 0.053573 | 本角色生成、统计及计数 |
| Colab generate + merge核心 | 0.271905 | 生成、统计、解与冻结资格检查 |
| ROG merge核心 | 0.033858 | 仅统计合并、解与冻结资格检查 |
| Colab plan | 26.398851 | 官方控制CLI |
| Colab execute | 100.307251 | 包含资源分配、绑定、提交、执行和状态观察 |
| Colab inspect | 8.821140 | 原request官方观察 |
| Colab collect | 23.444497 | 验证取回及官方资源释放 |

Colab四个控制CLI总计158.971739秒，不能与核心计算时间混为一谈。ROG的最初worker开始至最终worker结束，在同一ROG墙钟上相隔1624.871622秒；这包含中间冻结、传输、重连、审阅与调度等待。

整个可观察控制轮从首个durable controller identity创建（2026-12-14 09:34:01.865 America/New_York），到最终ROG全部artifact及candidate一致性在工作区核验完成（10:04:18.116246），约1816.251246秒，即30分16.25秒。controller/workspace墙钟没有额外校准，这只是带明确起止的编排观察；不把它称为受控性能基准。它不含首个job创建前的协议研发，也不含最后核验后的报告撰写。完整整数时间戳、每阶段时长和未instrument项目在`CONTROL_SPANS.json`。

## 证据位置

`rog-generate/`、`colab-generate-merge/`、`rog-merge/`分别包含原3产物、解压文件、源码、回执、日志及`ARTIFACT_VERIFICATION.json`。`CONTROLLER_IDENTITIES.json`保留原job/key/digest，`CONTROL_SPANS.json`保留计时与字节口径。独立审阅为`PEER_ACTUAL_ROG_AUDIT.json`、`PEER_ACTUAL_COLAB_AUDIT.json`、`PEER_FINAL_ROG_AUDIT.json`及`PEER_ACTUAL_PHASES_REVIEW.zh-CN.md`。

本轮关闭的是“实际不同宿主各生自己分片 → 实际统计运输 → 双端反序同解”的有限资格缺口。动态大模型特征、全参数训练、恶意统计真实性、去中心化共识、故障可用性、真实WAN吞吐和训练端到端优势仍须各自证据，不能由本轮小规模固定特征结果外推。
