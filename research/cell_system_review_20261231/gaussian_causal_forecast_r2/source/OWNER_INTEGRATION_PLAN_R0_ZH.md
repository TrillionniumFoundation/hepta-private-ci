# 原 owner 的只读 forecast 接线计划

当前交付仅提供新HIA候选与前声明面板，未改任何活动Rust注册或学习owner。这里定义后续最小接线所需的身份与事件边界；它不是已安装的caller或许可。

## 1. 请求与结果类型

单独的 `GaussianPairwiseForecastRequestV1` 应从已经解析的完整 `GaussianPairwiseFrameV1` 和完整1712B model 构造不可变19328B请求。它没有 observation 参数，没有 `step` operation，没有直接写回checkpoint的方法。

构造时记录完整model SHA/digest、完整state digest、request digest、cursor/history/generation/sequence、固定recipe/profile/artifact身份。opaque32B tag作为一个字段保留，不能取代full-model摘要。原选择证据应绑定实际采用的 `selection.shrink_word`、精确λ分母、完整bundle，以及原dataset/support/fit/scaled-gate/selection的内容身份。

返回新的只读结果类型，包括原request digest、输入state digest、full-model digest、`consumed_observations=t`、`predicts_observation_ordinal=t+1`、原native输出8B和完整local attempt/cost。它不伪造新的state digest、sequence或commit receipt。绑定字段由真实本地调用的捕获请求关联；8B概率本身不具有远程认证或owner权限。

## 2. 同一原owner上的执行顺序

1. 从原owner读取当前已提交state和被该owner接受的完整model；检查原poison/fence、当前task/body/epoch、同一profile和时钟预算。保留完整原checkpoint identity。
2. 在原预算中记录/预留本次本地forecast计算；读取成本和失败尝试也计费。此次查询不预留新的观察或外部model dispatch，不修改已有观察使用次数。
3. 在完整捕获的不可变字节上只调用新forecast native一次。成功必须有原正常返回、精确返回长度8、单位域值以及完整输入前后相等。普通数值拒绝保留成本；trap/进程消失保留unknown/失败，不能依据output字节猜成功。
4. 将实际消耗时间/资源归入原owner的费用与deadline，随后再次核原task/body、epoch、full-model、state digest和当前checkpoint。若并发step、reset、模型采用或截止期使输入不再current，则只保管原观察结果并拒绝当作新行动依据，不能悄悄重跑到新state。
5. 在同一原动作admission/final-use边界把forecast receipt绑定给action。Q16换算、成本门、业务效用与外部send继续由各自已明确的接口处理，不能以read-only数字调用替代它们。

如果原owner保证整个查询期间独占同一不可变snapshot，可用既有锁/lease；如果释放锁，则必须保留原最终current guard。不能增加旁路Map来代替既有journal/owner；是否需要把只读成本事件写入原journal，应沿既有资源记账合同单独评审。

## 3. 与现有接口的区别

原 `GaussianPairwiseLocalPurposeV1` 的两个值是 FreshTransition 与 DeterministicReplay，新forecast不是transition。后续应使用独立Purpose/Attempt类型或显式版本化扩展，不能为了复用枚举而把读操作标为FreshTransition。原public函数签名和GPACKV1 wire不悄悄改义。

低层 `borrowed::invoke` 通过Rust共享/独占slice确保有效不重叠内存，再调用固定已准入的HIA符号。新模块需自己的构建记录、命名符号、完整对象/链接receipt和允许列表变更，不能借旧Gaussian `.link` 或研究ET_DYN身份冒充已安装产品。

新readout的严格数值拒绝应保留原返回码；当前通用 `borrowed::invoke` 会把0xfffffffd归入InvalidResult，此处需决定新wrapper的明确typed错误映射。不得把此错误解释为尚未计算或自动重试授权。

## 4. 后续真实集成回归

必须来自原owner/journal的真实state，而非手工填一个数值frame的测试，应覆盖：首次观测前预测；一次真实观察后预测；同一snapshot重复读的单独费用；t64只读而step仍拒绝；并发state变化/epoch reset/模型全字节变化/原deadline耗尽后的final-use拒绝；poison/cold/warm持久恢复与历史receipt不能当current。

所有这些owner回归与本轮46个纯数值计划调用分开。数值面板中的3个元数据/模型反例明确不证明可达历史或业务当前性。此次不执行、安装或采用上述owner接线。
