# 研究时间线与检查范围

以 2026 年 12 月 26 日 GitHub 的 UTC 提交时间为准。从[本轮起点](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/91c34c90768b95fa37c94e5f396368c82d7c64f4)到[遗漏检验方案](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d8128d5c2e83e248c43f50604b446117048367b7)，两个已回读提交的时间相隔 72,646 秒，合 20 小时 10 分 46 秒。GitHub 对[冻结基线到该时点的比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/5bb826a44b29a15edfb3edafcae25be5f0c24461...d8128d5c2e83e248c43f50604b446117048367b7)返回领先 285 个提交，落后 0 个。下表选择 14 个可复查的研发节点。后续提交和新结果不计入这个时长。它是持续推进期间可用提交证明的跨度，不能当作精确的 CPU、GPU 或逐秒工作计量。

| 12 月 26 日 UTC | 固定提交 | 研发内容 |
|---|---|---|
| 00:55:12 | [91c34c90](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/91c34c90768b95fa37c94e5f396368c82d7c64f4) | 主线、分支目录和 Hepta 概率输运的导数核对 |
| 04:25:10 | [82ce798a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/82ce798a6538891c6a614f14fb470dcd5d4851aa) | 验证 99 个终点动作的历史可见性、向后递推与梯度 |
| 06:09:31 | [762c5cef](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/762c5cefdd3fa1842e3897704371050a90f0c941) | Rust 请求执行与预算状态复核 |
| 08:03:55 | [d76a9c4c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d76a9c4ca89837bb16df690d23d9475481d83d0c) | 相同记忆预算下的实测，量化后的结论变化 |
| 10:07:05 | [ecede518](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ecede5182200be021422b652b94f5922b4631371) | GRID 付费输入和未来验证目标分离 |
| 10:32:18 | [f1258559](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f1258559ab73a4c1d2f6298ef18719f6e91d5c18) | 八个边界的初值监督 |
| 11:04:42 | [a057e4b8](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a057e4b8301d0a3a3bb68af2f963ee317e58150b) | 追踪硬文字解码导致的效用排序变化 |
| 14:28:19 | [c9a62d08](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c9a62d080142bb3736efccf6e34ebb063dadbd04) | 首批前瞻测试，分离控制器与训练权重作用 |
| 16:13:35 | [9c9c416c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9c9c416c1d02b710b8342cdbff22bf50d542c14c) | 重核主线两批合计 323 个路径 |
| 18:44:45 | [a9e1ccba](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a9e1ccba41469c9d9d1e068c0aaa013828d9b8fc) | 从采用和拒绝到重启后使用的六条签名路径 |
| 19:40:46 | [c8f77698](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c8f776981d8ee70bfdc13a4b269c221867f1ced0) | 在评分前锁定第六批行动与分支支持条件 |
| 20:21:52 | [67e59e36](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/67e59e36b7f9b0b78e2197acb94d315b0ad1d0bd) | 检验边际权重改变后最优动作的变化 |
| 20:32:49 | [271e511f](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/271e511fd1ed5f94532ddc58c4df874f7ee04712) | 脱离媒体环境的分数复算和异常输入检查 |
| 21:05:58 | [d8128d5c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d8128d5c2e83e248c43f50604b446117048367b7) | 冻结末批遗漏录制的补值与敏感性规则 |

[机器可读节点](checkpoints_utc.json)保存完整提交号、GitHub 时间和标题。每个结果适用范围见[研究总览](README.md)。本轮工作没有设置定时续研任务。

## 机器与运行证据

在首台执行器无法继续连接时，已保存三个 HP 权重。其余端点没有从首机读回。转到 HeptaRuntime 所连的 ROG 主机，按[重训协议](grid/training/REPLICA_ZH.md)在评估前固定所有 12 份重新训练的结果，并将原三份单列。重建时披露常量、初始特征与最终权重指纹差异，详见[核对结果](grid/training/ENDPOINTS_ZH.md)。服务、签名和 CPU 跑分都只代表各自记录的机器和条件。

[Colab T4 记录](grid/choices/RESULTS_ZH.md)只支持条件独立时的四头期望计算。每头 32 个候选的特定形状从 40.827 毫秒到 1.797 毫秒，小候选数时枚举更快。后续检查 Colab 登记项出现 AUTH_KEYRING_LOCKED，Kaggle 登记项出现 HTTP_ERROR。没有将没有运行回执的任务计入云端结果。本机原始录制、个体级可识别特征、私有权重、签名私钥和云端账号材料均未放到研究目录。

研究代码和报告在独立分支。未覆盖生产主线、修改其他分支、部署普通 Agentd 服务或宣称取得外部授权。
