# Runtime V3 完整 typed / native 只读核验

## 结果

独立只读 V2 作业 `1a2b64c2132-d253-3b20e` 正常退出 0，完整、持久的 stdout / stderr 为 268 / 0 B；9,167 项检查全部通过。原 Runtime 科学作业 `1a2b626d667-d253-3ac35` 的成功状态及全部原件保持不变。本次没有模型、编码器、native、LP、codec、目标读取、评分或有限差分调用。

V2 完整只读归档为 650,246 B、30 成员，SHA-256 `6a3459982ac2f89ca556042758aba640d2cef1b9eb0097b3d77aa17e91f15796`。本地重新核了整档 SHA、全部成员 SHA、CRC、EOF、清单和两路正常日志。约 358 MB / 286 MB 的原科学归档及 229,215,660 B journal 留在 ROG；完整科学归档、682 数组和 22 梯度块的先前 root 独立审阅通过固定原文 SHA 继承，未重复转运。

## 完整原链

本次独立遍历全部 1,111 个保存图、322 个事件、1,433 帧及 64 个 ACK；610 次调用的实际返回、记录、持久化一致。290 请求图、610 返回图、211 快照逐一对应；320 tick 请求事件与 20 个原 rollout 的 16 步保存状态及参数绑定。最大实际图访问 109,420，深度 10，均在事前 4M / 256 限额内；4,135 个不可变 NPY 缓冲共 213,025,936 B，未实例化原科学类。

完整结果定位为 `snapshot_000821_worker_complete_result`，frame 1431，frame SHA `ab5147b09d7aca0b9ae84265e804d8015687a4d2c1e7485ac866df81ae20082a`。对应完整 manifest、graph、字段和原值保存在 COMPLETE_TYPED_READBACK.json，不凭名称推测序号。

保存的 native 线协议共有 HELLO + 20 LINEARIZE + 20 VJP + QUIT，即 42 个请求/返回事务。20 个新原始句柄分别与对应 VJP 配对；167 回调逐个保留，包括 20 份 scalar 请求/返回及 20 份 reverse 请求/返回。原 owner、完整状态、路径、条件概率、费用、输出与 source pin 全链相连。全部 682 数组匹配原数值 pack 描述符；22 梯度块共 829,263 F64 词，原 actor 48 词的聚合另作保存词核对。

## 数值结论及边界

960 个 native 局部比较按保存 F64 词解释为精确有理数，对二原子 raw-weight law 的均值、协方差、cross moment、Z 及固定原 mean / Z seed 的局部 VJP 逐项比较。所有比较均通过事前冻结的 `2^-42 * (1 + abs(reference))` 门；最大绝对误差约 2.0096394566771494e-16，最大误差 / 门限比约 0.00082784906527341674。另 614 个 C0 与 actor 伴随记账比较通过，最大绝对误差约 1.3858735395282322e-17。逐项精确分子、分母、实际 F64 字和门限完整保存。

原递归 NDU 字为 `cbf11ea57ed8e43f`，即 0.65142757654353411；外部 CE 字为 `06129a334e95e73f`，即 0.73697576597675218。这是原值的读回，不是新科学运行。本审未重做完整物理伴随，未重算 exp / log / tanh / sqrt，不证明整个 IEEE 图误差，不提供硬 codec 导数、外部 CE 梯度、成本校准、泛化或性能提升结论。Increment ABI 的 duration bar 为 0 仅指该局部 ABI 显式字段，不能删除调用方通过 increment / utility / weight 的时间链。

## 保留的失败与工具不确定性

V1 只读作业 `1a2b645b8d7-d253-3b195` 保留 FAILED，7,448 项记录和完整 25 成员归档均保留。其首错是审计把含 `covariance_profile_digest` 的 scalar `public_binding()` 与五字段 BUILD_BINDING 强比。原 client 源及 HELLO 返回支持该额外字段；V2 仅按实际 ABI 绑定它，并显式准入原 V1 失败。数学式、误差阈值和资源上限未变。

V2 首次 START 工具响应为 MCP timeout，实际作业只启动一次。随后共享 inventory 一次返回 pending、一次返回 time-budget error，两个原响应均保留。未把空观察解释为无作业，未重发 START 或换 key；从固定 owned 输出 PROCESS 恢复唯一实际 job，再读该 job 的正常终态和完整两流。交接不会补造成功 START 返回。

只读 PROCESS 实测 wall 6.632817639 s，user 3.982826 s，system 1.672223 s，最大 RSS 556504 KiB。该时间仅为本次审计，不能作为原模型计算性能。

## 复核入口

FINAL_HANDOFF.json 给出源、输入、请求、正常流、完整结果、两个归档和失败的绝对路径及 bytes / SHA；PUBLICATION_INDEX.json 枚举交付文件。verify_local_transport.py 仅验证已保存传输响应与紧凑归档；build_delivery.py 仅整理保存报告和有理数误差摘要，均不接触科学执行器。源文件和大科学原件保持原样。
