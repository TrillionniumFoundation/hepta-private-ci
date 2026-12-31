# 有限计数置信半径与受控漂移账本：真实 crate 接线

本后继基于已合入 bundle journal 的根固定源 `6e5fed6ce09d198b2f3332e2e0bca40ad6a59a60`，仅向 `codex-hepta-bellman-operator` 增加两个 private module、各自原测试文件，以及 `lib.rs` 的 2 行声明与 12 行显式导出。

有限计数的 module/tests 原字节来自 `4a5424643b5e002ef8f731ffdec821910bcea628`，6 个命名测试、22 次公开 API 调用；漂移 module/tests 原字节来自 `dda22492fbf09716310c5bd915d485ec9eeb4e22`，10 个命名测试，其中一个以独立历史距离 oracle 检查 55,550 个有限二元律前缀。四文件逐 Git blob 匹配，未改公式、输入、拒绝条件或断言。根 `lib.rs` 与旧 4a 所用基底不同，本后继只插入必要 14 行，不拷贝旧 lib，不覆盖其他接口。

这修复研究模块尚未进入真实 crate 的工程缺口。源码冻结时仍为 0 Rust 执行，编译、公开导出和实际 16 项结果须由下一份独立 GitHub hosted 资格原件给出；此前 journal13、Agentd27、Python 参考或 ROG 准备均不转为本源码资格。Cargo.toml、两份 lock、nextest profile、原默认 workflow 和测试 timeout 不改。

两组函数并置不意味着统计假设自动相容。计数置信函数要求固定完整结果域、预先固定样本量及 iid 真实观测；不能直接把该半径当作自适应或漂移数据的有效统计覆盖。漂移组合函数只检查给定半径与同一行的 count/outcome/precision 匹配，真实统计覆盖、有效 TV 漂移上界、完整行注册表、原始来源与版本所有权仍由调用者提供。`Statistical` 分支可能向外取整为 1，消费必须看真实分数，不能把变体名当有信息或自然校准通过。

原 6 项和 10 项将用两个明确的 `just test --lib <module>::tests::` 过滤器在同一固定源码执行；准入要求各自完整名称恰为 6/10，不能用编译成功、零执行、忽略或别的测试代替。全部通过才 `just fix --locked -p codex-hepta-bellman-operator`，随后 `just fmt --base 6e5fed6ce09d198b2f3332e2e0bca40ad6a59a60`，不后测。格式后源另记派生身份。

新资格环境拟使用原成熟 GitHub Ubuntu 24.04 工具入口，Rust1.96.0、nextest0.9.103、just1.51.0、uv0.11.3、local profile；共享6600秒，job120分钟，编译并发2。它不是原未能派发的 ROG 1CPU/2GiB/540秒对象，不沿用那个资源或执行身份。没有模型 forward、训练、采样实验、自然任务质量或 foundation model 收敛声明。
