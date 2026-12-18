# Controlled owner-fit 第一阶段：独立静态审阅

状态：PASS_STATIC_FOR_ADDITIVE_OWNER_FIT_ENTRY；实际编译、测试、fmt尚未执行。
本范围不是完整 CellUpdatePort、失败成本回执或实测内存链已经闭合。

## 1. 实读对象

新增 owner_terminal_controlled.rs：Git7a89b0179653d05e581f4193f9e8e6635e10bc30，61行。
父 owner_terminal.rs：Gitc094b64113e213e43a0281c718a1bace229b6d36，234行。
Agentd integration tests：Gitfdcb973bd241531781930b8047509b380e9407c7，166行。
三源全文静读；独立按文本移除唯一3行module声明，父文件逐字恢复原ba9f09c6c5a6b16a460dd8121b98676b81263343。

原依赖实读：
- learned.rs：d3c69947553c8c108c7c7dc3cfc33ee1ccb40f22，547行全文；
- learned_strict.rs：9b14f10b9296a14e5a9fb8bde2e5ac69805f3abf，195行全文；
- work_control.rs：e5d070ea8162e98353961aa133636c5d965bbfdc，122行全文，实际本地原字Git/SHA重核；
- actual owner fixture：ca00208afec224039dc1d0c7ce18024ca63c2db7，320行全文；
- production.rs：9b45e099134fb06df367fd13eac87f06f26f4980，读取LedgerWriter定义/构造边界、revalidate、read_dataset_records、freeze_dataset原段；
  不冒领该1251行文件的本轮全文审计。

## 2. 真实训练入口与不可替换来源

新关联方法消费FrozenTerminalCellV1，私有plan/dataset/frozen_at仍不对外公开；
child module合法访问父私有字段，外部调用者不能传任意样本或预训练artifact替代此plan。
先做初始control检查与now>=frozen_at检查，再核实际plan的N+S*A所需工作。
随后owner当前active source复核，通过同一control调用既有strict_controlled真实fit，
构造artifact后再次owner复核与末checkpoint，最后才返回artifact。

strict wrapper仍拒重标sample_id下的重复evidence；
内部learner仍核grid/样本、逐sample汇聚Q32目标、逐cell生成精确原schema统计量，
均值使用原round_ratio nearest-even，artifact完整身份链与DENY_ALL原样保留。
没有dummy learner、外部伪artifact、替代样本、owner写入或publication调用。

## 3. WorkControl与实际完成单位

成功时N个sample循环和S*A个output-cell循环都实际完成，结构工作数恰为N+S*A。
usize checked_mul/checked_add和u64::try_from拒绝溢出。
已知max_operations不足在owner遍历和fit之前拒绝。
原loop在sample每1024处、cell每256处及loop末尾检查completed数；
新入口最后的checkpoint覆盖旧loop末尾之后的artifact hash/构造及二次owner复核。

WorkControl检查的优先序仍是cancel、Instant deadline、操作上限。
新入口不创建新control或续期deadline；clone共享cancel且保留原deadline。
now是显式凭据/数据时间，不能替代Instant或被解释为自动推进的当前wall clock。
排序、分配、签名/owner检查、hash不是逐指令计数；deadline/cancel在其边界协作式检查，不是抢占式CPU限额。
max_operations以每次传入的completed计数比较，不会在多个fit调用之间自动累积扣减。

## 4. 失败、内存与发布权威的准确范围

任一Err路径不返回成功artifact；中间拥有的Rust值按原控制流释放，未调用owner mutation/publication。
这不等于已测RSS下降，也不等于失败成本已经记账。
当前返回类型没有failed completed count、elapsed、allocation peak或RSS字段；
未来成本实现必须保留成功和失败的真实观测，不能以N+S*A或Vec逻辑容量代替实际memory。
本阶段没有新增内存准入门或进程CPU门，也没有凭空产生CellUpdateCandidate。

owner revalidate验证原dataset身份及source是否仍在当前active projection；
真实correction会使旧source失效，但不要求所有无关后续append使整个dataset失效。
generation原样保留，不在这里获得新的发布批准或单调generation资格。
最终CellUpdateCapability/frontier/current-use/revalidation与发布原子性必须由实际owner消费者继续保证，
不能把本次训练结束处的一次复核延伸成无限期可用权威。

## 5. 三个有实质覆盖的测试

测试复用真实DurableLedger/LedgerWriter、签名Generator/Observer/Evaluator、完整freeze和已有fixture。
第一组用两个真实episode得到N=2、S*A=2，以操作预算4返回与原无control入口完整artifact相等，
验证owner snapshot不变、两个预测为ONE/ZERO、DENY_ALL。
第二组以预算3和预先cancel分别到达指定WorkControl错误，owner不变。
第三组验证now49早于freeze50的拒绝，再真实append correction使active原source失效，匹配原Ledger错误。

这些是待执行的源码测试；本peer没有AST、Rust编译、测试、fmt或candidate执行。
三组不覆盖正在循环时的取消或实际deadline耗尽、分配计量及失败成本回执；
静态发现的检查点仍应由后续实际owner运行如实验收，不能用本peer代替实测。

## 6. 结论

未发现该受控fit入口、父模块叠加、原身份保留或三个测试的静态阻断。
可作为先行upstream阶段；原最简单经验均值语义未改，也没有升级为一般NDU/闭环学习保证。
真正的CellUpdatePort适配、成本计量/失败清账及memory边界仍是后续明确未闭合项。
本次仅文本/JSON/原字hash/精确文本逆差检查，0 H、0 refs、0科学或模型运行。
