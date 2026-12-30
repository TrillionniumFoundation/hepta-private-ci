# 固定 85f 主干语义审计：统计证据与资格入口

固定提交 85f378d4738b655294ff3b31647a2817ba87232c，树 eee74624a5298d89daeb1000a3ded54535275ee8，父包 e0da6a55bc15a33eab0e3f64b0d1f94c9e3ea8cf。新增 20 件完整正文，未运行候选、测试、模型、H 或写普通 ref。

## 实际可复用实现

主干已有真实的确定性 OPE 数学：IPS/SNIPS/DR、ESS、按原上限检查全动作 support、固定 horizon 的 cluster Hoeffding 向外区间、完整 trajectory 的顺序 DR/PDIS。时间切分层会重新用训练数据拟合 per-action 均值，拒绝把 heldout 标签拿去拟合；不是只检查状态 JSON。

已实现 final-holdout 的语义消耗、完整日志重放、fenced CAS、独立 anchor 与累计 family-risk 账。Budgeted CAS 刻意拒绝 no-op reveal；不确定提交保留为不确定。宿主仍须提供真实持久独立 authority 和预声明的统计条件。

引用质量入口也有具体代码：逐字 excerpt、完整 answer span/全部引用 occurrence、独立签名、完整 attempted-delivery census、共享来源 family 的传递归组与额外 family-level binomial 门。它不拥有自动 entailment judge，不能把现成测试 signer 当外部语义真值。

## 对主线的具体判断

1. NDU convergence/well-posedness 是外部独立签名证据的接纳器。它比较已提供 residual/谱半径/条件均值等字段，没有在生产内容上采集或估计条件矩。Authenticated 与 empirically calibrated 仍是两层。
2. temporal_fold 是 per-action 的训练均值，并不是当前四模态 shared encoder 或 HCSN actor 的全局 NDU 梯度训练器。Sequential DR 的线性回报目标也不能自动替代非线性 recursive NDU backup。
3. 独立支持、propensity、fixed-policy、全群组训练隔离、未来窗口与时钟都是明确合同。最小可实施接入应将真实原 request/action/public-history、所有成功/失败/费用、已冻结策略和独立结果审定接到这些原接口，再由现有 selection/final-use owner 采用；不能只用非零 digest 填空。
4. 默认编译不公开旧 asserted-principal direct comparator；trusted-inprocess-eval 明确仅兼容面。所有资格与统计回执仍 DENY_ALL，没有自动 promotion。

## 覆盖

本批后当前全文 153 件，exact 继承 385 件，共 538 唯一路径；29670 总路径中29132仍仅身份/未读。917 hepta/src 实现候选覆盖328、剩589。全部成员完整原字及逐路径语义账随包，不把研究文档数、API 导出或统计公式存在当全仓实现闭合。

新增一个后续 admission 检查点：closure 的 retention_receipt_digests 排序本身没有局部显式 count cap；需先追实际外层解码上限后决定是否是生产资源缺陷。此处没有擅改数学、统计阈值或历史失败。
