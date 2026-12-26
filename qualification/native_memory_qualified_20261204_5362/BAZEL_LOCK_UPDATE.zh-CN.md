# Native → Memory recovery-v2：实际 Bazel 依赖锁门

## 结论

单次实际执行 `just bazel-lock-update` 成功，命令退出码 0，用时 **33.071 秒**。完整 runner（包括隔离 clone、来源校验、证据保存与本工作区 Bazel shutdown）用时 **43.786 秒**。本次 8 个候选源文件 SHA256 均未变化，`MODULE.bazel.lock` 前后逐字节相同，没有新增依赖版本或无关锁漂移。

这只闭合依赖锁执行要求。新增四项 Memory 回归、原真实 native 入口的新分支、Clippy 与 format **仍未运行**，不能把依赖解析成功当成代码已经可编译或接口已经通过资格。

## 固定执行身份

| 项目 | 固定值 |
|---|---|
| 权威源码基线 | `61361a05ab7e5f57e301d2472ac258a83ff66c62` |
| 权威完整树 | `56200b8084bbf7c3db77c147102a39553fc69ccb` |
| desktop 可用 clone 基线 commit | `80f312f6a7861fb322c48a112d1450eaa3b7c8f0` |
| clone 的完整树 | 同一个 `56200b8084bbf7c3db77c147102a39553fc69ccb` |
| 覆盖前 8 源 manifest SHA256 | `ef45d9dbda68c8cc646a9878b5999d0cb59e66e33773d85d1d9c2cde02259cee` |
| 原完整 source packet SHA256 | `8fd8a058b54a7c563fd2847f86fc33816b499d6f3ff81c0dfb029a46c26c3184` |
| runner SHA256 | `d597a5d2bd57173e88aa57fdb05ce2c8f3b5e2577ead412a767fff53df046e88` |
| 实际 job | `1a243ce4ab9-e37d-ca11` |
| 幂等键 | `native-memory-recovery-v2-bazel-lock-5362-once-v1` |
| 工作目录 | desktop `/home/qian-qi/hepta-native-memory-lock-5362-v1/source` |

两个 commit 的身份没有混称。实际 runner 从已有 desktop clone 取 `80f312f6…`，先核完整 tree，再逐项核原依赖 blob 与候选 8 源的 bytes/SHA256，然后覆盖精确源文件。没有复制原工作区未提交的 diff、Rust target 或其他测试资格。

## 命令与资源

实际执行命令为：

```text
/usr/bin/timeout --signal=TERM --kill-after=10s 465s \
  /home/qian-qi/.cargo/bin/just bazel-lock-update
```

仓库实际 recipe 原样调用 `bazel mod deps --lockfile_mode=update`，Bazel pin 为 `9.0.0`。外层 durable job 限时 600 秒。runner 在执行前读取自己的 cgroup，确认 `cpu.max = 100000 100000`、`memory.max = 4294967296`；没有用环境变量或改 recipe 绕过 lock 检查。

原命令终态确认后才释放槽位。原 job 没有重启或自动重试，实际锁更新 invocation 数为 1。最后仅对新工作目录执行 Bazel shutdown，退出码也是 0。

完整 PATH、LANG、命令、cgroup、源码 hash 与耗时在 `BAZEL_LOCK_UPDATE_RESULT.json`。这是工具实际返回的文件原件，SHA256 为 `8e3b750f24d41886ea291e79d69440bc300ec7e7a4a5f777abe739c5fcd0f8bb`。终态工具原件在 `BAZEL_LOCK_UPDATE_TERMINAL.json`，确认 succeeded、output_complete 与非 timeout。

## 锁文件与日志

更新前后的完整 `MODULE.bazel.lock` 均为 **1,756,429 bytes**，SHA256：

```text
366b2121f31377b8262528a3afb8d0168b56b4f5d23b61d8eb2af2242a7f60a1
```

执行产生的原文件保存在 desktop `hepta-native-memory-lock-5362-v1/evidence/MODULE.bazel.lock.after`；其完整内容与本地基线锁一致，后续资格包保留同一完整文件。由于没有真实内容变化，不人为修改锁文件制造一个 diff。

实际 stderr 保留了 platforms/rules_cc 的原解析版本 warning，以及 libgit2-sys/libssh2-sys 的 annotation 建议。命令仍正常退出；本任务没有根据 warning 更新 MODULE、关掉 direct-dependency 检查，或扩大依赖范围。

| 原件 | SHA256 |
|---|---|
| `BAZEL_LOCK_UPDATE.stderr` | `329e5d49effb36132a09d183e19f178d609df898797bb7aeaa7fc57eb4b90c82` |
| `BAZEL_LOCK_UPDATE.stdout` | `3e7b29182cce6e36002b75542488111789f464957b5728ab4de90ab2cf4c4fe3` |
| `BAZEL_SHUTDOWN.log` | `e23669de6aa7c5dc6d84ca6c2081a07ed4f05bc40c6466f2deca2f8671ea615d` |

依赖锁门没有执行模型、发出新的 provider 请求、运行训练、发放 Replay/ModelUpdate grant，或产生 PoUW 经济资格。源码与行为资格的下一步仍是独立审阅和原生针对性测试。
