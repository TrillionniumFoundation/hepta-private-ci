# 保留当前 strict-v3 默认路由的源码差量

## 发现与边界

第二次私有路径准备的实际 job `1a2ce14e866-13a23-5e38` 在写任何发行目标前拒绝：正式账户入口已从历史 3592646b…（wire-v2）变为当前 40fa2df3…（strict-v3）。计算入口26bb4169…和global release-map16a018d9…未变。该准备正式 failed/exit2，0目标目录、0目标写入；不得更新旧预期值后冒称原执行通过。

此目录保留真实入口、三层完整dispatcher源码和三个完整policy原件及当前版本。所有当前文件保持原位不变；没有执行这些模块或调用provider。原R14历史科学结果/计数仍UNKNOWN/null。

## 当前上游关系

当前账户入口40fa2df3…在原解释器52e0a13e…下校验并执行strict-v3 dispatcher 44265d1b…。
该dispatcher只对其公开的五个qiqian请求key/原runner f38eea1e…选34源strict closure；其他参数逐字委托prechild b83f593f…。
prechild仅为一个既有qiqian metadata请求提供三个明确维护命令和38源closure；其余参数逐字委托旧wire5f70b04f…。
wire对自己的五个明确key/runner80b5c23a…选34源closure，其余参数委托connection75e2cc98…及既有保留链。
strict与prechild各自包含原policy、账号、请求、runner、源字节、版本及前后核验；R14候选不改写这些约束，也不将它们的准入移植到sunfo。

## 最小候选差量

retirement dispatcher相对已审6c0a全文恰三个字面量替换：OLD_OUTER路径、OLD_OUTER_SHA及随sidecar变化的POLICY_SHA。sidecar只改retained_outer_source_sha256并重算其现有域分离摘要；control descriptor、原科学registry/allowlist、R14精确参数语言、隔离规则与维护状态机均不变。inner候选账户启动脚本仅跟随dispatcher新摘要。LITERAL_TRANSFORMS可独立重建全文。

普通请求现在保持当前strict-v3完整默认委托，不能回退到5f70以覆盖其他工作的更新。34控制源与29计算manifest成员不因此变更；scope候选的三个文件相应更新。此inner脚本尚不作为最终激活器：根侧正在审入口共享租约/generation，以封闭“已加载新入口、延迟取得维护锁”造成的回滚竞态。

## 只读原件核对与范围

CURRENT_BINDINGS固定116个普通来源（34+38+34个成员、3个policy、4个dispatcher、账户入口和2个保留全局文件），并分别核三个解释器。read_current_bindings只从这些精确路径读字节/元数据，保存本任务结果，0候选导入、0ledger、0provider、0运行入口写入。
其请求为一次CPU2/AS128MiB/CPU20:21/ALRM25秒/外timeout30秒/H35秒的只读核对。未把源码里的运行时全链检查当成已实际调用；后续实际读取结果独立归档。原两次准备失败原样保留。

新发行物化与激活仍待根节点审阅当前委托及完整包；不能继承3592646b…旧入口CAS预期。即使将来当前资源退役通过，也只改变资源/未来请求合同，不把历史科学UNKNOWN转成成功或未执行。
