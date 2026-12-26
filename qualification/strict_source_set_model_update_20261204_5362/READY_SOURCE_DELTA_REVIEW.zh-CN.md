# Ready 源码 delta 静态复核

原 initial job 1a243b1ced9-e37d-c814 已 authoritative succeeded / exit0、无 timeout、日志完整持久。initial fmt 1.317399594s；scoped fix 296.378729377s；ready fmt 1.670179252s，三条原命令全部 exit0。此前没有任何 test/final stage marker。

待测试 ready tree：1df6789f93b8aa5dcb50d927bfa5b41526a350b4。本次逐字节重读全部 47 个候选路径，SHA 与 mode 全等于 ready.tree.json。

候选内只有新增三份 Rust 文件相对 prepared 输入变化。其变化全部由第一条 fmt 产生：导入拆分、行布局、表达式型 closure / match 的等价 brace 包裹与 trailing comma；查看完整 token delta 没有新增/移除调用、条件、预算、domain、grant cover 或断言。支持文件 0.lock 与格式化后的 0 . lock 的词法差异是本次轻量 token 读取器对 tuple field 的切分差别，不是 Rust 语义变化。这个 token 读取器不是编译器/形式证明；归因同时依据原 formatter/Clippy 前后逐源 receipt，并进行了人工静态核对。

Clippy 对全部 47 项 candidate 没有任何修改；它只产生预先固定的 cell_split_owner_tests.rs 与 cognitive_context.rs 两处已知 mechanical after SHA。恢复前后同时校验原 before SHA、Git baseline SHA 与 mechanical SHA，并恢复真实 POSIX mode 0600。恢复后的整个 candidate 与 ready 完全相等。最后 ready fmt 零变化。

新的三源 SHA：
- production 69dad06a98907a4ad7505a90622d13808b409790e505fbd665b55275c2d3a606
- integration tests ff30b1616a3c6e186103d3767a4947fb9ac652da895383d505a770622a2ff419
- support ea561a09ec056860b3ac7de6c142adc1d44ef42f825f426d77bc8deddb2a5944

原静态独审报告 8bf45214103ac6bee298cbc637c7a17420b8e010a14c0e5ecd6da27bfd2fd81f 绑定 prepared 三源；本报告记录其到 actual ready 字节的已审 formatter delta。没有把旧源码 SHA 冒认为新字节，也没有继承旧阶段测试资格。

尚未启动 strict/raw/Neuron 测试。本复核允许按 root 已授权计划继续这些 gate。完整 ready overlay 47 文件另存 ready-source-inputs.tar.xz；它是以已固定完整基线为基础的 overlay，不是全仓库副本。full Git tree identity 已在 ready.tree.json 与 ready.git-tree.json.gz 中保存。

恢复期间全主机 durable inventory 分页返回 source entry bound exceeded，故未声称拿到全部主机历史；实际 original initial status、项目 create-only stage markers 与稳定 phase idempotency keys 仍可用于避免重复。同一 runner 的非阻塞文件锁及阶段 marker 禁止并发/盲重发。
