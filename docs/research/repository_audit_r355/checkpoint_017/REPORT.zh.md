# 固定85f审计检查点017：真实 Responses 发送与终态链

固定 85f378d4738b655294ff3b31647a2817ba87232c；父检查点 b415c3109d65c4cd779bd72881ebf83f27931663。

新增八件完整正文，含3980行 Core client、Prompt/ResponseStream 与六件 codex-api 请求/调用/终态接口。全部源字节、原GET、逐路径notes与未读清单身份接合保留。受治理请求在真实 auth 后核 expected headers，设置 transport-invoked 后调用 transport；single-attempt 不在底层透明重试。普通请求、realtime SDP、memory summary 的治理范围须分别接实际caller。

新增283+精确继承385=668唯一全文覆盖；全仓29670中29002仍仅身份/未读。hepta/src仍新增249+继承185=434，剩483/917。本批Core/API不能冲减hepta/src未读数。

确认的源内缺口：部分原错误与终态持久化双失败路径返回后者，丢原始错误的独立返回记录；事件队列长度上限不等于所有OutputItemDone累计内容上限。保持原fail-closed及Indeterminate语义，不据此声称错误成功或盲重发。最小后继应保primary/cleanup和真实聚合上限，实际修复/测试仍由Root安排。

真实请求的token/time与provider结果不等于科学NDU收费、conditional joint law或原生多模态encoder。0模型/测试/H/普通ref，外部test/SSE/WS模块未因import计入。
