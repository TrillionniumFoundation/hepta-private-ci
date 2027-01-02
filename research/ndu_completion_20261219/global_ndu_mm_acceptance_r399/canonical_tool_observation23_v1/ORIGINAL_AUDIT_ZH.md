# Guardian、搜索与工具观测 23 文件全文审计

状态 SOURCE_ONLY。canonical固定85f378d4738b655294ff3b31647a2817ba87232c；固定生产5425929c115f710c4e4b8f2662a6fb856a4b10a6的23份原文全部逐字相等。

## 身份、父子链与信用

正式root基数仍2230/3898、剩1668（connectors20）。前一plugin_execution20包bf0990ca646b19f5142d70e62d1e9efe1eed1914拟1668→1648，已交root但本包封存时未接纳。本包以其完整1648余集9fd0d073f3cf35ad52a99f1f939063a4002fca58为顺序父，285757 B / 8dcfb44d52b2e39307b3fc7462b921c9273d43140716fca8bc7b665f03a68d83；只删除本23全字段记录，得到1625余集282029 B / 59e447aa7741c877b34fb5c55aca05500fea3b67f9ac3420f2e9b67a6a1d7d80。两批都root接受后才可称2273/3898；此处0自行新增正式信用。

本批23原源176329 B、4615行；READ_LEDGER逐件连续1–EOF，23独立语义notes。169项元数据/全字/精确有序差集检查仅验证材料身份，不是编译或测试。11support原件按SUPPORT_SCOPE的实际完整/部分范围阅读；重导出只按原canonical文件一次信用，support不重复加分。所有执行状态：0 AST、0 import、0 Rust/build/test/fix/fmt、0 H/模型/CI、0普通ref写。

## F1：网页搜索错误路径缺少该项终态（确定源码缺口）

ext/web-search/src/tool.rs 125–137先await emit_started（canonical ItemStarted与legacy WebSearchBegin）；138–141对client.search的Err直接问号返回FunctionCallError::Fatal。164–179是唯一emit_completed+WebSearchEnd，错误不达。codex-api/src/endpoint/search.rs 35–47明确请求、HTTP执行或返回JSON解码可Err。具体可辨回归输入是正常已开始请求返回HTTP200但无效JSON；无需人为改权限/重试或网络环境即可命中解析错误。

真实接线：core/tools/spec_plan.rs 947–955经namespace/provider.web_search与responseslite或Feature门，1269–1295注册ExtensionToolAdapter；extension_tools.rs 59–61只有原样await调用，95–141的CoreTurnItemEmitter弱引用Session/Turn后发事件，没有pending登记/Drop补终态。tools/tool_call.rs 50–60只有started/completed接口。源层可确定“该extension发出开始但不发该项完成”，不能据本范围扩大为全UI永久卡死或数据损坏；turn本身可能以Error结束，未全追所有客户端。

现有app-server/tests/suite/v2/web_search.rs 417行全文，两个真实ChatGPT/custom provider路径均返回200正确JSON，验证started、completed、后续模型output和重载保存；不覆盖失败。WebSearchItem没有status/error字段。最小后继要在保原Fatal错误下闭合失败display生命周期，不能把无结果标成功；如要typed失败必须明确接口演进，不能偷偷改变旧schema。取消/drop发生在await期间另属所有权问题，本包未把同步Err分支修复泛化为取消保证。本包不改生产代码。

## F2：历史明文结果未应用已声明10000-token工具帽（P2、源码反例）

history-notes/tools.rs 394–406计算min(call预算,10000tokens)但仅检查encrypted_output；408–411仍保存原truncation_policy，431–434明文传原策略。因此call预算Tokens(20000)，backend返回不含encrypted_output且JSON文本40003B（例如40001个ASCII字符的JSON字符串），new不拒绝，formatted_truncate_text因40003≤原80000byte预算直接原样返回，超过该常量对应40000B。同文件原tools_tests.rs 42–62明确20000token调用仍应对encrypted在40000B封顶，是明文/加密分支差异证据。

这是工具内容限额未统一，不是声称1MB notes文件限制被绕过，也不是密码分析。已有formatter可能附加warning包装，故最小修订应明确“内容预算”与最终序列化全字节上界，不能只改说明冒称内存上限。当前仅保独立修复义务，未扩到后端验证/认证。

## F3：Guardian transcript首用户包装的窄预算边界（P2）

config.rs允许message entry预算等于message pool；transcript.rs 361–366先截正文再加序号/role/newline，384–386无条件纳入首user。因而在entry正文正好占pool字节预算时，总输出至少多包装字节。既有transcript_tests.rs 110–149明确entry正文帽之外容许包装；154–205只测默认大pool，没有等值配置。此是边界预算含义不一致，未证明可利用安全绕过，不能将近似token算法称真实tokenizer硬界。后续应在保首user优先契约下先明确总预算是否包含包装。

## 与Hepta/NDU真实接合的反证

Guardian extension302–315已主动拒绝HeptaGovernance同时开启：源码理由是Luna自己的websocket/retry不能产生统一dispatch witness及exactly-once provider terminal。必须保持该隔离，不为“接通”删门。sampler首token后后台drain统计Completed tokenusage，supersede/错误允许无terminal usage；这些histogram不能替代完整paid-cost/terminal law。当前23文件没有trainer、candidate checkpoint、净终值owner或全局NDU solver调用；这不是对整个当前main缺席的断言。

## 其余具体语义与反证

Guardian配置正确处理local-overrides优先、模型默认重新合并、0.5/旧prompt0.8及finite范围；sampler16permit、8预热、auth变动失效、55minage、普通2retry和401恢复流程均读全。旧真实测试明确预热失败可继续、first-token先返回并忽略后续冲突、满池先替换已有score的drain；不能将这些有意契约误报为缺陷。模型classify无Hepta时仍是外部provider，并非神经元训练。

history-notes后端强制覆写host context，35s只作用于HTTPrequest，不据此称auth/preflight总deadline；输入schema不是全面运行验证，本地只拦可转u64的超限与query字符。写工具声明不并行并不证明多进程服务端串行。ExtensionItem只负责三种display wire，opaque webresults和sleep duration不等于费用或执行回执。web search的mode/provider/feature与两种provider成功caller已接合；output外部context标记、日志不含search内容，typed结果仍全量保留。

## 原始失败与恢复范围

当前Guardian lib首次GET返回Action failed/UNKNOWN，原响应保留；同固定ref/path一次只读恢复成功且与canonical相同，未重跑任何程序。一次搜索批次在dispatch前被新消息打断，0 effects，后继正常只读搜索单独记录。最初config318行显示超出上下文可用输出，未算已读；原缓存随后分1–160/161–318完整再展示，无重复GET。猜测ext/web-search/tests/web_search.rs及tests目录均404原回包保留；真正成功回归定位在app-server/tests/suite/v2/web_search.rs。Gitsearch只作default-main路径定位，所有结论用固定5425929的完整原件。没有从搜索无结果证明全仓不存在。
