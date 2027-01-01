# C28 最终 checkpoint 修复交付

本包包含已验证的源码提交及其精确元数据直接子提交，供根线程按现有分支正常 fast-forward 发布。子代理未写入远端。

- 基线：789696240ca79e80c703f76a939fa8a83385c29a
- source：da387fceece424812818a3b11823d46e37bf9356
- source tree：0b32b0b61e832332c2f2a10f848ce7e837a2b426
- metadata：ee99419a7c773f9d1ca1d940faf5bd7b0031915a
- metadata tree：02ba0f861234e4b64b73bee64d87ea7c51887204
- 两条提交的 author/committer：HeptaRuntime，102159240+ProfHepta@users.noreply.github.com，统一 UTC 2026-12-31T10:50:26Z，raw header 均为 +0000。

## 修复与来源范围

外部 checkpoint 长度在任何路径/锁访问前以 checked_mul 和 checked_add 拒绝，恢复预期 InvalidConfig 分类。namespace lock 成功后立即进入私有 PID-aware RAII guard；构造前错误与正常销毁均结束逻辑所有权。同一获取 PID 才显式 unlock，继承子进程析构不解锁活父 owner。未引入重试掩盖错误，也未改变 journal 格式或原 InvalidLog 拒绝条件。

C28 源码相对 C27 恰好 9 路径，新增覆盖 3 路径，固定 donor 5 个，累计 835 项。52 份历史 v2–v27 envelope 保持原字节。metadata child 恰好 2 路径；父子身份和全部 donor 均由原守卫复核。

## 本次精确 source 的实际执行

- 原 cargo test --locked -p trnm-checkpoint-store 只执行 1 次：90 个 Rust harness 测试通过，0 failed，0 ignored；其中 cold_recovery 15/15。
- harness=false 的 fork_drop_owner 是独立程序：真实 Unix fork 控制 PASS，单独记录，不混入 90。
- strict Clippy：all-targets、all-features、-D warnings；fmt；locked Cargo metadata：通过。工具链为 Rust/Cargo 1.95.0。
- V28 来源负控 44/44；项目边界 191/191；git diff 检查通过。
- staged metadata 原 pre-commit、提交后原 pre-commit、原 pre-push dry invocation、独立 V28 structure-only、dev preflight、diff 检查均通过。
- 完整提交树 Markdown：1356 个 Markdown，9073 个本地 inline link，0 个错误；独立检查器控制 12/12。使用当前原 checker 的同一 fenced/inline grammar，不检查 fragment anchor 或 reference-style link；未将其记作完整 check_repository 执行。

## 保留的失败与限制

C27 cold baseline 是 14/15。旧 b0 source 第一次为 45 pass / 1 fail，定向为 1/1，同源重跑为 88/88；后续独立并行诊断真实复现 lock authority namespace / WouldBlock / errno 11。中间 authority-Drop-only 候选的两次 89-test 通过属于其旧字节，不能计入最终 RAII source。原实现 retained-alias 负控、移除 PID guard 的真实 fork 负控、移除 RAII Drop 的构造早退负控均真实失败并保留。没有确定原并行失败中具体持有 descriptor 的进程，也不宣称任意系统调用故障都有释放延迟上界。

初次元数据生成器尝试增加 source_state 字段，被未修改的 exact-fields 守卫在写入 metadata 前拒绝。已将来源描述放入既有 observation 字段，并将非 committed overlay 的 tested_source_commit 留为 null。失败回执保留，源码/守卫未为此改变。

生产、迁移、私有原语料执行等资格保持 false。structural 状态仍为 PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO。本包不代表全链生产验收，也不代表 V2/QR 分支已产品整合。Linux 是本次实际平台；Solaris alias 控制和非 Unix fork 不应描述为已通过。

## 发布与回放

PUBLICATION_HANDOFF.json 给出精确树、父、字节 hash 与发布约束。C28_GIT_DATA_PUBLICATION.json.gz 使用根线程指定的双提交 schema；每条只含相对唯一父变化的完整 UTF-8 文件。必须先复核远端父仍是 C27，再创建并核对两条对象，最后一次 force=false 更新现有分支。不能将不同 source SHA 与此 metadata 混用，也不能先发布 source 节点。

C28-publication.bundle 需要已存在 C27 基线及其历史；本包不是无前提的独立仓库。外部执行回执中的 ROG 路径保留原执行位置，归档移动不自动改变历史路径绑定。history 和 phase1 包仅供失败与候选回溯；当前最终身份以 PUBLICATION_HANDOFF.json 为准。
