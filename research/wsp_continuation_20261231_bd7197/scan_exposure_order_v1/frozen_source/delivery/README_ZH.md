# SCAN 暴露 × 批次顺序：完整装配，尚未派发

这份包固定三条新增轨迹，保留原 E1/O0、LR=0.001、step300 主对照。旧0.01结果不替换主对照。完整科学定义见 PROTOCOL_ZH.md。

## 已完成

- 15份冻结源码/协议/模板共253248B，Git逐字读回。
- 本地仅6次compile与8项原监督器AST对照，0科学模块import、0数组、0模型。
- 原355项及13份已保存数据描述符共368唯一路径；原9个环境/资源配置字段与本次模板完全相同。
- 原gold/order NPZ固定为3694594B、e939a139f5cb173264145febad80096b72cee25c51d01a155f8127054bf5d59e，不重新生成。
- 主contrast直接来自整数正确数；不由浮点accuracy反推。seed计数为已返回调用，gradient持久计数只保证NPZ成功，失败时不推后来norm/JSON完成。

## Root 下一步

1. 读delivery/METADATA_REQUEST.json后，按唯一metadata身份派发一次。stdin已完整嵌入，源15项固定；仅create-only物化、逐原字核368输入、compile6及原Python/NP/Torch distribution版本检查。无数值模块导入。
2. 保全真实外部exit0、METADATA_RESULT与TERMINAL；unknown或失败均不自动重放。
3. 独立最终review绑定实际metadata与freeze，再由Root把post_metadata模板填为真实完整配置。当前execution_admitted=false。
4. Root唯一科学派发见SCIENCE_REQUEST.template.json；它含PENDING值且dispatchable=false，不能当前执行。

## 预算和解释

metadata为60秒成功、62秒内部硬界、H65秒，CPU30/31秒、AS256MiB、cgroup1CPU/512MiB。科学为600/604/H605秒，4CPU、2GiB物理内存；worker CPU2400/2401秒、AS8GiB，owner20/21秒。新900train/backward/update、12快照、49 NumPy调用/42881行；旧模型与旧teacher不再执行。内部97块是原CHUNK512源码与成功返回行数推导。

只有step300的同E两条顺序轨迹使用相同全量多重集合；10/30/100前缀集合不同。E0折叠同时改变输入、标签来源和gold权重，因此不称纯teacher标签质量效应。完整grammar早已公开，不称新样本泛化；单公开session无置信区间，无测试选胜。

旧下载和旧exposure计时仅保留其各自prefix，不相加成端到端总成本。当前无新H/科学调用，所有准入模板为false。公开源包不含任何checkpoint或数组；数据只通过固定描述符引用。
