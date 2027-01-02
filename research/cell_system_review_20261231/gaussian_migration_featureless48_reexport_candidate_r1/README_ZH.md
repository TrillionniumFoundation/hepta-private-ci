# Gaussian migration48：测试重导出的最小后继候选

日期：2027-01-02。状态：可审阅静态候选；未编译、未做新资格执行、未选择、未部署。原生产源码、冻结 capsule、控制及失败结果均未修改。

## 1. 解决哪一个实际失败

原 run 53306869735、attempt 1、job 165085002842 的 scoped_fix 返回 101。该步骤实际执行 just fix -p codex-hepta-neuron --locked --offline --no-default-features；原 recipe 包含 cargo clippy --fix --tests --allow-dirty。

原完整差异证明该步骤删除了父模块中的 GaussianPredecessorObservationV2 重导出，随后 cell_gaussian_origin_tests.rs 第 8 行的测试导入发生 E0432。类型仍在私有 view 模块中存在。原资格测试执行数为 0；这不是 52 项断言失败。

完整失败归档为 artifact 18471100916，18,261,577 B，SHA-256：
b36f3f10fcec2391dcb787b4bb5274a875de1f7720782d82bd0fd7ad73bd6d8a。
已保存原 ZIP、全部 76 成员、三个完整源码阶段和原 job 日志，诊断位于任务私有目录 migration48-failure-private。本候选不覆盖它们。

## 2. 唯一父像：原运行实际 fmt_initial 末态

本补丁**不以失败后的文件为父像，也不直接套在未格式化原输入上**。父像为该原归档成员：

gaussian-migration-featureless48-53306869735-1/evidence/gate/fmt_initial.source-capsule.json

完整 capsule SHA-256：
cdf5742535f5947b49d2d2869c6926da755b7e4f3c137bb9963d2524f1b7b442。

控制 commit 为 1123f069fb3cdad4713ba4300fa17ca32bd7518b，候选生产基线为 dcf5832b31b24b0d8463a5d5b29901f5515d0f44；两种身份不能混用。

| 文件像 | 字节数 | Git blob | SHA-256 |
|---|---:|---|---|
| [完整父像](parent/cell_journal_gaussian_origin.rs) | 12,135 | b1b16bfdb8b6ca8f68e06d8136f56d6ddbbd7f87 | f21eefe39927947fd6e466fc47bef92ad575c6642933410381faab38032cc619 |
| [完整候选](candidate/cell_journal_gaussian_origin.rs) | 12,148 | 72a35420f82f5a4bbd0d59fe83a393c7ecbe95a7 | 5cccb5b4047c45165f4edf9ba4b6f003d7aab81b3063f27b7a51816e414a429b |

真实路径是 codex-rs/hepta-neuron/src/cell_journal_gaussian_origin.rs。两个文件像只存于本研究目录，不是生产文件替换。

## 3. 唯一修改

[REEXPORT_TEST_SCOPE.patch](REEXPORT_TEST_SCOPE.patch) 仅在已有重导出前增加 13 字节的一行：

    #[cfg(test)]
    pub(crate) use view::GaussianPredecessorObservationV2;

patch 为 371 B，SHA-256：
a1f3cadcba4a0a6995c7c3ece4a0b13f71ae6e92aa02eda20c0b0abe39d3ac00。

删除这一个属性行可逐字还原父像。原 48 文件集合仅此一处变化，其余 47 份身份不变。本候选不把失败 scoped_fix 中另外四个文件的自动修改混入这次最小变更。

这不是 suppress lint：没有增加 allow 属性、关闭检查、扩大模块可见性或删除测试。cfg(test)=true 时保留原重导出和原测试导入；cfg(test)=false 时不再声明这个测试专用别名。底层枚举、变体、函数、字段、权限和运行语义不修改。

## 4. 使用核对及其边界

[USAGE_AUDIT.json](USAGE_AUDIT.json) 保留完整逐文件身份、精确标识符引用和 52 项测试定义映射。

完整 48 份实际格式化源码中，该标识符有 12 次出现：

| 文件 | 次数 | 用途 |
|---|---:|---|
| cell_gaussian_origin_view.rs | 6 | 枚举定义、字段类型及模块内部构造/返回 |
| cell_journal_gaussian_origin.rs | 1 | 本次处理的父模块重导出 |
| cell_gaussian_origin_tests.rs | 5 | 测试导入和 Seed、Observation、MigrationSource 匹配 |

其余 45 文件中没有该精确标识符。可见测试链为 cell_journal.rs 的 cfg(test) tests 模块，经 cell_journal_tests.rs 的 gaussian 模块，再到 cell_gaussian_journal_tests.rs 的 migration_origin 模块。没有改变两个不同枚举的含义，也没有采纳编译器的相似名称替换建议。

52 个计划身份中的 44 个函数定义位于原 capsule。其余 8 个定义位于原树中的 cell_parent_fence_tests.rs、cell_parent_fence_fault_tests.rs、cell_parent_fence_replay_tests.rs。根据原 fmt 完整树清单中的 Git blob，额外只读取回这三份文件、cell_journal_tests.rs 和 Cargo.toml；全部重算长度、SHA-256、Git blob 匹配。五份上下文均无该标识符引用。

因此，52 个计划测试都已静态映射到固定源中的函数定义，但**没有完成新的 nextest 发现或执行**。词法引用核对也不冒充编译器完整名字解析证明。

原 Cargo.toml 声明 default=[]，本资格命令仍明确使用 --no-default-features。本建议只推进该无默认特性的资格路径；memory-cell-qualification、gaussian-pairwise-native、gaussian-pairwise-forecast-native、hia-native 等其他显式 feature 及其组合没有在本次编译验证。若其消费者需要父模块的这个别名，须根据实际消费者另行审查，不能从这里推出全 feature 兼容。

## 5. 保留的验收条件

[CANDIDATE_MANIFEST.json](CANDIDATE_MANIFEST.json) 固定原协议身份、完整 52 项名称、11 个不可变上下文路径、资源与原接受条件。没有删减测试、放宽计数、增加自动重试或改变 owner/权限。

本次唯一执行性静态检查是：对原父像的私有副本运行 git apply --check，exit 0、stdout/stderr 为空，父像字节未改变。没有运行 Rust 格式化、fix、clippy、build、test，未执行归档内程序。

后继仍需真实验证：

1. 根代理审定新的源集合/capsule 与控制绑定，保留原失败身份；不能把原失败改称成功或复用其测试成绩。
2. 按原 format/fix/clippy/build/list/test 顺序执行，保留完整部分修改，确认该测试专用重导出经 scoped_fix 后仍存在且两个编译目标可通过。
3. 实际 nextest 清单应完整覆盖原 52 项身份，之后有同一已固定测试 ELF 的 52 项非忽略通过、重试零、JUnit/原日志/退出码相互一致。
4. 原资源上限、11 个不可变上下文、完整原件保管、终态和清理要求全部保留。
5. 本候选只解决已观察到的首个可见问题；其他尚未到达的编译或运行问题仍可能出现。

本目录没有新的冻结资格 capsule，没有 dispatch/rerun，也没有 GitHub mutation。它提供精确父像、完整候选及可独立审阅的最小补丁，供根代理决定后继实施。

