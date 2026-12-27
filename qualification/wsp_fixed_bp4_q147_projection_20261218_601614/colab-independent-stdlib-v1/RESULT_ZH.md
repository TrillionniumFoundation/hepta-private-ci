# Q147 在 Colab 的独立实现精确复核

## 结论

冻结的标准库验证器已在真实 Colab CPU 运行一次并通过全部数学与执行门。它用独立代码复核同一 Taylor 包络理论，原证书的五个精确有理数完全一致：Q 的上下界、Q gap、完整 head 的上下界。Q 最优性间隙仍为 `4.057763243884124e-11`。本次没有优化、模型前向、反向、策略价值计算、新候选或参数写入。

**这项通过不改变模型采用决定：原 Q147 候选仍被拒绝，继续保留 BP4。** 先前完整 Actor/有限图评估发现 4 个 root 退化；本次数学核验不重新评估这些 root，也不能用更小的参数距离替代 NDU 质量门。

## 实际运行与成本

使用已安装的 `hepta-compute plan → execute → collect` 标准入口。账号 `qiqian`，provider `colab`，实际规格 `accelerator=NONE, shape=STANDARD, variant=DEFAULT`。请求 `wsp601614-q147-stdlib-colab-9ad3e38c-v1`，runtime endpoint `m-s-use1c4-xzpyk5ktqbj0`，kernel `87f995b0-52f2-479a-83f2-6164586de6d9`，job `1861991b-8ba7-4843-a253-d6659d3899fe`。runtime、kernel、job 各一次提交。执行后标准收集达到 `COLLECTED`，release 回执为 `released`，租约归零。

| 项目 | 实际回执 |
|---|---:|
| 数学核验 wall time | 1.4573294889999886 s |
| 包括文件准备与子进程的封套 wall time | 1.5851969199999871 s |
| 控制端 execute 命令 wall time，含分配等开销 | 86.54224762693048 s |
| 标准 collect 命令 wall time | 16.398620676947758 s |
| 子进程实测峰值 RSS | 31,732 KiB |
| Python | 3.13.18 |
| 实际 CPU affinity | `[0]` |
| CPU 时间强制限额 | 120 s |
| 地址空间强制限额 | 536,870,912 B，即 512 MiB |
| 外层 wall time 限额 | 180 s |
| 每个输出文件强制限额 | 131,072 B |
| `-I` 与 `-S` 实际标记 | 均为 1 |
| 子进程 exit code / timeout | 0 / false |

执行窗口为 `2026-12-18T08:08:59.686703+00:00` 至 `08:09:01.271912+00:00`。上述 512 MiB 是地址空间限额；RSS 是另行实测值，不能将两者混写。1.46 s 仅为这次窄范围证书核验，不包括原 BP4 训练、原 Q147 求解、完整模型评估或云分配的成本。

原始 provider stdout 共 5,252 B，SHA256 为 `32faedb8ad8b6c7f2dfca3f0246993ab33797d3ca0259b053888eb8bb7d6edee`；provider stderr 为空。标准收集的长度/哈希、h 二进制下载的完整字节、原 PTY 页哈希和内层输出哈希均核对一致。`verify_collected_receipts.py` 只验证这些留存回执及其一致性，没有再次执行数学见证。

## 数学结果与精度分界

固定输入是原来的 272 个 H/mask、GROUPS 中全部 981 条 score comparison、544 条固定 Belief trust 不等式及 1 条完整 head 半径约束。765 条含 Q 的行携带原求解器的已保存乘子；216 条为固定终端比较。验证器只读取乘子，没有再次优化乘子。

| 量 | 复核结果 |
|---|---:|
| Q 目标有效下界 | 0.0001679044081948919 |
| Q 目标有效上界 | 0.00016790444877252432 |
| Q 目标上下界间隙 | 4.057763243884124e-11 |
| 完整 head 目标有效下界 | 0.0040470323306642285 |
| 完整 head 目标有效上界 | 0.004047032371241861 |
| 连续参数的严格包络最小 margin | 0.00006103538908053464 |
| 原 SM，`2^-14` | 0.00006103515625 |
| 存储 F32、原 H 上的严格包络最小 margin | 0.00006100466669750163 |
| 部署门 DM，`2^-15` | 0.000030517578125 |
| 存储 F32 在原 SM 下的确定违规行数 | **12** |

连续解先通过原 SM、固定 trust 和半径的精确 primal 检查，随后才使用“上界”称谓。dual 将终端项取上包络形成原数学问题的外松弛，以非负乘子给出下界；省略半径约束保持下界方向。五项结果与原证书比较的是有理数的分子/分母，不只是十进制显示值。

F32 的原 SM 结果是 `INFEASIBLE_CERTIFIED`：12 行甚至连严格 margin 上界都低于 SM，因而并非“下界不够紧、暂不能证明可行”。在相同保存 H 上 DM 仍通过。这个区分说明连续证书与具体存储权重需要分别验证。本次没有重算隐藏表征迁移误差或 Actor 浮点运算；这些属于之前实际模型评估的证据范围。

## 输入身份与独立性的范围

候选 SHA 为 `a9324c360dba72b18e30fd30175176ed5b7b85b1d3937fcec6e28005b44b8e9f`；固定 BP4 SHA 为 `1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134`。完整的 R/BP4/candidate F32 safetensors 均随窄见证提供，以核对真实参数所属文件。代码逐字验证 body 与 B49 不变，并验证候选 Q147 恰好是保存连续 Q 的一次 F32 cast，包含 signed-zero 位模式检查。

八份原始输入连同 manifest 被压入 171,233 B 的 `WITNESS.private.zip`，SHA 为 `34bafd6198ad898bed6be934d2f8af81623fe35703078a64c8df3b39a148b08b`。完整 source 为 251,476 B，小于标准 Colab 的 262,144 B 上限；SHA 为 `9ad3e38c002e0a66c59477e5702a2139e4b9dbfea89f05069faf2584b1964a0b`。来源是已保存的完整 Q147 archive，SHA `496deb9c1c4b6b0144c09f5bd76095c9e5b4e266af8febde9bbbbe5771ecc565`，Library ID `libfile_fde3_f-ec39f97bcd2c819194ae78230fdcee62_8da960a3c0b48191a74898256d846263`。

该实现仅用 Python 标准库读取 NPY/NPZ/safetensors，拒绝 pickle，以 `Fraction` 运算重建固定数学问题。tanh 包络采用 192 bit 定点、40 阶正 Taylor、缩小到 `|z|≤1/16`、最终向外舍入到 96 bit。原实现采用 128 bit、32 阶和 `1/8` 缩小范围；本次没有导入原 proof 模块。这是同一理论方法的独立实现复核，并非另一种数学理论的验证。

未在本次核验范围内的对象是 safe label 的任务语义、隐藏特征生成及迁移、原 Actor 算术、161 个世界、root/NDU 价值和泛化。报告不使用“full161 复现”“原生 HIA Actor 通过”或“模型质量通过”来描述本次结果。

## 留存与复核入口

`PROTOCOL_FROZEN.json`、`STATIC_REVIEW_HIA_RUNTIME.json` 保存执行前冻结与静态准入。`PLAN_CLI_STDOUT.json`、`EXECUTE_CLI_STDOUT.json`、`COLLECT_CLI_STDOUT.json` 保存标准入口原始 JSON。`COLAB_stdout.log` 是完整原始 provider 输出，`COLAB_VERIFICATION_RECEIPT.json` 是同一内容的格式化视图。保留相应 PTY 与下载回执，`RETAINED_RECEIPTS_AUDIT.json` 保存收集后的身份一致性审核。

源码、协议、数学范围说明、聚合结果和不含 checkpoint 的回执可交付 GitHub。`WITNESS.private.zip`、`COLAB_SOURCE.private.py`、其 gzip 均含 checkpoint 字节，只进入私有 Library/provider 包。冻结源码和协议不重建、不修改；原候选不部署。
