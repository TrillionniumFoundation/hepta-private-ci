# C5 既有签发与执行面的源码核验

本说明引用 #8228 精确主张；研究基底 commit 622e9da65069b907aafc041970cf836812d4151a，codex tree 11cdc959239f18d1c8637cda27c55668fa216c05。本文件在执行环境断线后按保留的精确源码和记录重建，不冒充原32文件审计笔记的逐字副本。10,495个Git对象的身份复核不等于逐行语义评审。

| 既有入口 | 源码能支持的结论 | 仍依赖什么 |
|---|---|---|
| hepta-supervisor/src/bin/hepta-final-use-signer.rs、hepta-final-use-approver.rs、hepta-final-use-revocation-signer.rs | 三个生产feature下的独立CLI分别签grant、完整grant批准、时限内的撤销头。 | 它们不是有界Unix服务，也不证明三角色真正分开保管。C5-A不调用它们。 |
| hepta-supervisor/src/daemon.rs、main.rs | 主程序装配Fleet lifecycle，已有连接上限、取消与超时；协议是屬于lifecycle的newline frame。 | 不能把该束权限或请求协议当成neuron.microbatch.worker.v1。 |
| hepta-infer-worker-host/src/final_use_endpoint.rs、neuron_authorizer.rs | C3真实client要求Linux peer/process pin、issuer ring、clock/frontier；V1有界传输只返回issuer proposal与端点裸head。 | 这不是独立审批+签名freshness的消费端强制。普通hepta-infer-worker的原主入口安装的是turn/start。 |
| hepta-contracts/src/final_use_control.rs；hepta-bao-adapter/src/final_use_host.rs | 原批准绑定identity、epoch及完整grant；原feed验签、key window、发行/到期时间；Bao对其自己的consumer有前后检查。 | 没发现它是普通neuron daemon的审批服务。C5复用这些验证器，不复制签名算法。 |
| hepta-matrixd/src/final_use.rs | Matrix已有它自己的broker client和signed-feed refresh。 | 操作不相同，也没有本轮受控neuron执行要求的独立approval。 |
| hepta-infer-worker-host/src/operator_runtime.rs、operator_final_use.rs | 同用户研究运行器已有针对具体任务/模型/提供方的Pending/Issued生命周期。 | 本地同用户研究签发不能替独立服务或审批；本轮不运行其发证流程。 |
| hepta-infer-worker-host/src/neuron_microbatch.rs、src/neuron_readout.rs | 实际caller持有构造时的原FinalUseAuthority，原claim和effect fence包住intent、真实Q24重建与terminal。 | C2的CURRENT、撤回、Artifact selection，以及新V2外部投递和ordinary startup必须分列。本补丁无授权扩张、键或上线配置。 |

这轮解决的是消费端的权限完整性，不是Cell任务收益、分化必要性或RSI。真实独立部署、operator责任确认、实时撤回分发、受保护时间源、外部frontier custody以及默认产品装配仍是独立条件。
