# 固定2bc原生必要门禁的最终结果

本目录追加新的实际结果，保留此前缺工具、编译失败、OOM监督器未知、三次取消的全部原身份。后继成功没有改写任何旧作业终态。固定源码为2bc9037ac0111337f283b1df22600023d3ea4415，tree为431565a50162cae89e31144fd08e948e16725483；实际主机为ROG隔离checkout，CARGO_BUILD_JOBS=1、启动请求nice=10（未另查实际进程nice）、Rust/Cargo1.96.0、nextest0.9.111、just1.58.0。

## 真实终态

| 作业 | 范围 | 权威终态 | nextest测试阶段 | driver总耗时 |
|---|---|---|---:|---:|
| 1a297507bb8-d253-296d | 原4项精确lib filter、3个包 | succeeded / 0；4通过，581过滤跳过 | 10.989秒 | 846.188秒 |
| 1a297619f57-d253-2af4 | infer-core完整默认包 | succeeded / 0；125通过，1原ignored | 1.598秒 | 14.954秒 |
| 1a2976516dc-d253-2b1f | agentd完整默认包，前置binary缺失 | failed / 100；329通过，3失败，6原ignored | 96.246秒 | 522.853秒 |
| 1a297744f25-d253-2bbe | 原codex-cli包的codex binary构建 | succeeded / 0；不是测试执行 | 不适用 | 709.342秒 |
| 1a29780e02c-d253-2c41 | 补齐同版本binary后的agentd完整默认包 | succeeded / 0；332通过，6原ignored | 104.331秒 | 108.297秒 |

以上5个终态均output_complete、output_durable和terminal_publication_confirmed为true，均未取消且未被监督器超时。完整包没有使用--lib或测试过滤：infer-core实际注册126项、2个binary；agentd实际注册338项、23个binary。测试默认60秒watchdog、线程1、retries0、原仓库no-fail-fast/profile及已有override均未修改。四项filter的581跳过是范围选择，不是581项通过；完整包的1/6忽略项有单独清单。

## 四项回归的实际通过时间

| 精确测试名末段 | 测试时间 |
|---|---:|
| objective_input_capture_bounds_before_clone_and_preserves_durable_replay | 0.341秒 |
| objective_input_replay_keeps_real_provenance_and_current_explicit_permission | 0.318秒 |
| pending_receipt_budget_is_protected_from_other_appends_and_released_by_result | 0.159秒 |
| full_metrics_wal_rejects_batch_before_backend | 10.167秒 |

完整精确filter和配置摘要在GATES_PUBLIC.json。结果只证明该固定源码、环境和约定范围的本次通过，不把历史绝对耗时归因给单一补丁，也不声称全workspace已测试。

## agentd前置依赖修复的身份链

首次全包的三个失败均为找不到codex可执行程序：native_terminal_capture_driver、native_terminal_capture_durable_driver、native_terminal_capture_durable_history。失败100原件完整保留。随后按同一固定2bc源码执行 cargo build --locked -p codex-cli --bin codex；没有修改Rust、测试、参数或权限。生成binary为1,457,398,856字节，SHA256为0b7e55b38e8af4ef170612be8a0a366b29f474da69fbe58c595063d3cb2caf84，--version退出0。第二次全包在执行前后都核验此binary及其原构建收据，内容未变；三个原失败分别于1.566/1.582/1.393秒通过。

这次是测试环境前置程序补齐，不是另一个生产逻辑修复；没有合入main后继LocalSet改动。既有容量/编译修复的源身份仍为2bc及其父提交链。

## 忽略项、格式和Bazel

IGNORED_TESTS.json保存固定源码的7个忽略项及原始原因。infer-core一项是显式真实文件系统历史测量；agentd两项需qualification-cognitive-write profile、两项需明确provider环境、一项是父测试调用的子进程入口、一项是显式并发训练历史profile。本任务没有通过启用这些额外工作来改变默认完整包定义，也没有将其记为通过。

实际just fmt已在发布容量修复时完成；同一2bc的just bazel-lock-update已在作业1a2971c6fb8-d253-26fc中succeeded0，255.302秒，锁文件前后SHA相同、git clean、差异为空。其独立公开证据在 ../bazel_lock_2bc9037_20261220/。无需因空锁差异新增代码提交。

## 证据边界

GATES_PUBLIC.json是权威终态、命令和固定源的派生公开投影，去掉账号、私有路径及launch nonce。SOURCE_MANIFEST.json绑定5次执行的完整私有原件；每次stdout/stderr均按原offset完整收齐并核对终态所报字节数，包含编译警告及第一次真实失败。完整私有证据另保留请求身份、原始LAUNCH/TERMINAL、源文件、inventory和逐段读取收据。必要门禁在本固定范围已完成，不再重复运行，也不将此结论扩大到其他源码或未声明资格项。
