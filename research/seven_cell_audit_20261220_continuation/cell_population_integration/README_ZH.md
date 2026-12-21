# CellPopulation runner 选择性集成资格

## 结果与固定来源

研究基线 af7cf38b8856bb5f28ee0daab0b6cc4aa3efe225 加 main dd25ea192c1be82044066706d38d894f74865ee6 的四个原字节 runner 文件，在三 crate 隔离 workspace 中通过原仓 just/nextest 入口。root 已把 basic/final 产品阶段发布为 141e37a8c8e063602e381fc690e5f0d8a653494f / 26e4e225843f89ac42b2a667ec64ab93f9dc8875。

九项执行/恢复测试：9 passed，命令墙钟 12.240466107 秒（编译 11.98 秒，测试段 0.015 秒）。一次 codex-hepta-neuron 包回归：456 passed、2 skipped，命令墙钟 2.266230819 秒（测试段 2.041 秒）。包回归包含这九项，不把两次调用相加为独立覆盖。两次成功调用的 283 个来源/支持输入前后相同，清单 SHA256 为 117a8eafa2d3df1cf302caabbda71096048a8b6d573e0304bd6b3043295ed751。

这证明真实 runner 与固定研究基线共存、可构建，通过真实 owner/journal 的执行与恢复。它不是完整 monorepo 或最终 A4 组合资格；第二 kernel、连续时间私有状态、HIA 产品派发、ordinary Agentd 激活以及 learner→发布→runner 完整生产链尚未由本切片证明。

## 产品改动

新增 cell_population.rs、cell_population_staged.rs 及各自测试，保持 main 原 blob。lib.rs 只加一个模块和五个导出；父 blob f0b6fcbee69546217b5d992f47588fdd366eded2，实际候选 6dcd1abc7568f7e8bc105cc894198df40d72bb6a。sparse、owner、journal、head learning、training/store、A2/A3/A4 实现未被替换。

runner 真实调用 enter/infer/decide/commit/readback/recover；测试使用实际 CellOwnerJournalV1、FileAnchorWitnessStore 和固定 Q24 CellHead 计算。六项 core 测试覆盖完整旧/新表、混表拒绝、完成重试不再推理、不确定 dispatch 的原回执、source reset、到期和未知 queue 成本。三项 staged 测试覆盖原时间样本、跨重开提交、丢失 token 保持 pending、cohort/frontier 与到期拒绝。control 是功能 fixture，不代表部署 host/Circuit 权限；既有学习测试不作为新增学习收益。

## 环境、锁与失败前缀

263 个原仓 crate 文件逐 Git blob 核对，新增四文件后为 267。复用 233 个字节一致缓存文件，30 个缺失/不同文件从固定提交补齐。初次复用辅助脚本误用转义 blob 分隔符，导致 0 文件复制；更正后的闭包通过。原错误脚本和报告保留。

工具为 Rust/Cargo 1.96.0、nextest 0.9.154（9849ad24192005e6bea8180681ceb80686fcd5ee）、just 1.58.0、Python 3.14.4。nextest installer 使用 stable 主机工具链；产品由原 rust-toolchain.toml 固定为 1.96.0。原 Cargo.toml/Cargo.lock 在 evidence/upstream；active workspace 只收敛成员，保留原 resolver=2、package、相关依赖、lints/dev。真实 Cargo metadata 将原 421151-byte lock 收敛为 27 包（24 外部、3 workspace），逐 name/version/source/checksum 匹配原锁，没有新版本。锁 SHA256：34f9e79814d6385e2fe2fc80e42e3466f581b948d5c22e9c6d4fd97f424b4d55。旧 A4 的不同依赖证据不被改写或混作同环境结果。

原 justfile 的 working-directory=codex-rs；test 设置 RUST_MIN_STACK=8388608、NEXTEST_PROFILE=local，调用 ../scripts/run-nextest.py。原 just/scripts/Rust 配置原字节保留。首次完整原配置调用 exit 96，0.121600403 秒，未运行产品测试；原因是九条 override 引用缩减 workspace 中不存在的包/binary。原日志/退出码/输入清单见 TEST01_RUNNER_ORIGINAL_CONFIG.*。

后续显式 config-file 只移除以缺失 package 为必要 AND 条件的 override，保留适用 defaults、通用 override、groups、timeout/retry/local/JUnit，原配置不改。投影初次辅助脚本因正则转义失败，未发布配置或执行测试；原脚本/traceback 保留，随后改用直接 header/条件解析。最终适配配置 SHA256：6035f7c9db0d3418f3eaa34377c6dd7793d24d5b302e6b9902c94c44ab0c9372。

## 实际命令和证据

在 codex-rs 目录，cargo-nextest 0.9.154 在 PATH，运行：
```sh
just test --locked -p codex-hepta-neuron --config-file ../evidence/nextest-selected-workspace.toml -E 'test(cell_population::)' --test-threads 3
just test --locked -p codex-hepta-neuron --config-file ../evidence/nextest-selected-workspace.toml --test-threads 3
```

两次原 stdout/stderr 和 before/after 清单保留；完整包回归 JUnit 原字节已取回。独立九项调用的 JUnit 没有在后续覆盖前另存；其原 stderr 含九个实际 PASS，没有为补该附加输出重跑测试。默认跳过的两项不在 JUnit 中，完整 stderr 保存 skipped 计数；静态 ignore 声明另存 IGNORED_TESTS_SOURCE.txt。这些时间是功能命令成本，不用于模型/native 性能比较。

ZIP 包含实际源码/fixtures/examples/tests、active manifest/lock、原入口、upstream 文件、成功/失败日志及来源/资格清单。ARCHIVE_MANIFEST.json 列出每个 payload 的原始 size/SHA256，ZIP 另含该清单。tools 二进制、target 和编译缓存不打包。原收据脚本忠实保留 ROG 路径；fresh 目录可按本布局运行原 just 命令，最终七 crate 的便携入口由 root 提供。

STAGING_PLAN.json 对应 basic 613 行、staged 357 行的连贯产品提交；中间阶段未独立测试。LIB_INSERTIONS.json 固定父 blob 和插入位置。root 负责 A4 导出合并、最终组合限定测试和 scoped just fix/fmt；本次隔离通过不替代该 gate。
