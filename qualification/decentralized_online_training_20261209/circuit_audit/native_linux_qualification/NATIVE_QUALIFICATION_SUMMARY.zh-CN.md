# Cell action contract：真实 Linux 原生资格已通过

## 固定身份

目标 base 分支为 `research/cell-circuit-semantic-router-evidence-20261208-7846`，base commit 为 `50ce475aaa7ad687ad14091238a254eb1ac5ae8c`，完整 base tree 为 `093e6ed0d966f938da759d61e95c77a5791c1fe3`。本次实际执行源码为本地 commit `c45ac5edf113e18ece692b07078a2733303dfcd0`，完整 tree 为 `3abff7ecbbd9453bbfc47be003e214dbca869a7b`。其相对 base 的 8 个文件及精确内容 SHA-256、Git blob、字节数、可发布副本路径均在 `PUBLISH_MANIFEST_C45.json`，副本直接来自该 commit，不取可变工作目录。

实际 Linux x86_64 ELF 为 314,697,824 bytes，SHA-256 `c258627989653cf09d4bf4e08be40cb6141c8023f3d282d8147866fd13c39e1c`。编译器为 source 所指定且主机已安装的 rustc 1.96.0，commit `ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96`，LLVM 22.1.2。现有 `build_native.py` 使用真实 Cargo 库及 Rust driver；没有 Python native 替身。具体命令、3 个 native 源文件和 9 个 rlib 哈希见 `small_receipts/native-build-v4-retry1/BUILD_RECEIPT.json`。

## 本次关闭的有限缺口

原数值 profile 未绑定有序语义标签；相同 logits 可被相反 action tuple 解释为不同动作。修复把 action 顺序、native 专家路由规则与 margin、router uncertainty、语义动作唯一最大值规则和 child uncertainty 绑定到 v2 输出合同，并进入已有 native policy 身份。所有 profile 生成器和 qualification 的 greedy 子 profile 均迁移。Rust loader 拒绝自相矛盾的新结构化合同，Python port 拒绝冻结后变更和旧模糊 schema。

2026-12-09 的真实 Linux `desktop` 原生任务 `1a25a439419-e37d-22358` 已 authoritative `succeeded`、exit 0，日志完整、无截断，三项资格均通过：

| 资格 | 本次实际结果 | 范围 |
|---|---|---|
| qualify_native | passed | 9 条正向输入、8 个唯一向量；两个进程共 18 次 router 计算、7 次 child 计算、16 个 Circuit runs、39 个已完成 activation；另有 2 条 greedy tie 输入和 5 类失败/篡改控制 |
| qualify_identity | passed | 4 项 native head 身份比较、6 类原有预执行拒绝、10 类新增 action contract 预执行拒绝 |
| qualify_port | passed | 9 次完成的数值调用、1 次预期失败 child、3 类派发前拒绝；新增真实 router tie、child tie、router uncertainty；显式 AB→BA 合同在相同 head、features、request identity 与 logits 下改变实际 native policy/decision digest，并改变语义动作 |

“完成的数值调用”包含正确 abstention，不表示 9 个外部任务成功。上述用例为合同资格，`training_runs=0`、`new_semantic_samples=0`、`production_authority_claimed=false`。7 项 Python 单元测试另由独立 reviewer 复核通过，不能替代上述真实 native 运行。

## 资源与失败成本

实际 kernel cgroup 读取到 `cpu.max=200000 100000`（2 CPU），`memory.max=6442450944`（6 GiB）。retry 运行中一次采样内存 peak 为 1,590,759,424 bytes，OOM 计数 0；这不是全生命周期峰值的断言。实际无 Mac 执行、无全局工具安装。

| 阶段 | wall seconds | child CPU seconds | 结果 |
|---|---:|---:|---|
| 第一次 build | 1010.067816456 | 1006.34 | sparse checkout 漏取编译期 `docs/modules/MODULES.json`，失败；尚未运行资格 |
| 补齐同 base 文件后的 build retry | 76.756214826 | 64.53 | passed |
| qualify_native | 16.674030885 | 3.16 | passed |
| qualify_identity | 6.870784990 | 2.01 | passed |
| qualify_port | 52.124579173 | 22.68 | passed |

第一次失败及日志保留，retry 复用了已编译 target cache；不把 retry 时间当冷启动成本。补齐文件的 Git blob 为 `e4a5965a06b0af917130bd929158e714684a91bc`、SHA-256 `be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5`，仍来自同一 base。代码、锁文件均未为编译改写。仓库未提供 `just build` recipe，采用仓库已有构建脚本，执行过 `just fmt` 且相关文件哈希不变。上表不包含 clone、checkout、格式化、归档和审计时间，因此不代表全项目成本。

## 兼容性和证据边界

Direct native loader 为兼容仍接受非 `{` 开头的任意 opaque schema 名字，并不认证其历史来源；新的 Python semantic port 强制使用准确的 v2 合同。此修改不认证教师标签正确，不授予外部 effect 权限，不证明在线训练任务提升、共享表征、自动拓扑形成或 foundation model 能力。

源码 c45 的 `ACTION_SCHEMA_REVIEW.md` 是执行前冻结文档，其中“native run remains required”是当时状态；本报告记录其后在完全相同代码上完成的原生资格。保持发布 tree 与实际资格 tree 相同，避免把文档更新混入已验证源码身份。

完整原始 profile、prepare/resume JSONL、SQLite、失败控制与构建日志已回收至 `originals/`。归档 `NATIVE_QUALIFICATION_V4_RAW.tar.gz` 为 635,539 bytes，SHA-256 `4be678009a28bddbf47d1903e6e5ce2d3e448c3b8bc90e178f1c244758214505`，394 个成员；全部 393 个索引文件长度与 SHA-256 均匹配，见 `ARTIFACT_READBACK.json`。执行后另在独立 Git index 中重建完整 source tree，仍为 `3abff7ecbbd9453bbfc47be003e214dbca869a7b`，ELF 哈希也未改变。

root 已通过 GitHub connector 发布独立 draft [PR #8286](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8286)。远端 commit `34b75b02f2846d37e6dc871722a379c20afd660a` 的完整 tree 与 c45 完全相等；该发布及响应由 root 核验，本 child 未写远端。记录见 `PUBLISHED_PR.json`。

独立 reviewer 已从原始字节完成复核：归档与 393 文件哈希相符，34 个 profile / 28 行 native policy 身份独立重算通过，5 个真实案例的 Q24 数值与语义均符合预定规则，16 类预执行拒绝的退出码、stderr 与未创建工作目录均符合。AB→BA 时原数值 child_action_digest 保持不变；语义绑定依靠含合同的完整 policy/decision 身份，不能仅取数值 action digest。独立结论见 `research_theory/circuit_action_review_v3/FINAL_ACTION_SCHEMA_INDEPENDENT_REVIEW.zh-CN.md` 及其两个 `NATIVE_V4_INDEPENDENT_*` 结构化结果，无新阻断。
