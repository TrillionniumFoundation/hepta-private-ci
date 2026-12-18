# Owner terminal → joint 经验 CE：候选合同与验证计划

状态：四个Rust候选文件已写入隔离目录；尚未编译、运行测试、just fix或just fmt。
基准固定e8732f21ade84a250128a8cf9a8cb3cf168d1da7；不改变仍在观察的该固定源CI身份。
现有均值、joint model、count/N数值原语和ledger schema均未改。

## 1. 观测值目标

目标是“已完成 owner terminal unit 观测值的经验 CE”：
C_eta(a)=−log(Σ_i count_i exp(−eta·value_i)/N_a)/eta。
value直接来自真实AuthenticatedOutcomeV2的原FixedQ32值；不缩放、不截断、不补费用。
统计目标不含动态后继、额外费用或decoder完成模型。
内部owner-terminal-boundary-v1及零continuation只表示此统计目标的终点；
不是原ledger观察的next_state、物理STOP、decoder完成证明、持有时间或预算reset。

旧joint_entropic.rs的NET reward注释和行为保持原样；新接口仅复用count/N指数求和原语。
外层scheme为owner-terminal.observed-unit-value.empirical-count-ce.v1，
target使用独立owner-terminal-observed-ce-target-v1，contract另绑定原objective/run/profile/unit关联和终态表示。
原Terminal+unit digest本身不能证明value已含真实费用；本接口不新增这种事实。
外层estimate.value_f64必须按此观测值目标解释，不能当全局净报酬误差界或自然控制收益。

## 2. 所有权、配对与身份

入口消费原真实freeze返回的私有FrozenTerminalCellV1；子模块读取父私有plan/dataset/frozen_at。
没有公开可信row、model或continuation构造器。
fit重新调用LedgerWriter.read_dataset_records取得当前有效原件，按episode匹配Decision与Outcome。
逐样本复核原outcome ID/digest/value、原selected action/constant sensor，再构建joint atom。
结果保留原episode及Decision/Outcome两个record ID、event digest；pair digest明确是派生身份。
fit前owner read、fit后snapshot revalidation、evaluate前后revalidation均必须成功。
now不得早于freeze/fit；旧结果、public prediction或任意map不能构造此私有candidate。

原4096 source cap经freeze/read保留；逐action minimum显式检查，缺action也不通过。
原joint的N≤16384、每state/action K≤1024及|raw|≤2^32仍生效；超界拒绝。
常量sensor仅为profile投影，不证明历史充分、Markov性或多模态encoder等价。
binding覆盖原profile/objective/run/dataset、producer/model/generation、eta位字、freeze/fit时刻和全部原pair。
最终output digest另结合真实数值输出、查询pair和evaluate时刻；公开结果只是检查值。

## 3. 控制及权限边界

设F为冻结source数、N为样本数、A为action数：fit按F+2N+A、evaluate按F+4N作结构工作量准入。
子算子的checkpoint从各自0开始不会放宽准入，因为入口已比较整次上界。
相同WorkControl保留deadline/cancellation，结束再检查；结构计数不计量CPU指令、owner I/O及全部hash开销。
这是每调用结构门，不能称max_operations是跨多个调用自动扣减的全局额度。
原owner验证与父CPU/wall监督仍各有边界；不把逻辑门伪称已执行的OS隔离。

来源synthetic与authority DENY_ALL原样保留，数值及总体误差仍为None。
真实签名不推出IID、target独立、反事实因果收益或全局最优policy。
尚未接AgentdSharedReplayHost caller；共享Memory的permission/relation/撤回验证不能被此API替代。
没有artifact发布/加载/部署、CellUpdatePort更新、神经训练或全模态decoder调用。

## 4. 四个必要集成检查（未执行）

1. 真实签名Decision先全部写入，再逆序写Outcome；用原AppendReceipt.event_digest构造独立预期pair向量。
   read值−1,+1,+1、abstain值0,0；旧均值read为正，eta1的read CE为负、abstain为0。
   同时核原pair、整数atom次数、内部边界和None/DENY_ALL；不将检查门冒称自然优化收益实验。
2. 新增非冻结行不进入旧cut，evaluate逐对象相同；真实签名correction同时阻止旧freeze拟合和旧candidate使用。
3. 原freeze合法但某action不达minimum时拒绝；真实owner超raw域观测拒绝，不归一化。
4. 真实freeze单位/action set边界保持；新fit/evaluate的时间、eta、结构预算、取消及unknown action各走明确错误路径。

fixture适配已读hepta-agentd/tests/support/terminal_cell_owner.rs的实际trust activation/签名/durable ledger方法。
仅用本crate已有learning-ledger/types及ed25519-dalek dev dependency；未跨crate include或新增依赖。
测试只拥有自己新建的临时目录；测试密钥仅供qualification，不使用真实账户凭据。

## 5. 交付与执行

四源字节、父文件可逆+9行/lib可逆+6行及基准SHA见SOURCE_MANIFEST.json。
当前577新增Rust行是格式化前候选；最终formatter的纯排版变化须另留真实diff，不能称已格式化。
适用root AGENTS faa57cc0db48123e1011f1eb47692cd3bbbcfc3a；codex-rs、crate、src三个嵌套路径正常404。
后续由ROOT绑定新源码身份，按真实just test --locked -p codex-hepta-bellman-operator及所需scoped fix/fmt验证。
不直接cargo test，不用旧e873的通过或排队状态替代新候选测试，fix/fmt后不重刷已跑科学门。
本交付没有执行/资源成功原件；仅create_blob保全，不创建tree/commit/ref。
