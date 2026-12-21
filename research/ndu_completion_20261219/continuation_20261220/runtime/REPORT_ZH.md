# HIA 有符号价值桥与原 Colab 任务状态复核

## 新增的实际结果

本轮把四个有限有符号动作价值接入既有 HIA 原生 `choose` 函数，用每状态共同偏移与单侧 Q16 floor 保持可解释的排序误差。原生库未修改：SHA256 为 `31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206`。新接口实现位于 [signed_q16_bridge.py](signed_q16_bridge.py)，推导见 [SIGNED_Q16_THEORY_ZH.md](SIGNED_Q16_THEORY_ZH.md)。

[实际运行原件](signed_q16_results.json)记录一次执行中的 **212 次真实 native ABI 调用**；每个菜单都保留精确有理数价值、费用、mask、u64 十进制打包字、实际选择和独立整数参考。代码在执行前形成了本地提交 `66c846ed6d789af9fd0a6b3504c936dd3c75c791`。同一源码树后来通过 GitHub 连接器发布为远端 `5e6e4981f4884f45ff521e55207f83af7692f335`。远端发布与本次执行的先后未被独立证明；本报告不称其为远端预注册、盲测或未见数据实验。

| 检查 | 实际结果 |
| --- | --- |
| 原生选择与打包整数参考不符 | 0 / 212 |
| 含非零量化误差的菜单 | 106 |
| 因预先设计的亚量化间隙而改变精确动作 | 16 |
| 最大真实动作价值损失 | `1/262144`，约 `3.8146973e-6` |
| 满足唯一最优动作间隙充分条件 | 142；条件违反为 0 |
| 无可行动作并返回 sentinel 4 | 53 |
| 在 native 前拒绝的无效输入类别 | 5：NaN、无穷、跨度溢出、负费用、越界 mask |

其余 196 个菜单选择与精确真实值的动作相同。保留 16 个改变动作的情况是本轮的必要内容：floor 会合并相近价值，不能声称所有连续值都保持完全相同的动作。[只读汇总](signed_q16_readback.json)还核对了原件摘要及直接 float 输入的精确二进制值转换，没有新增 native 调用。

若单侧量化误差小于 \(\delta=2^{-16}\)，实际选择相对估计价值的局部损失严格小于 \(\delta\)。若每个可行动作的 critic 误差至多 \(\varepsilon\)，相对真实动作值的损失严格小于 \(2\varepsilon+\delta\)。本轮测试包含显式的有界 critic 扰动，但它不证明真实神经 critic 的误差已经受控。已有 17 状态桥的量化误差全部为零，本轮补充了这一数值接口缺口。

本程序使用已保留的 Linux x86-64 机器码，主机负责价值变换和打包。它没有在 HIA 中实现 encoder、decoder、指数对数或矩阵训练，也不提供速度优势结论。完整全模态生成实验仍是另一项需要完成的工作。

## 原 v4 Colab 神经训练的新鲜状态

在 **2026-12-20 22:13:02 America/New_York**，通过原业务身份 `ndu-adapter-train-cbdf-20261219-v4` 执行正式 `hepta-compute inspect`。新的只读 helper 正常退出，stdout 完整 6,170 字节、stderr 为空，hex/text/byte count/EOF 已相互核对。保留的 [当前观测](V4_RUNTIME_OBSERVATION.json)与[路径脱敏的完整 router 输出](V4_INSPECT_SANITIZED.json)显示：

- 原 router 仍为 `RECONCILIATION_REQUIRED`；`submit_local` 历史效果仍为 `unknown`。
- 原提交错误为 `DISPATCH_LEDGER_INVALID`；此次 observer 错误为 `FIXED_RUNTIME_NOT_FOUND`。
- 原 submit lookup 保留 `found=false` 和 `absence_verified=true`，但这些字段不能追溯证明所有历史效果、GPU 时间或费用为零。
- 原 inventory helper 的同身份 status/read 仍返回 `FileNotFoundError`。它不能证明训练从未执行或 provider 已释放资源。

本轮恢复了**当前状态的可验证读回**，没有恢复训练轨迹或合格 checkpoint。原业务训练效果、原 GPU 秒数和原释放状态依然未决。两个已建立 future-launch fence 的旧 collector 没有重放；未新建训练、分配、collect 或替代执行身份。原状态缺口不能用本地 212 次整数核检查替代。

## 可重复执行

从本目录选择一个不存在的新输出路径：

```bash
python3 -B check_signed_q16.py signed_q16_reproduction.json
```

输入按固定 seed 与 [SIGNED_Q16_PLAN.json](SIGNED_Q16_PLAN.json)生成；输出拒绝覆盖已有文件。此命令仅运行本地数值资格检查，不调用云训练。当前原件为 184,583 字节，SHA256 为 `bd42c94a3fa34cdf9ca7b3ee207c71ed1aedfd3ae344e325bd37738010499746`。
