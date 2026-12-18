# ROOT：固定fc46完整Agentd工程门接收与派发前复核

产品源码fc46c116600bc1e40e1c3308d6c57624887a4213，tree ad55c926951eb0d146e61ed5d800955a0f7c5e27；格式基线856d7e28dbc5bc5a542535f05688f4f2808e360e。
ROOT完整读379行helper、114行workflow、73行协议和42行独审；首轮工具输出被截断的内容已补读。RUN全部字段、精确差分和正常来源也已接收。
ROOT实际重取两次正常compare：base→fc46为14 commits/209 paths/24 Rust；3c00→fc46为5 commits/84 paths。两API的too_large字段为null，实际返回路径与独审原件相符；没有把null改写为false。
ROOT纯文本正逆重放aeea→3c的12+12块和3c→fc46的6+2+11块，全部恢复原字；14个生命周期/IO/身份/JUnit函数逐字相同。
82项唯一输入共1303090字节；80旧tuple原字不变，正常compare无该80路径改动；2新增Prompt源为ROOT已应用并独立接收的实际前述源码。这里没有把82针称为82件新全文语义审阅。
原12项必要叶、V2两项和Prompt一项共15，逐项保持；测试命令仍是整个Agentd crate，没有过滤旧失败。总测试数为null，等待实际完整JUnit。
所有预算与旧门相同：90分钟job、79分钟gate、4500秒共用命令窗、build1800/test1800/fix600/fmt120、进程组清理2秒、finally共用90秒。未新增并行、账户、profile或依赖替代。
Mac正常H任务1a28b5fdded-774e-6742以ROOT15行检查器对9件源码/元数据作纯字符串哈希校验，输入249890字节，输出4620字节，成功0、完整持久化、stderr0。9件bytes/SHA256/GitSHA1全部相符；无候选AST/import/执行、无网络请求。原H JSON按文本保存。
ROOT检查共129项，全部通过；它们是身份与静态接线检查，不是编译或测试结果。
本次只将冻结新门推为一个正常push事件；此前未派发3c候选、aeea旧事件、private/ledger/cache事件均保持。V3 rollover不在这个产品源码中。
运行后仍须接收原artifact/日志/JUnit/实际source差分。postprocessed_content_tested=false，不能把测试前成功套到fix/fmt后像。静态审阅不产生科学性能、全局NDU或完整成本声明。
