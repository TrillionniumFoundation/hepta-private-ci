# Native 动作捕获、Memory 与 ModelUpdate 的组合验收

这次交付把实际 AppServer 消息生命周期捕获、冻结的二选一任务、私有 feature/choice 配对、Memory 回放授权、真实 ModelUpdate lease 消费和 strict journal 冷读连接起来。它是一个有实际进程和真实授权消费者的合成 provider 集成测试；此阶段尚无可供用户启动的 operator binary，也没有真实用户训练、候选采用或 PoUW 证明。

## 精确来源与范围

- 组合父提交：`e2ca84135f0dba6307087ff7649470ea08c71e7d`，PR #8061。
- 原生工作目录：`/home/qian-qi/hepta-operator-self-imitation-dcd208d0bfcd/source`。
- 该目录的本地投影基线是 `60d1cf47331eb65d36c97b4162d71a69bd655954`；它不是上游提交号。最初 11,434 个产品文件逐项验证 Git blob 后建立本地基线，再叠加发布组件和本次改动。
- 最终相对旧投影共有 43 个文件；其中 24 个文件与已发布组合组件完全相同，本次相对 #8061 的增量为 19 个路径。精确路径、SHA256 和 Git blob 见 `PRODUCT_DELTA.json` 与完整 archive 内的 `publication_01/SOURCE_FILES.json`。
- 原生只修改本任务的独立 source。共享 Rust target 的原 `runner.lock` 身份为 dev 2050 / ino 55876396；运行期间独占 flock，终态后交还其他任务。

## 这次实际验证了什么

`FrozenNativeActionTaskV1` 把版本化规则、ordered candidate IDs、动作含义、完整 input 和 request ID 放进实际发送的 prompt。解析只接受由 live ItemStarted / ItemCompleted、同 connection/thread/turn 和 settled terminal 生成的私有 final-answer capability；不把聚合 output 或 Summary 当成唯一 final。完整 final 必须是仅含 `action_id` 的严格 JSON。

`PreparedCalibratedTaskV1` 在 provider 调用前保存原 request、完整 profile、score semantics、14 个坐标和冻结任务；它只用自己持有的 activation 与实际私有 choice 生成样本。训练/retention split 在宿主文件中预先 fsync，不出现在 teacher prompt。测试实际比较同一输入不同 split 的 prompt 相同而预存记录不同。原 prepared、capture 和 pair 全部在 dataset 消费私有值前保存。

6 个预先固定样本使用 4 个训练输入和 2 个 retention 输入。dataset 拒绝重复实际 capture 和重复 Q24 坐标，不筛掉失败样本后重采。测试通过实际 Memory append/create/replay grant，再在原 consumer callback 中构建 preview；退出 Memory 锁后持久保存原 cold route，由真实 registry 签发精确绑定的 ModelUpdate lease，第二次 Memory consumer 内调用 strict admission 和 training。

集成测试确认产生候选、实际尝试一次 ridge fit、父与候选各评估 2 个 retention 项，且 action-only 更新保留 value/uncertainty 的权重与 bias。回放结果同时保留内层训练结果和 source postcheck。候选自身仍为 `DENY_ALL`。

新增 cold-route codec 仅序列化原有公开 owners/request 格式；它不恢复 preview、capture 或权限。测试从原始 fsync 文件读回 route，重新打开原 journal + 独立 witness，得到同一完成结果；修改 request 被拒绝，provider 调用数仍为 6，registry frontier 未再前进。

## 实际运行与保留的失败

| 原 job | 目录 | 观察结果 |
|---|---|---|
| `1a24b6eede8-e37d-13e54` | `attempt_01_dependencies` | metadata 失败：intuition 未注册为 workspace dependency；改为已有真实 path dependency。 |
| `1a24b6feba7-e37d-13e59` | `attempt_02_dependencies` | offline 全 metadata 缺未使用 Windows `clipboard-win` 缓存；保留错误。Cargo.lock 已仅新增所需 3 个依赖名字。 |
| `1a24b71284c-e37d-13e5f` | `attempt_03_dependencies` | no-deps metadata 0；实际 `just bazel-lock-update` 0，10.166 秒，MODULE.bazel.lock 无漂移。 |
| `1a24b750f88-e37d-13e79` | `attempt_04_native` | 编译失败：新测试 lifecycle DTO 少两个时间字段；测试未运行。 |
| `1a24b79e47e-e37d-13ea0` | `attempt_05_native` | 9 个选中库例通过，124 个被过滤；随后集成编译报 3 个 fixture 类型错误。 |
| `1a24b7b1bc6-e37d-13ea7` | `attempt_06_native` | 集成运行失败，provider 请求为 0。mock 析构断言遮住底层返回错误，不能将静态 socket 长度诊断冒充实际错误文本。随后分离短 runtime 路径与保留证据路径，并在析构前记录原错误。 |
| `1a24b7cb46a-e37d-13eb4` | `attempt_07_native` | 集成 1/1 通过；scoped fix 与 fmt 均 0。总 wrapper 因发现两项既有文件被 clippy 越域改动而返回 1，未掩盖此失败。 |
| `1a24b837b96-e37d-13ee2` | `publication_01` | 文件操作 0；把两项越域改动精确恢复成实际测试时字节，保留自动改动副本和哈希；未重跑 Rust。 |
| `1a24b85601d-e37d-13eea` | `publication_01` | 文件操作 0；把既有 gzip 的同一 tar 字节无损重压为 xz。 |

库测试 Nextest ID：`bbfb7d3f-6039-4265-abe6-1ae5b709fe70`；9 passed / 124 filtered，测试体 0.672 秒，完整命令 17.907 秒。集成 Nextest ID：`384ebcef-1155-4d3f-8e4c-07a5036dbede`；1 passed / 0 skipped，测试体 8.749 秒，完整命令 19.493 秒。scoped fix 为 176.719 秒，fmt 为 1.389 秒。这些是不同阶段的实际时间，不相加冒充连续运行时长或训练速度优势。

按 AGENTS 要求，测试通过后执行 scoped fix/fmt，不再重复测试。最终新增文件的变化是格式化及闭包简化、导入/模块排序；两项越域旧文件已恢复。完整前后 hash、diff、原 stdout/stderr、outer time receipt 和失败过程均留存在 archive。

## 尚未闭合的边界

1. provider 是合成 HTTP/SSE fixture，calibration/completeness/OOD 材料是明确 authored 测试输入。没有把这些输入称作真实校准数据、完整环境证明或独立 usefulness。
2. FinalUse 本轮使用固定测试 key 的兼容 issuer fixture。它仅用于验证现有消费者组合，不能用于实际部署。正式同用户 issuer、受保护 clock/frontier 和签前完整任务核对将在后续独立代码阶段实现。
3. Memory 本轮使用 fresh `CognitiveStore`；没有验证旧 SQLite 备份恢复、current-cut 防回滚或 ProductionAuthorityVerifier。后续必须接入独立 Pending→Current wrapper，不能借 fresh 目录规避恢复义务。
4. 本次仅得到 candidate 与 strict journal 结果，未接入普通 worker bootstrap、实际模型采用、跨进程自动学习、独立 Outcome、跨用户 A→B→C 或 Chain PoUW。
5. 14 维校准动作 router 的 action-only ridge 不是 foundation model，也不证明权重编辑普遍替代 BP。拒绝/失败必须计入真实部署覆盖率。

## 完整归档

`native-qualification.tar.xz` 为 1,366,492 字节，SHA256 `37fb3b7b61769665c4af66afdbb8bae33a8e8ad55f28f64fd50bad9efb890cf8`，156 个文件。原 gzip 为 10,190,506 字节，SHA256 `18cbaf295064a290233832d667cfb014020eb5e16770312adb2b407a355aadfc`。xz 与 gzip 解压后是同一 tar 字节。

归档包含本任务 synthetic fixture 的原始 prepared/captured/paired、candidate、Memory/registry/clock/journal 与 witness；不包含账号凭据、真实用户轨迹或其他任务的文件。实际部署产生的用户材料应仅留在用户自己的私有宿主目录。
