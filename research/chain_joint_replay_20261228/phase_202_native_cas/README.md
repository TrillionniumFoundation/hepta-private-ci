# B06 同一发现请求内的已确认时钟复读

**[已实现]** 独立试验树 `b83ec8ca57a014eaebce216e3daa77e5127c1b09` 为经典 CDP1 客户端增加仅限当前请求的复读路径。父提交是 `db73cd192f57f1ed6e9f98d14e9fa1b15deb5087`，父树是 `bfe65a15dbffd956c818c689b3d6ba99cdd0276f`。本次无远端写入、无生产放行。ML-DSA 配置、其他源码版本和第三方运营域没有纳入本次验收。

**[已验证]** 首轮独立原生执行通过 8/14。通过数由新增用例 2/2、原目录用例 6/9、原 TCP 用例 0/3 组成。14 个测试均实际运行，消费者重启项显式使用 `--ignored`。程序从原有明细和额外测试中列出 1,003 个名称，实际执行范围仅上述选择器。同一程序开启 Rust 简短回溯后，另行复核所有首轮失败的目录用例共 3 项，通过 2 项，保留全部原始失败。

## 行为与可验证的边界

**[已实现]** 每轮发现开始仍更新元数据，每次接纳记录、处理相同记录、发布记录、独立读取，以及空结果收尾仍通过原始比较并交换操作更新持久时钟。请求对象绑定目录、完整请求、绝对截止时间和最近一次已确认修订。收到有效帧后的纯观测，以及有实际候选观测时的最终复核，仅在数据库当前秒与本次时间相同、数据库修订与目录持有者已确认修订和本次请求修订三者相等、修订非零且未达上限时，复用已持久化的时钟。向前跨秒或其他操作改变修订时回到原更新路径。倒退检查失败立即拒收。

**[已验证]** 新增的两项原生用例核对了首读、首次接纳、同秒复读、重复记录再次接纳、另一发布改变修订、向前跨秒、向后观测、关闭后重开、持有实际共享读事务及已到期拒收。首次接纳后的同秒复核读取原始文件前后字节一致，SQL 总变更数不增加。额外发布后复核重新读取较高序号并写入新的元数据修订。持读事务阻止同秒复核成功，释放后可使用原时限重试。上述断言中每个发现对象有各自的 10 秒截止时间。测试还单独创建其他提交与重开操作，整个测试进程的总用时不等于某个发现对象的时延。

**[已验证]** `contract.py` 逐段比较两个树的真实代码，核对现有公告和服务端处理、客户端资格判断与选择、写入与提交后行级确认、数据库打开、时钟更新及读回校验的原样区段。始终保留 SQLite FULL、DELETE、BEGIN IMMEDIATE、独立事务复核、到期检查和原客户端 200 ms、服务端 250 ms、整体 10 秒预算。复用逻辑不缓存行、服务端回复、网络预算或租期。

**[理论可行]** 假定同一目录的合法持久化更新均经原始时钟比较并交换操作，且没有整库回滚。同一修订在目录和本轮客户端均已成功观察到，表示没有其他成功更新插入其间。数据库时钟与当前秒相等时省去写操作仍能保持已有时钟下界，后续读取必须在新事务重新核验全部行。未确认提交会造成数据库修订与已确认值不一致，必须回退。此推导依赖现有存储前提，无法证明不受控主机条件下的数据可用性。

**[理论可行]** 在一轮含一份合规回复、一次实际接纳且结果非空的操作中，假定每一步均处于同一秒，修订已初始化、远离上限且无其他提交，原有首读、收帧复核、接纳、最终复核共四次元数据更新，候选剩下首读与接纳两次。若跨秒、发生插入更新或当前修订无法确认，节省会减小，可能为零。修订刻画实际持久化更新次数。未测量此候选减少的系统调用数，不将 SQL 计数折算成吞吐或时延收益。

## 原生记录

[已验证] 本次以 HeptaRuntime 的 ai395 独立记录为准。验证前将本机先前试验工作副本复制到新的私有目录，仅在该目录恢复已核对公开父树的两处试验文件。父树 5,694 个工作文件可逐项核对，36,222 个仅属于 `evidence/` 的稀疏索引路径无本地工作副本。四项改动涉及开发说明、目录实现、客户端调用、新增回归文件。构建使用 Rust 和 Cargo 1.95.0、离线锁定依赖和独立输出目录。测试使用 ext4 259:2 的持久临时目录。开发预检、暂存预检、格式、构建与严格 Clippy 均以实际命令回执为准。

- Cargo.lock 的 SHA-256 为 `86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e`。
- 可执行文件的 SHA-256 为 `11c6135a0d722136cf5518ed7894f3f5eb54174d952703f16960bc531c6a96aa`。
- 测试名单的 SHA-256 为 `389d013247e381726a9491bbb35ea7b4edb36fac5166867a6d4c69645527f85d`。

| 索引 | 选择器末项 | 原始退出码 | 进程耗时（秒） | 单独回溯复核退出码 |
| --- | --- | ---: | ---: | ---: |
| 0 | `same_request_reads_respect_readers_and_the_original_absolute_deadline` | 0 | 3.520 | — |
| 1 | `same_request_reads_reuse_only_the_confirmed_second_and_revision` | 0 | 10.237 | — |
| 2 | `lookup_commit_contention_keeps_original_deadline` | 0 | 4.070 | — |
| 3 | `lookup_owner_contention_keeps_original_deadline` | 0 | 14.440 | — |
| 4 | `lookup_writer_contention_keeps_original_deadline` | 0 | 18.447 | — |
| 5 | `publish_commit_contention_keeps_original_deadline` | 101 | 28.327 | 101 |
| 6 | `publish_owner_contention_keeps_original_deadline` | 0 | 24.209 | — |
| 7 | `publish_writer_contention_keeps_original_deadline` | 0 | 22.217 | — |
| 8 | `first_publication_rebinds_reads_and_reopens_without_metadata_writes` | 101 | 21.954 | 0 |
| 9 | `server_lookup_reuses_only_a_confirmed_clock_and_rechecks_after_reopen` | 0 | 29.912 | — |
| 10 | `server_lookup_still_waits_for_commit_and_preserves_the_original_deadline` | 101 | 35.469 | 0 |
| 11 | `discovery_and_cell_requests_share_original_connection_and_actual_byte_budgets` | 101 | 83.508 | — |
| 12 | `provider_identity_survives_budget_refusal_and_consumer_process_restart` | 101 | 32.921 | — |
| 13 | `first_manifest_read_preserves_cold_warm_status_and_exact_rejection_counts` | 101 | 40.032 | — |

**[已验证]** 六次原始失败均退出 101。三个目录用例均报告 `discovery absolute deadline`。索引 5 只定位到 `directory.rs:769` 的宏展开，无法从原输出区分宏中各次操作。索引 8 在 `directory.rs:897` 的通用发布闭包失败，该闭包在原用例调用三次，本次日志不能还原具体第几次。索引 10 在 `directory.rs:848` 首次接纳时失败，尚未建立共享读者。

**[已验证]** 三个原 TCP 选择器中，仅两个进入了真实公告。索引 11 和 13 在第一次 kind=2 的 reply_header 阶段分别耗时 204,822,868 ns 和 200,762,970 ns，读到 0 字节后返回 WouldBlock。索引 12 因 `tests.rs:280` 的原始 `CellStoreV1::pack_file` 报 CacheWriterBusy，未进入实际公告与消费者重启。三个用例均未到达本轮新增客户端复核路径。不存在三次成功查询或三次已发公告。不能用这三次测试推断优化后的端到端性能。

**[已验证]** 另行复核在首轮构建流程结束后进行，原可执行程序、临时卷、选择器、测试线程数与各时限不变，添加 `RUST_BACKTRACE=1`。索引 8 与 10 此次通过。索引 5 再次退出 101，本次堆栈包含 `sqlite_contention` 与 `assert_retry_preserves_sequence`。根据未变化的测试宏顺序，阻塞期拒收、快照保持及 busy_timeout 恢复的断言已执行完毕，错误发生在释放读者后的重试链。函数内重新发布和紧接的读取各有一个 unwrap，现有回溯不能区分两者。首轮同名失败没有堆栈，不倒推其内部位置。追加回溯改变了观测条件，复核结果与原始通过数分列。

**[未解决 / 纯概念]** 本次复读优化无法消除首次新公告所需的持久写。任何较慢的同步都可能耗尽原时限，客户端还没能进入上述复读路径。各时段的其他负载与存储等待无法从本次日志直接分离。一次失败不能归因于特定其他任务，再次通过也不能消除首次失败或证明稳定性。生产验收保持关闭。

## 离线复核

解包到空目录，使用 Python 3.10 以上版本在该目录执行以下命令。仅依赖标准库，无需访问网络或重新运行原生任务。

```sh
sha256sum -c SHA256SUMS
python3 -B verify.py
python3 -B tests.py
```

`candidate.patch` 是实际格式化、测试和 lint 所用的 Git 完整索引补丁。`collect.receipt.json` 保存分层 Git 树记录、实际相关源码、命令摘要、测试名单和 14 份原始日志。`witness.py` 从父树和候选树逐层核对所有改动及未改动兄弟对象的 Git ID。`verify.py` 离线复算补丁是否精确生成对应文件、测试名单及退出码。`result.json` 列出各次的精确纳秒和日志摘要。回溯复核独立存放于 `retry.receipt.json`，汇总保留两组结果。历史工作脚本只供审阅，离线复核不会执行。回执是本次环境内保留的观测，不能代替外部独立签证。
