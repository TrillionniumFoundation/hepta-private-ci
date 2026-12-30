# 固定 85f 语义审计检查点 014

新增 13 件：Codex adapter 全六件实现、agentd client/error、provider binding 合同与四件实际 evidence 持久化实现。完整源、原 GET 工具对象、逐件语义与累积 ledger 都随包。

固定 85f378d4738b655294ff3b31647a2817ba87232c，tree eee74624a5298d89daeb1000a3ded54535275ee8。29,670 文件中，本轮全文累计 257，加精确继承 385 共 642；29,028 仍仅身份/未读。917 hepta/src 候选已覆盖432，剩485。没有改变分母或把摘要当全文。

## 实际调用链

HMI 实际连现有授权 App Server thread，仅支持此处文本队列/事件，不是在本地运行 HCSN 四模态 encoder。Core 是对话存储与 model/tool executor；同连接观察对象支持精确终态，普通wire DTO不支持。agentd Unix client传输已签名owner请求、cognitive fresh observation与run/effect控制；capability发现与响应identity不是模型完成。

Provider evidence在真实SQLite事务中登记物理attempt、阻断同logical binding的pending/completed/unknown再次发送，精确replay另列。turn snapshot支持同一快照下完整attempt集合及pending，且明确空结果不能证明零物理调用/零费用。token_usage摘要仍不是可用于NDU的完整账单、质量或joint law。

## 确定源内维护项

agentd send在frame帽前serde分配，revalidate先clone；provider claim一次fetch_all同binding历史、无此函数局部行/字节预算；active claim复用历史projection validator，缺active512/128字段帽，需接具体caller再定实际暴露。HMI错误响应分支revoke失败可遮Identity首因。最小建议/具体函数在notes；历史projection兼容、未知不重派和authority规则不得改。

0 H /0 model /0 import编译测试 /0普通refs。已读内嵌测试只算源码，不继承实际资格。所有历史失败与现存科学证据保持。
