# 真实 owner 标量导出：源码与正常验证入口

生产源码已按两个连续提交推送到 research/ndu-production-binding-282018-r399-v1：
- cedaebc2373aaf04eae49252f99b4069b750116b：4 个产品源码文件，296 行变更。
- f9ecbea454eca01ac65b4b2d388663b95b0fa075：3 个回归文件，450 行变更。

此次完成的是从真实 native handle 到原 LedgerWriter 的只读导出接点。请求经过原有界队列，在同一个 writer 锁内验证当前完整签名 freeze 并读回原始记录。请求 episode 列表必须与完整 active Decision 集合相等；Pending、Censored、Unknown 和 UnclassifiedObservedScalar 各自保留，未完成或撤回结果不填零。原始 CreditBatch 保留，未被命名为 paid fee。

固定源包 331f41f637284f90ad153c450cf5094fe0898fba（1158869 B，SHA256 deb002d9de833cde65e9ec036109bf6ff18e9b92aed3caaf838883f5f56ae03e）含 70 成员、完整前后像、四例、支持源码和静态范围。独审包 56ebda7d4a635ba8aab7bb752d60d94f39ea7673（38551 B，SHA256 3c500c78551ea193d23e42bd1319af613a3f2aa16ed81f008a849e7c91f1eedb）与消费者补充 de5b75bebd41800d7298117b6a822486cbd87707（873929 B，SHA256 30a407007cbc4a6da8014c6c2d439bd754b75f2986f4045c7467d977da875773）独立保留。

根复核对三包共 134 个成员与各整包长度/SHA 均相等（672e81，exit 0）。发布前又读回五条完整前像及两个新路径的明确 404；提交后全量后像逐字相等。GIT_SOURCE_PINS.csv 记录七个最终 Git blob。源码审阅和这些字节检查不计 Rust、模型、求解器或生产观察的执行。

## 正常验证状态

本目录登记时 exporter 的 Rust 仍 UNRUN。后继正常验证 V3 应在完整 main554 checkout 上合并既存三条绑定/fixture 修复与本次七后像，共十目标；保留原构建合同，执行 agentd 和 infer-worker-host 的正常 TEST，然后 agentd FIX 与全仓 fmt。V2 是先前绑定修复的独立运行，不能用它通过与否替代新 exporter 的验证。

V2 控制器默认每个目标在基线存在，且仅允许 M。V3 要补齐两个新文件的 before_absent、固定 Git tree 与真实路径缺席、create-only 写入和 index A。SOURCE_CHAIN、回归定义和两份审阅保留创建时的 SOURCE_ONLY/UNRUN 状态；它们是实际 source contract，不是后来的运行结果。

## NDU 接入仍需闭合的语义

相同 unit digest、cohort 和 witnessed ledger 本身不能证明这些数值是同一策略的净终端回报，也不能证明结算费用、输入分布或策略覆盖。下一层应绑定完整 policy/run/action 身份及独立费用/终端含义，再形成可供 NDU/MM 控制的随机变量。历史导出在撤回后仍是历史对象，后续接受或参数更新必须再次经真实 owner 校验。

消费者补充将发现的 56 个 Rust 路径绑定到 main554；发现索引并非固定树的穷尽搜索，因此不计新的 canonical 全仓语义覆盖。后续正常编译检验实际默认依赖闭包。
