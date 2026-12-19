# Owner 实际 post-fix / post-fmt 四文件差分独审

结论：PASS_STATIC_DELTA_REVIEW；未发现删除权限、cfg、断言、目标或错误门的变化。存在一个真实 Clippy 控制流改写，不能把全差分统称为纯排版。
范围：原 artifact.zip 1466256 B，SHA256 a1d30f2a0978c9dc94b7f14c06fabe212f022ee4e39b744fa8d4e6de48dff929；本审自行读完整 ZIP 字节核 SHA，未替代 repo agent 的全成员 CRC/manifest/JUnit 审查。
实际 source bc450909458a68e53d38d0dfb5d0023eb1411456，工程 event 2cdf545726dc38f81e572c9be0cb5ba79e2f62af，base e8732f21ade84a250128a8cf9a8cb3cf168d1da7。
本审全文阅读 final/source.patch 的 1099 行，以及 after_fix/source.patch 全文；读取四文件 original/after_fix/after_fmt/final 原字节作身份与保护行核对，没有运行 Rust、AST、测试、fix、fmt 或 H。

## 唯一非排版改写

after_fix patch 为 1134 B，SHA c0253cafa6d61227beb73dc7f97a90b4dac7a7624585924ee7cb1bf6b3f4c6c7；仅 owner_terminal_joint.rs 一个 hunk。
旧逻辑在 AuthenticatedOutcomeV2 arm 内调用 outcomes.insert(...).is_some() 并在重复时返回错误。
新逻辑把同一次 insert(...).is_some() 移至该 variant 的 match guard；guard 为真仍返回同一 duplicate owner outcome 错误，为假进入原有空的通配分支。
其他 variant 不执行该 guard；匹配 outcome 的 insert 仍执行一次，键、值、事件 digest 与返回错误相同。对这里的现有三分支而言，我未发现行为差异。
这个判断是针对实际有限 match 结构的静态推理，不是编译/测试或一般 match-guard 等价证明。

## 格式差分与不变项

lib.rs 只重新排序相同的 pub use 声明，导出集合没有增删。
loaded_tests.rs 仅重排 var_os/expect 与 writeln!/expect 的换行，原实际子进程观察文件、create_new、PID/actual 记录、sync 和断言保留。
owner_terminal_joint.rs 的其余变化是换行、缩进及尾逗号：owner 数据读取/重验、配对字段、source digest、固定样本绑定、raw 范围、每 action 最小计数、时钟、eta、WorkControl、目标与错误分支均保留。
owner_terminal_joint_tests.rs 仅格式化；本次没有新增/删除或切换 pretty_assertions/assert 宏。四 fixture 及原 signature、信任/过期数据、负例、排序、权威不授予断言均保留。
按全文差分复核，并对四件原字节检查：cfg/cfg_attr、DENY_ALL/grants_any 和 test 属性行序列均相等，assert/assert_eq/assert_ne/matches 宏序列均相等。文字计数只是佐证，不替代上面的逐 hunk 审查。
before_test 与 after_test patch 均为空；after_fmt 与 final patch 逐字相同，47859 B，SHA53568419b0afa299252a5f2f5eec110db6a74999055fcb0e46664559b52e6a02。
final 四源逐字等于 after_fmt 四源；无 untracked。文件的全部原/后身份与五阶段 patch 身份见 SOURCE_DELTA_IDENTITY.json。

| 文件 | 原 Git blob | final Git blob |
|---|---|---|
| lib.rs | 7f71245e6812f12273ef1d89b966dcf936b627ae | 59662e4c76e1a7c2627b8b1a432ba0037048acb1 |
| loaded_tests.rs | f6481d1868e9930059e7317c2bfc586d37e6c7d2 | 991a6f8e9187b1eae220b7fa831781bf1cd468a4 |
| owner_terminal_joint.rs | 090af9af66f2bafd7bcc068251923d952a8b5457 | b8cb19cedd210d01cafb9876bb7c3213cf9c6446 |
| owner_terminal_joint_tests.rs | e98ecd47068b900aa2ed1c273d9bab3b306e4f95 | ca1c907ab84ac9007733ed50b98f4345f9bda5f1 |

后处理没有重测。原测试成功只能绑定 bc450909 的测试前字节；本静审不把 final 四件标为实际已测，不授予 production authority，也不推断完整 owner 系统已验收。
