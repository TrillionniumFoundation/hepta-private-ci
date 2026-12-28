# 同一私有 cohort 坐标反传：独立源码审阅

## 结论与审阅身份

对 source-only 包 d3b8d0f61b2f3724c00ed0f393bcfea74ae1919d（511755 B，SHA256 8e1d0f39ee0492f2532de724831a8506a7ab823bae6317c50b9f58f82041514b）的限定独立审阅，未发现需要阻止后继正常 Rust 资格的确定数学、可见性或计量接合错误。

这是静态审阅，不是编译或测试通过。本人没有调用 H、Rust、Python、模型、primal、pullback 或任何数值参考入口。本次实际执行仅为原文取回、53 成员 bytes/SHA核验、三父文件七 hunk双向文本重建及20项 authored测试清单接合。旧数学/原343测试/当前52门均不升级为本增量实测。

已全文读五个新生产模块、三份新测试及其20项测试、共享纯助手和两个原测试、完整新episode文件；另读薄注册/错误映射、原valuation类型及solve、WorkMeter及fixture定义的相关完整块。声明与证明、结构费用及失败合同亦已核。没有逐行重审全部包内历史源。

## 1. 私有所有权及可见性

公开计算入口是 EpisodeCohortV2::continuous_coordinate_pullback(&mut self)。它没有外部primal、receipt、权重、counter或control参数；source、partitions、valuation、credit、retained全来自同一私有State。只在原valuation的receipt存在且完整绑定/形状接合后反传。public getter返回共享引用或固定大小Copy副本，不能据此把一个外部进度替换到owner。

run::solve 的 pub(in crate::cohort_event_source_v2) 与上层 pub(super)重导出范围一致，没有把私有数值入口开放给crate外调用者。types字段的pub(super)落在credit模块；bounds/run/walk/terminal作为其后代可访问这些字段。原纯助手通过两个词法type alias复用，不创建GraphProgress、图receipt或新counter。测试helper的pub(in crate::cohort_event_source_v2)与episode sibling测试所需范围相符。

借用模式是先在operation内完成互不重叠的State字段借用，返回()后再返回本owner的receipt共享引用；没有将栈上临时meter或输入引用存入返回receipt。progress虽有Default，但没有公开导入owner的接口。

## 2. 数学及单位

在固定单位行质量、固定公开分区、固定post程序和原成本/时钟合同下，原primal为等待行 F(E_a,条件mean) 与Done后的 F(E_b,组内terminal mean)。代码反向按age正序运输到下一age和Done；Done再按原组人数分到每个原terminal行。没有将当前等待flow分别套到各Done后再平均。

局部导数 A=16E/D²、B=4Em(4+m)/D²（D=4−(E−1)m）与共享助手的 F_m/F_logE 对应。原mean/E外包误差留在局部导数区间中；incoming、local乘积、原count/total直接floor/ceil和原序累加给保守连续坐标外包。不是对定点rounding程序自动微分，也不产生law/posterior Jacobian。

terminal gross/net信用相同，cost信用取负并交换端点；同一Done fee和C0分别按原行序累计。逐行cost视图与聚合fee/C0视图不可在下游重复加成。公开组中的费用也不可按hidden行独立变动。零post duration的E=1不意味着连续log(E)偏导为零；测试专门保留这点。返回raw/Q为对real坐标的导数，对raw Q32输入还需再乘2^-32；对原exponent numerator还需2^-38。

同一公共组的两个hidden行仍共享program，虽terminal gross可不同，其单位质量credit相同。诊断读取隐藏终端字段不授予actor新的可见信息或决策权限。source/receipt继续synthetic和DENY_ALL。

## 3. 预收费、单调账户及有界存储

入口继续原operation及独占EpisodeWorkMeter；没有重新创建EpisodeCounter、LocalWorkMeter或新的WorkControl。正费用最终由原counter原子提交，原deadline/cancel/首失败仍生效；public work镜像不成为重置或续费凭证。

原成功路径收费式核同：
W_new = 2305 + B + 4624(N+A) + 6160(K+G)。
其中2305来自1+1024+1024+256；validation和finish的每项费用为4096+16；local为2048；edge/terminal分别512。B是实际Rust类型size_of按容量计算的请求元素字节，源码checked累加后在任何新数组分配前付费。该式是源码结构费，不是CPU、系统allocator或物理时钟测量。

新增保留槽 N+2K+4G+A+1 分解与实际push/数组一致：binding1；age incoming K；done incoming G；post mean G；fee G；locals K+G；edges A；terminals N。whole-room检查在binding复制及大数组分配前；每次追加仍保持原retained上限。shape先限制N≤16384、G≤1024、K≤11及A≤G+K；小型shape遍历属于已付固定binding工作。正收费失败时不继续对应数组/算术阶段。

原meter保持报告与私有counter的offset接合。追加credit从已发生spent继续收费，没有把既有source/primal免费化，也没有因为未生成新receipt退款。

## 4. 正常错误、unwind及历史receipt

credit在首次fallible工作前标started/in_flight；正常Err保存first_error，catchable unwind使in_flight仍真。原OperationGuard同时使共享账户拒绝继续。entry拒绝、已完成后重入、缺source/primal和共享账户失败均不能通过重新调用开新预算。

local先保留arithmetic/incoming；每个已返回derivatives、mean、logE立即写入进度；edge保留contribution/after；terminal保留gross/cost及两种费用累计。checkpoint失败后这些内容仍可查看。最终checkpoint前不publish成功receipt；即使各行complete，最终拒绝仍receipt=None。已经成功的旧receipt可以作为历史取证保留，后来的拒绝不使该episode重新可用。

权威收费值是私有counter；若极端unwind在counter提交和镜像更新之间，reported_work可能落后，合同已明确这一点。此实现也未声称进程abort/OOM/宿主丢失时已完成durable落盘。

## 5. 测试与静态接合

20个新测试分为5数学/同源、5结构、10owner/错误前缀；清单逐个与源码函数名一致。原共享助手的两个测试及数值body全文逐字不变。新测试显式导入pretty_assertions；父fixture的可见性、WorkMeter/WorkMeterError、字段getter、same-owner完成顺序与所用构造签名相接。

核对覆盖：
- 原primal字节/调用数不被反传重做；
- m=0及m=−4端点、E=1的logE偏导；
- hidden同行、65行精确count比例、11tick而非擅降到9；
- 共享费用/C0及source原行序；
- 相同counter、入口余额不足、重复调用；
- local/edge/terminal/final checkpoint的正常Err和catch unwind前缀。

这些仍是未运行测试。注入失败的cfg(test)包装器把每个正charge委托给原独占meter，不伪造健康账户；其默认prediction profile不影响本反传，因为此路径没有prediction调用。新20项不应被旧参考结果代替。

## 6. 后继机械合并边界

三父文件七hunk已独立正反重建：cohort_event_source_v2.rs、cohort_episode_v2.rs、lib.rs。其余五新生产和三新测试须按本包原字落位；492e助手两物理文件与现成同名文件必须exact-equal去重。

包内readonly episode_work.rs（8686B）与episode_work_meter.rs（3513B）是历史pre-format副本。我用当前52缓存的8917B/f6e0328afb7c113170a68e3aef9b4c9eb9512d403c727038c6cb3f5a5888d1b5及3617B/843fe553c04cd9e506fd2736a3b12581a20d701be40864095d138e23405afbd3全文差分核实，差别为换行/尾逗号。它们只用作接口来源，不能覆盖当前52或其未来实际post-FMT父。

lib与75b/492e/c609有重叠，必须对未来实际父机械合并薄注册并保存变换，不能用本包旧父整文件覆盖。当前52 caller修复仍独立进行，本审阅没有安装本增量、派发后继门或确认未来组合可编译。

## 7. 仍未闭合

正常Rust资格、formatter实际行数、最终组合caller registry及完整依赖接合仍待真实门。任意权重primal/law导数、共同θ的概率和posterior项、参数VJP接合、自然观测来源认证、owner采用和实际物理费用均不由本坐标诊断闭合。固定私有估值及公开分组假设必须保留。
