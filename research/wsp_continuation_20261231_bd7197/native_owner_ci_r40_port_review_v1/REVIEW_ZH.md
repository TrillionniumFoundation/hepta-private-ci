# Native-owner CI：R40 最小移植与独立审查

## 结论与应用边界

源审通过。应用基线严格固定为 `29289bb07b4e9609dda88c419b6aabdbf523c941`，两叶补丁树为 `2443e5fb573b4b39c571b241e37fb4120055a439`。此审查不修改远端分支，不调用 Rust/Cargo/H/native，也不宣布原 CI 已通过。

原 Hia 候选 build.rs 基于较早 a507；它缺少 R40 已新增的 forecast 模块和 main 调用。因此不能把旧候选整叶覆盖 R40。本包用 R40 全文，只替换第一处 frame 模块声明上的 cfg 属性，增加两行解释和 `#[allow(dead_code)]`。R40 的 forecast 全文原字保留。最终 build.rs 为 20,211 字节，SHA256 `d4448074e5a92116dfa33572ea8ced29dfa34968df6692e9e971295e9451b71f`，Git blob `e9ba1f60564cda19de7f42beeabd71484180d74a`。

## 闭包失配与最小修复

固定 `hia/target_provenance.py` 的 `helper_closures` 递归解析 literal include/path，它不按 Rust cfg 过滤。实际 build.rs 引用 owned helper，而 feature-off 构建原先不展开被 cfg 排除的整个模块，形成源码要求与 dep-info 之间的失配。这解释静态可达的失败模式；原失败 job 的临时 dep-info 没有被本审查恢复，不能声称已经观察到那个临时文件逐项缺失。

新模块在所有 feature 配置中都编译，因此相同的两个物理 helper 文件进入可展开的 include 闭包。当前单个 build 的递归闭包为 18 个文件。forecast 模块仍按自身 feature 编译；它引用同一 helper 路径，属于同一物理文件集合，不需要扩大第二处 cfg 改动。

`#[allow(dead_code)]` 只覆盖未使用声明警告。helper 顶层为声明；文件读、profile/receipt 检查和 link effects 都在 `link_owned_native` 被实际调用之后。整个 `fn main()` 后缀与 R40 **逐字相同**，frame 和 forecast 两个调用仍各自受原 cfg 控制。两个 feature 仍依赖 `hia-native`。现存 allocator profile、固定点 build、B1/B2/B3 producer、ELF、archive、receipt、CPU/库/workflow 和 provenance gate 均无修改。

## 回归测试实际检验什么

正式测试叶只改变既有 `test_current_v7_build_script_keeps_its_actual_new_include`。其余 24 个 test 方法及类外结构 AST 相同。修改后的既有测试依然由 rustc 生成真实 dep-info，检查 v7 与两个 owned helper 的 file records，然后分别删除两个 owned 路径并要求 `provenance.products` 拒绝。每个负例使用 finally 恢复 dep-info。原 v7 删除例、`lease.finish(True)` 的拒绝，以及 ACTIVE claim 保留断言都仍存在。

本次另执行一个有界 Python 源/元数据核验：输入 25 文件前后哈希一致、18-file literal closure、单属性差分、完整 main 原字和其他 24 个方法不变均通过。直接提取未修改 provenance 的五个函数和两个常量，以合成 dep-info 验证 11 例：完整闭包 1 返回；分别缺 owned helper、同时缺两项、缺 v7、未知 extra/owner、异源根和三个非法 Clippy 情况共 10 个预期拒绝。所有 11 例通过，外部工具 exit 0，chunk `878592`。

这些合成 dep-info 不是 rustc 输出。没有调用 compiler、Cargo、Git subprocess、native 或 H。真实 25-test rustc 回归与工作流仍由 Root 推送后运行。没有根据源码 PASS 提前填 CI 成功。

## 计时和前史

元数据进程的工具观察 wall 为 0.298198029 秒；脚本记录 result 写入前 monotonic 前缀 0.17204646801110357 秒、进程 CPU 0.220798768 秒。三个起点不同，不相加。CPU 限额 5/6 秒、AS 256 MiB、内部 alarm 10 秒及外层 timeout 10 秒。完整 stdout、原工具返回和 11 条原始记录随包。

前置 V8 文本检索曾发生变量遮蔽 ReferenceError，未发外部工具；另一次组合调用被 before-dispatch 取消，未执行。它们与唯一成功的元数据测试分开保留。旧 CI 失败和旧候选身份没有改写。

## 交付

`patch/` 只有两叶应用内容；`baseline/` 是固定 R40 22 份来源原文；`metadata_checks.py`、冻结输入表、实际记录、工具观察、完整 diff 和本审查提供审阅依据。应用时保留 Root 当前其他工作，不把整个 baseline 目录复制进源码树，也不把旧 a507 build 候选当作 R40 补丁。
