# Qualification replay：逐例见证与数值判定复核

日期：2026-12-29。请求：`ce99-cell-qualification-replay-20261229-v1`。

本轮关闭的是原实验缺少逐例资格收益数组、无法独立审查浮点越界判定这一证据缺口。冻结源码在同一 24 个 seed、两个 context 下重新执行，保留逐例观测，并用独立的 80 位有向舍入区间验证原决定。本轮不是新实验世界，也不是追加统计显著性预算；没有改变生产采纳状态，更没有恢复第一次运行时未保存的历史数组。

## 实际结果

| 项目 | 观察结果 |
| --- | --- |
| 对原输出的复现 | 576 行、48 份候选决定及约定摘要/范围字段完全相同；0 个不一致 |
| 逐例见证 | 48 份 NPZ；每份 gain 为 8192 × 4，binary64；共 1,572,864 个收益条目 |
| 原接受决定 | factor cues 24/24；opaque pair cues 2/24 |
| 原拒绝决定 | opaque pair cues 22/24，全部保留 |
| 区间复核 | 3 种运算语义各 48/48 候选通过；模糊前缀 0，已解析的浮点判定分歧 0 |
| 独立单元检查 | 8 项通过，0 失败/错误 |
| 完整产物 | 23,580,424 字节，160 个 ZIP 成员；159 个清单文件的字节数和 SHA-256 全部匹配 |
| 资源回收 | 原 collect 回执明确为 COLLECTED / released / confirmed |

依据：[汇总回执](collected/review/CLOUD_REPLAY_REVIEW.json)、[原输出比对](collected/review/observations/REFERENCE_COMPARISON.json)、[见证索引](collected/review/observations/WITNESS_INDEX.json)、[区间摘要](collected/review/intervals/INTERVAL_SUMMARY.json)、[ZIP 成员表](collected/review/ARCHIVE_MEMBERS.json)。

这里的“完全相同”指协议所列科学输出中的 binary64 位值及离散字段；Python/NumPy 版本和运行时间单独报告，没有把计时字段当作必须相等的数据。两个环境报告的版本均为 Python 3.13.18、NumPy 2.4.6。

## 复核了什么

对每个候选的四个 control，收益观测当作其所存 binary64 值对应的**精确二进制有理数**。独立 verifier 对三个 stake 的乘积财富及等权混合逐步计算上下界，阈值精确为 960。

1. 在报告的首次联合越界前缀，四个 control 的财富下界均至少为 960。
2. 在此前每一个前缀，至少有一个 control 的财富上界严格小于 960，因此没有更早的联合越界。
3. 对拒绝候选，全部 8192 个前缀都满足第二项。
4. 原始 float 日志证据的摘要、联合越界掩码、收益均值都与由见证重建的值一致；收益也可由保留的 loss/cost/bound 位级重建。

区间运算同时覆盖三个明确区分的对象：

| 语义 | Stake 与乘法解释 | 候选认证 | 模糊前缀 | 判定分歧 |
| --- | --- | ---: | ---: | ---: |
| rational_stakes | 精确 1/4、1/2、9/10 | 48/48 | 0 | 0 |
| binary64_stakes | 浮点字面量所表示的精确二进制有理数 | 48/48 | 0 | 0 |
| rounded_binary64_products | 原 binary64 gain × stake 乘积的精确二进制有理数 | 48/48 | 0 | 0 |

0.9 的 binary64 表示比精确 9/10 大 `2.220446049250313080847263336181640625E-17`。这不是零，也没有在报告中抹去；本次全部前缀的实际间隔足以维持相同分类。[完整 48 份候选区间报告](collected/review/intervals/)保留逐候选临界前缀、上下界、拒绝证据计数以及空的分歧/模糊列表。

精确 rational stake 下，所有必须排除的此前前缀的最小阻挡余量为：

```text
0.91866209953880511026587905841425029295965824098496885008782582976155936219193
```

所有原接受前缀的最小下界超额为：

```text
0.11078065051120514156551138120336956313007828466773696031641558735226033114246
```

其余两种语义的完整 80 位余量记录在 `variant_aggregate` 和 [可再生汇总](REPLAY_REPORT_SUMMARY.json) 中，未将小数截断值用于通过判定。

## 冻结、一次失败与实际成本

科学协议/观察器/verifier 先冻结于 `21e97c8dcee52292cf9f19316f3e1469a4464d50`。第一次计划提交的 wrapper 为 411,138 字节，超过现有 Colab 合同的 262,144 字节源上限；返回 `COLAB_SOURCE_LIMIT_EXCEEDED`，随后同一 ID 的 inspect 返回 `REQUEST_NOT_FOUND`，没有被接纳或执行。该失败的原始回执和可发布摘要均保留。

随后只将原参考 JSON 压缩为数据常量，解码后核验原字节及 SHA，不压缩或改写执行源码，也没有修改实验参数、观察器或数值核验。传输修正冻结于 `d2589d99a4fe058ceed29d5b885bab7875f45948`。实际执行 wrapper 为 111,733 字节，SHA-256：

```text
6a3f12b83f9adb1c441f34699be9c85635293429d75149198bb5b388b47f3416
```

同一请求 ID 的修正 plan、唯一 execute、inspect、collect 均 exit 0。CPU 配置、600 秒上限、1 GiB 工作文件上限和 32 MiB 产物上限保持不变。[原拒绝摘要](collected/PLAN_SANITIZED.json)、[修正计划](collected/PLAN_TRANSPORT_SANITIZED.json)、[执行](collected/EXECUTE_SANITIZED.json)、[收集](collected/COLLECTION_SANITIZED.json)。

| 计时范围 | 秒 |
| --- | ---: |
| 原实验科学运行（已冻结历史值） | 5.878742570999975 |
| 带观测的 replay 部分 | 9.105710990000034 |
| 独立有向区间 verifier | 91.661770026 |
| 本轮完整科学 wrapper | 100.94969804699997 |
| execute 控制平面命令 | 453.2031083590009 |
| inspect 控制平面命令 | 5.191848143000243 |
| collect 控制平面命令 | 13.797616218998883 |

计时范围不同，不能相加成一个经过验证的纯计算时间，也不能拿带观测和云端控制平面的时间声称模型速度改进。云费用未获回执，保持 `null`，没有写成零。

## 明确的结论边界

本轮证明的是这份有限、可复核的重放见证在三种指定数值语义下支持原首次越界和拒绝决定。它没有认证真实物理 loss，没有把不同语义的数学定理自动迁移给所有浮点程序，也没有验证所有未来数据。

e-process 的总体错误率仍依赖原协议中的条件均值、可预测性、冻结候选/比较对象与 family 约束。本轮没有改变这些统计前提，没有创造新的 alpha，没有将 48 个 context 候选误称为 48 个独立世界，也没有把原本的 22 个 opaque 失败变成成功。原 opaque 的两个接受仍是 equal-mixture 的含成本资格判定，不等于每个 split、尤其未见组合 split 上都胜过所有 control。

可重复合成实验也不能提供真实用户数量、多教师身份认证、在线训练权限、任意网络拓扑涌现或通用 foundation model 能力的证据。这些更广的工作项保持原本边界。

## 证据、再生与保存

完整原始 ZIP 的 SHA-256：

```text
4a0adde440e06c29af6cd315b084f9a06178c54eeb557e9729b128fd4f94fd2f
```

远端原件保留于受控 ROG 项目；发布入口只在 Library 保存成功后写入单独的链接回执，不能从路径猜造下载 URL。

本地可发布的 63 份小文件与 15 份私有 CLI 回执已分开保存，并逐文件核对 SHA。[本地传输核验](collected/LOCAL_TRANSFER_VERIFICATION.json)列出校验结果。完整 CLI 回执含操作账户上下文，仅保留在私有目录，**不属于 GitHub 交付内容**。

资源释放状态来自原始回执的三个实际字段，而非进程退出推断：`result.state`、`result.receipts.release.phase`、`result.effects.release.status`。收集时的旧摘要曾在 release receipt 内找不到同层 `effect_status`，所以值是 null；其含义是该字段位置不存在。后续[明确字段证据](collected/review/RELEASE_CONFIRMATION.json)独立记录了真实 effects 层的 confirmed，没有篡改旧阶段摘要。

本报告的计数、首越界、余量和小报告字节核对可以离线再生，不启动云任务：

```bash
python3 summarize_replay_reports.py
```

该脚本读取已回收证据，只做报告交叉核对，输出 `REPLAY_REPORT_SUMMARY.json`；它不重新生成世界、不重选参数、不改变采纳决定。

