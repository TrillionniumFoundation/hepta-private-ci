# 主线历史与两个候选的真实双锁

**[已验证]** 历史主线 `9a3a840ad20dd0a01a04486b4610028d36660c72` 的 `MODULE.bazel.lock` 格式为 26。原候选 `56244dc2c8df14c08186163c7ff6854e6d2eaa86` 与联合候选 `8838165a075d923103098eff8438a61e64bfbfdd` 则都是 28，两个候选的 Bazel 锁逐字节相同，Cargo 锁也逐字节相同。三者的 Cargo 锁格式都是 4。这里的主线版本是一个固定的过去提交，不能推断实时主线。

| 项目 | 9a3a840a | 56244dc2、8838165a |
|---|---:|---:|
| Bazel 锁字节 | 1,750,757 | 1,757,163 |
| Bazel registryFileHashes | 264 | 265 |
| rules_rs crate facts 条目 | 1,532 | 1,540 |
| Cargo 锁字节 | 419,825 | 422,162 |
| Cargo 包记录 | 1,525 | 1,533 |
| trnm 开头的 Cargo 包 | 0 | 3 |

[已验证] 8 个新增的 Cargo 包身份与 rules_rs 新增的 8 个键一一对应。没有删除旧的 Cargo 包身份，3 个原有 Cargo 包的记录有变化，7 个原有 facts 值有变化。按包名、版本、来源比较，和按 Bazel 键比较是不同口径。所有新增包和变更的旧 Cargo 条目见 `report.json`。

[已验证] 两候选的 1,533 项由 1,310 项 registry、9 项 Git 和 214 项不含来源字段的记录组成。按 registry 包名与版本、Git 完整来源与包名构造键，1,319 项全部在 rules_rs 的锁定事实中找到唯一对应键。该扩展另有 221 项未参与这组匹配。键匹配不能证明所有依赖求解或工具链等价。

[已验证] `trnm-protocol`、`trnm-crypto-primitives`、`trnm-release-bundle` 的版本均为 0.1.0，Git 位置和修订号固定为公仓 `878b8f9bbdd03b642ff9745283126232fa83210e`。对三个包还逐一核对了 Cargo 锁来源、Bazel 具体子目录、特性声明和候选预检记录的清单文件摘要。两处可选的 OpenSSL 依赖只按声明记录。这里没有执行后量子特性的联合构建或生产启用。

## 证据与复核

HeptaRuntime ROG 在 2026-12-29 06:17:53 和 06:18:20 UTC 分别读取两个独立候选源码副本，封存两份锁的完整相同字节。`recover_prior.py` 通过固定 Git blob 只读取得历史主线版本。旧版以逐行复制位置和新增片段保留，可以完整还原四个不同的文件。两个候选和旧主线的归属由 Git 树见证复核。第一次检查误设两个比较方向均不涉及锁文件，触发 `unchanged in incoming paths`。方向 0 的 108 条主线增量没有双锁，方向 1 的 97 条候选增量包含双锁。校正后逐项核对两个方向与历史原件，不以预设版本代替源码。

使用 Python 3.11 或以上版本以及 Git，运行以下命令。第三条可选，输出目录必须尚未存在。

```sh
sha256sum --quiet -c SHA256SUMS
python3 -IBO validate.py
python3 -IBO recover.py --extract restored
```

**[已实现]** 校验器用两种 Python 模式恢复锁原件，核对完整 SHA-256 与 Git blob，另用 `git hash-object --stdin` 交叉检查。可选输出分为 `restored/main` 与 `restored/candidate`。此处 main 只是提取目录。该复核不修改仓库、锁、分支或原始产物。

**[未解决 / 纯概念]** 本证据仅验证四份锁的版本、内容及所选依赖对应。它本身不能证明四库编译通过、普通业务路径启用、全特性兼容、外部依赖在任意环境可获取或生产资格成立。
