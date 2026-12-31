# Observer 第二次失败后的静态输入范围核查

原两次资格失败保持有效。本增量没有再编译、没有运行36项测试、没有增加内存、没有部署或读取活 JobRecord。它只读取第二次原物化快照和已经保存的失败记录。原 HIA source registration 与旧 Colab UNKNOWN 不因本报告而改变状态。

## 当前能够确认的输入缺口

原922件清单是该次实际物化清单，不是已经证明的 Cargo 完整编译闭包。先用 rg 搜索，再对全部561份 .rs 按原清单核 SHA，解析287个 include/include_str/include_bytes 样式候选中的字面量、concat! 和 env!("CARGO_MANIFEST_DIR")。保守解析得到13个不在快照的唯一目标，零个未解析表达式。原始 STATIC_INCLUDE_CLOSURE_v1.json 保持全部217,316字节，SHA256 0a56a69875ccfd7065249e20fcc6716497d59c169f8d3615ff2b2e3b187d8075；其中保存全部候选、源身份和目标身份。

这不是 Rust 宏展开器。正则候选可能来自不活跃文本，cfg、构建脚本、proc macro、registry 包与任意生成文件没有因此获得全闭包证明。报告中原 schema 的 closure 字样不能扩大其范围。

| 缺失类别 | 数量 | 与原命令的关系 |
|---|---:|---|
| root tests/fixtures/hia_release_terminal_component 三个 original JSON | 3 | 原 rustc --test 实际报缺失，是已观察的阻断 |
| vendor/ruzstd/src/tests/mod.rs 中 #[test] 函数的 corpus | 9 | 普通依赖构建不启用这些测试函数 |
| vendor/ruzstd 自身 decode_all benchmark 的 corpus | 1 | root 所选 package 的 --all-targets 不选择依赖自身 benchmark |

原命令为 cargo +1.95.0 check --locked --all-targets --no-default-features，当前 manifest 是 hepta-runtime package，没有 workspace；[patch.crates-io] 把 ruzstd 指向 vendor，依赖显式开 std/hash。该次失败命令明确是 hepta-runtime 的 lib test。Cargo 的 all-targets 作用于所选择 package 的 lib/bin/test/bench/example；Rust 的 #[test] 函数仅在 test mode 编译。由当前 manifest 和原 rustc 记录可推断10个 vendor corpus 不属于这个 root 命令应补的已观察缺口；这是一项有范围的静态推断，没有声称重新执行了完整 Cargo graph。[Cargo check](https://doc.rust-lang.org/cargo/commands/cargo-check.html)；[Rust test 属性](https://doc.rust-lang.org/reference/attributes/testing.html)。

需特别区分：vendor lib.rs 的 mod tests 并没有 #[cfg(test)]。上述排除依据是具体函数上的 #[test] 及 package 目标选择，不能误写成整个模块未进入普通依赖。

三个真实缺失 JSON 的原始 Git blob、大小和 SHA 已在 STATIC_INCLUDE_SCOPE.json 中逐件记录，来源固定 hepta-runtime@ee6104c5008e589a57405c9857360b9ac10e8391。只补这三件会使物化数成为925，能解决三个已观察 include 错误；目前没有进行这个新物化，也不能据925推导整个编译成功。

## 分配失败独立保留

第二次原 stderr 同时记录三处缺文件和 memory allocation of 51072 bytes failed，最终 rustc SIGABRT、Cargo 101。逐字节十六进制格式修补已通过标准库 compile/run，E0277 没有重现；nextest/clippy 均未开始。

实际 CARGO_BUILD_JOBS=1，child AS=3,840 MiB，整个自有 job cgroup MemoryMax=4 GiB，CPU1。Cargo check 实际116.191817秒，累计 child user98.627830秒、system10.241114秒；ru_maxrss记录2,836,080 KiB，这是累计子进程的最大 RSS，不能当 cgroup aggregate peak，更不能当 VmPeak。没有保存相应 peak address space/cgroup memory.events，所以不能唯一确定是 AS、cgroup 还是其它分配条件，也不能把51,072字节的小请求当成只需增加那点内存。

三个缺文件和分配失败是两项独立结果。修复原件不足以证明内存问题消失；没有提高预算，也没有缩减测试范围后冒称原36门通过。下一次任何资格仍需新的明确源码/输入身份和独立授权执行，原失败 key 不可重派。

## 实际静态费用和原件

rg 原 job 1a2cd9a05ce-13a23-5764 成功，原 stdout146,707 B、stderr0，搜索内部 elapsed0.120525秒。随后字面量解析 job 1a2cda6d710-13a23-57e3 成功，完整报告落盘/读回后 elapsed0.267545520秒，AS128MiB、CPU20/25秒、CPU1、内部30秒/外部40秒。报告内的0.265441021秒是写报告之前的时点，不能与落盘后时间合并。

完整报告无账户路径，按原字节公开。两个 stdout 的公开副本只把自有快照前缀替换为 <SNAPSHOT> 或 <OWNED_ROOT>，替换声明随执行记录保留；不把公开副本称原字节 hash 匹配。完整第二失败原件已在 b8f7d3a6 归档。旧 UNKNOWN 计数仍保持未知，不从本次静态成功推断恢复成功。
