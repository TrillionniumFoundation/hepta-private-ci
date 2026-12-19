# 原生全仓四分片的实际执行与 V8 修复状态

这份记录绑定 **旧 head 的真实执行结果**、其完整原始制品，以及随后提出并提交的 V8 断言修复。原始四片合计 **20,872 个可辨识测试身份，20,871 通过、1 失败**；全部测试命令在原 3,600 秒限制内结束。此结果没有被改写为全绿。

## 1. 固定来源与范围

| 字段 | 精确值 |
|---|---|
| Repository | TrillionniumFoundation/hepta-private-ci |
| 原 workflow / attempt | blocking-ci / 1 |
| 原 run | [49986513005](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49986513005) |
| source / tested head | `8c87ca2bb688ae98e62c6e4bdc77b698c5a0f7cc` |
| tested tree | `76020c163cb756a6a8042038705d48b77745f527` |
| 原 base | `ce719c539b3b2e59be459aae7286c18f57cb0709` |
| 每片选择 | `full_workspace=true`，同一份 196 packages |
| 分片 | nextest `hash:1/4` 至 `hash:4/4` |
| 实际 nextest | 0.9.103 / `d2e7b879fb79975e8b47a8e3ce569b651e6381c0` |
| 修复后 source head | `17216fa2293a520ace0ef2f89602e9a4e42bc636` |
| 修复后 tree | `0581a4bd8515ca0660df50ffc91dafc5cab1cfc6` |

四份原始 `impact-test.json` 的 before/after 均绑定旧 source/tested head 与 tree，记录 clean worktree。每份 ZIP 内的 `cargo-impact.json` 保留完整包选择及具体分区；原始命令日志、退出码、时间与 SHA 同时保存，不能只用此摘要代替原件。

**范围限制：**原执行不包含后来 main 的 `215ae819345d0211b512edcbfbe59a03176ee4b8` 增量，也不是修复后 `17216fa` 的测试通过证据。PR 元数据的 base 快照不能替代实际 tested SHA。

## 2. 四片终态

| shard | 原 job | pass / fail | 全命令用时（秒） | 命令退出码 / timeout |
|---:|---|---:|---:|---|
| 0 | [154094863038](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49986513005/job/154094863038) | 5299 / 0 | 2678.438087710 | 0 / false |
| 1 | [154094863098](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49986513005/job/154094863098) | 5085 / 0 | 2656.329371444 | 0 / false |
| 2 | [154094863029](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49986513005/job/154094863029) | 5219 / 1 | 2760.382043858 | 100 / false |
| 3 | [154094863226](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49986513005/job/154094863226) | 5268 / 0 | 3325.500118168 | 0 / false |

这次四片完成验证了原 full-workspace 回退路径已实际分摊执行，原先 shard 0 独揽全部工作而超时的问题获得了新的执行证据。原失败回执仍应与本目录并存；新结果没有删除或覆盖旧超时事实。这里唯一测试失败是 V8 断言，不能归因于测试超时。

## 3. 原始 ZIP 与身份清单

四个 ZIP 均已**全文下载**并独立检查精确字节数、SHA256、ZIP CRC、成员路径、每个成员 SHA、原命令日志字节数/SHA、source/tested/tree 和终态；此恢复过程没有重新执行 Rust 测试。

| 相邻文件 | GitHub artifact ID | 原 ZIP 字节数 | 原 ZIP SHA256 |
|---|---:|---:|---|
| [native_shard0_original.zip](native_shard0_original.zip) | 17090738094 | 352026 | `3184024409a9fd9fce27a8f98469ed34a3554fc37f23d485a98b294f1854baaf` |
| [native_shard1_original.zip](native_shard1_original.zip) | 17093935089 | 347260 | `0d600e42a7e9643c75904f0f91f0990a6431e2bfe329849228e38c13ac29a1b6` |
| [native_shard2_original.zip](native_shard2_original.zip) | 17091867855 | 350567 | `4ddc28f9b6c5fab35698a546adc74e220c1fb6f1e58df913afa051076fb043a7` |
| [native_shard3_original.zip](native_shard3_original.zip) | 17093586035 | 351833 | `d0d76052bb7a7e06aa0ae77c30697b1340ca86beb47ddd427d30c8daa5d8838d` |

[完整核验结果](four_shards_verification.json) 保留所有成员映射、原回执、包/分区选择和四份 nextest 版本行。四个 ZIP 的 Git blob 依次是：

- shard 0：`73e55cb0c5ad7f09d54cd1ce155af6d34b46fd10`
- shard 1：`2e905f230d41de0e3adb6c88a3d2da186226f08a`
- shard 2：`28b1cfcdf1fee2796773412c9bac773f9a970dde`
- shard 3：`508b890107652581cc6bd451fbac06f638844f81`

[observed_test_identities.json.gz](observed_test_identities.json.gz) 是从上述**原始日志实际呈现的 nextest binary/test 身份**提取的清单：四集合大小为 5299、5085、5220、5268，两两交集均为 0，并集 20,872。重试与摘要重复行按身份去重；失败身份仍保留，未从集合删除。

这不是另跑一次 unpartitioned nextest list 的结果，不能宣称存在未取得的独立完整列表。其压缩原件为 433212 字节，SHA256 `3783a00f705859befef5383cb3155f9aaf2ae4516ab99a8f8f6159988022fa8a`；解码 JSON 为 2050214 字节，SHA256 `84881247286ae572fc1767611ade91604649b4598cb6bfc600cfe4a320eb18cd`。

## 4. 真实 native fixture

[完整 fixture step 日志](native_fixture_original_step.log) 保留该 run 的原始步骤输出。fixture 经仓库的 `just test --locked --workspace` 入口实际运行，33 个测试的四分区计数为 **13、6、8、6**，与不分区集合相同且互斥；workspace feature 合流、原 ignored 行为均通过。

单测试小工作区的四桶实际退出码为 **4、0、4、4**：空桶仍是 nextest 原生失败，没有通过 `--no-tests=warn`、跳过或吞掉退出码变成成功。fixture 原始日志 blob 为 `fa38e31054da84cc5d3894ead15e232e68c53408`。

## 5. 唯一失败与随后修复

shard 2 的 `codex-v8-poc tests::sandbox_feature_matches_linked_v8` 在原尝试与重试均得到：

- 实际链接 V8 的 `linked_v8_has_sandbox() = true`。
- 本包的 `cfg!(feature = "sandbox") = false`。

源码说明这可以由正常的 workspace dependency feature 合流产生：`code-mode-runtime` 为共享 `v8` 启用 `v8_enable_sandbox`，但并不因此开启 `v8-poc` 本地的转发 feature。原双向相等断言把这两件事混为一谈。

修复保留强阳性要求：本包 feature 为 true 时必须实际链接 sandbox。制品路线另以 `CODEX_V8_EXPECT_SANDBOX` 明确要求 true 或 false；native 全仓路线固定 true，现有 canary 的 release/sandbox 路线分别绑定 false/true。新纯逻辑边界测试覆盖合法合流、两种制品极性、错误极性、矛盾要求及非法字符串；真实 FFI 读取与既有 V8 功能测试均保留。

三文件 diff 为 77 行新增、1 行删除。候选静态核验见 [v8_static_validation.json](v8_static_validation.json)，blob `cdcbd4b55957b3ae0c03d5376df35b70991b18f2`。这是源码/YAML 静态检查结果；不冒充 Rust 编译、rustfmt、`just fmt` 或新原生测试执行。

## 6. 修复后 gate 仍待实际结果

截至 **2026-12-17 08:19:56 UTC** 的只读观测，权威 branch ref 与文件字节均已指向 `17216fa`，新 run 已创建但均在排队：

| workflow | 原 run | 该次观测 |
|---|---|---|
| blocking-ci | [50006564807](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50006564807) | codespell、blob、scope 共 3 jobs queued；native shards 尚未生成 |
| v8-canary | [50006564889](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50006564889) | metadata queued |
| architecture convergence | [50006564667](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50006564667) | source-head / base-merge queued |

后续只以这些原 run/job 的实际终态、测试步骤与制品更新结论。恢复旧 ZIP、整理清单及写本文没有触发重新执行、重压缩、取消或人为改变 gate。修复后的全绿结论在此时仍未成立。
