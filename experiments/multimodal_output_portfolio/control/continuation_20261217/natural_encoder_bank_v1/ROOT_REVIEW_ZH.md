# ROOT：自然媒体候选与失败下载原件复核

截至 2026-12-18 18:42 UTC，当前自然 bank 仍是未执行候选，不能启动。

## 已完成的独立复核

ROOT 全文审阅最终 support 172 行、media 264 行、prepare 176 行、encode 329 行及复用 codec 194 行，并读取最终合同、计划与独立审阅。五份源共 1,135 行 / 57,760 B。
原四项目标偏差已恢复：实际帧覆盖区间、中心最近邻 RGB 源索引、相邻 PCM 线性插值，以及 clamp 后乘 32767 的 ties-to-even 量化。finite 中间值检查保留。
本地 executor 恢复后，ROOT 只运行独立纯数据收件器，没有导入、编译或运行上述候选。
收件器核全部 11 件自然候选的 Git blob / SHA256 / UTF-8 字节数 / 行数及五源 closure；同时核原 EPIC 失败下载的 81 件原件、67 个不同 Git blob、22 件业务文件、两页完整 stdout、空 stderr 和真实 H 失败终态。
合计 250 项数据一致性检查通过，具体原件与执行记录位于相邻 `reception_20261218T1842/`。这是来源及收件核验，不是媒体或模型实验通过。

## 原目标与执行边界

P 当前要求旧 GET 成功 receipt；真实 GET 是 exit1，只有 3 complete、6 partial、7 unattempted。因此当前 P 必须拒绝该输入。
后续分段恢复需要新的完整原件来源回执和单独审阅的 transport → P 接口；不会把旧失败 receipt 改成成功，也不会省略 13 个未完整视频。
E 仍缺完整 15 件模型资产及实际 first12 成本；64 次真实模型 forward、实际 PTS / audio 支持、bank 和训练均未发生。
600 秒窗口与父 CPU / 内存配置仍只是计划；F32 参数本身约 2.98 GB，不能继承 1 GiB 训练 worker 配额。
图像/音频固定变换不建立自然语义真值或总体泛化；当前字体、codec 与 frozen feature extraction 不等于 foundation model 全量训练。
新旧候选均以已冻结 Git 原字节为准；此前 executor 重启丢失本地临时文件，不能把旧本地目录当最终版本。

## 后续验收

完整恢复 16 个原视频并验证 publisher MD5 / 完整 SHA256；完整恢复模型并验证 LFS SHA；冻结新 transport 接口；以实际 first12 成本确定父资源，再执行 P / E 唯一任务。
真实 64 forward 必须具备逐行输入、向量、模型 revision、完整原始记录及实际计数，不复用 synthetic 首 12 行替代。
失败前缀与负结果原样保留；当前没有自然质量、NDU 改进、全局共享参数最优或全部 blocker 闭合结论。
