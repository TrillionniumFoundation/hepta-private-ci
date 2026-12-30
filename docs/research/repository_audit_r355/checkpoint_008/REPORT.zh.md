# 固定 85f 主干语义审计：生产因果日志与训练输入

固定提交 85f378d4738b655294ff3b31647a2817ba87232c，树 eee74624a5298d89daeb1000a3ded54535275ee8，父包 fc0b2a2e9df979840f4e018da36667099150519b。新增20件完整正文；0候选、测试、编译、模型、H、普通ref。

## 真实生产接线

LedgerWriter 实际持有持久 backend、独立 witness 和已激活的根签名信任配置，先提交日志，再同步 witness，之后才向外 ACK。RunStart 记录原 objective 字节、runtime/model/prompt/参数身份与冲突，写入不确定时保持 poison。冻结数据集从实际 active causal history 推导，修正、撤销、pending、censored 都保留；数据读取重新校验当前切分，而非只信任调用者填写的 digest。

Credit allocation 的生产接线仍是对外部提供的分配和 conservation residual 做身份、因果与守恒接纳，没有从真实多模态内容图自动计算 NDU 梯度。检索记录也严格区分 selected、delivered 和已暴露上下文，但实际 provider delivery 由上游宿主证明。

历史查询只恢复同一事件事实，不刷新原授权、不推进 witness、不新开训练。ACK-only 恢复只在资格特性启用；原代码明确要求真实独立 escrow、可信当前时间、最新 revocation cut 和跨工作者同一 nonce owner，不能把本地资格测试当生产恢复权。

## 具体可修问题

固定85f 的 production.rs::LedgerWriter::append_credit_batch 先排序 allocations、再 clone，之后 finalize_credit_batch 才调用已有256项上限。下游 credit_canonical 和 historical_credit_digest 本身已经先检查上限。最小修复是把相同 count admission 前移到生产 wrapper 的排序/复制前，保留合法输入的 canonical order、digest、签名和守恒规则。此结论不自动声称更晚 main 尚未修；已把确切路径与pin交Root。

## 可复用边界

fenced holdout 已有真实 file CAS/完整 replay/外部 minimum anchor；统计冻结可接这些原 owner。checkpoint 和 recovery_work 只是从原账可复建的索引/容量计数，没有制造独立真值、运行成本或新 authority。

## 覆盖

当前完整正文173件，按路径+blob精确继承385件，共558唯一路径。29670总路径中29112仍仅身份/未读；917 hepta/src实现候选覆盖348、剩569。本包附20原文件、逐路径语义账和完整已读/剩余名单。读取签名接入只核正常库使用与生产角色绑定，没有密码分析。历史资格、负结果和主干并发漂移均不改判。
