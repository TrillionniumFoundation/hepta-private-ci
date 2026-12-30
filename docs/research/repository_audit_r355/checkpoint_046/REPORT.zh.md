# 固定 85f 检查点 046：AuthBus B0/B1/B2 契约与生产边界

三件完整源码共 2,588 行。请求、lease、permit、receipt、身份声明及 quota 状态机确有严格字段校验和有限状态规则；未知 route 拒绝，静态 profile 不允许可选 process-bound route，配置禁止生成 key。

这些模块仍明确是 qualification 契约：没有 listener/provider 执行，验证后的 B1/B2 authority 必须 false。进程 pidfd、时钟、backend key 和来源 manifest 的字段校验不能替代真实 owner 的观测与授权；effect receipt 也不能由 quota Released/Refunded 或 DispatchAccepted 推断。后续 B3 adapter/B4/B5 将单独全文审阅。

累计 434 新读 + 385 独占继承 = 819；hepta/src 386 + 185 = 571/917，余 346。全树 28,851 件仍身份或未读。检查点 043–046 共新增 10 件，均为完整源码正文阅读，未以文件清单充数。0 H、0 科学/测试/编译、0 普通 refs。
