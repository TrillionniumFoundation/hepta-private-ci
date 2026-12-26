# 410：官方模型入口实际恢复与已保存窗口准入源码

本次推进两个实际数据阻塞，并将训练图接线的真实边界写入研究台账。研究分支上一提交为 `b066437990dae3b4950ac2711bcf3f7ac8f54d08`，所有先前负结果保留。

## 官方入口已实际返回同一模型

唯一正常作业 `1a2b34e49c1-d253-31a5b` 成功退出，完整且持久化的输出为229/0字节。官方固定revision请求和重定向请求均为HEAD，实际返回302、200：两次请求、两次响应、一次正常重定向，零GET、零自动重试。最终长度1,488,915,288和强ETag、CDN资产路径与预先固定的模型一致。实际运行15.7314秒。

根代理核对14份公开控制原文的完整字节与SHA、9份已发布源快照、8条完整journal及封口，并重新读取正常进程终态。执行代理另核验61,747字节公开ZIP的17成员；根没有重复读取该ZIP二进制。公开证据见[实际结果](fresh_encoder_asset_recovery_20261226/official_origin_head_v2/actual_first_success/science/RESULT.json)与[核验范围](fresh_encoder_asset_recovery_20261226/official_origin_head_v2/actual_first_success/ROOT_ACTUAL_REVIEW.json)。临时签名query及四份原始HTTP资料保留在原host。

这项结果确认入口和资产身份。完整权重SHA仍需下载完成后核验，477,237,522字节旧前缀仍需由新消费者整段重核。续接尚未启动；剩余模型1,011,677,766字节，另外七个缺失小资产共36,864,581字节。旧403的正文未保存，不能据此次成功推断旧403的原因。

## 保存窗口准入使用原始实际返回

原V2作业已返回完整P25_05窗口：两次container、八次codec、九个新GET；它随后在严格原生库域检查处失败，原FAILED保持。新九文件源码按独立 `natural400.saved-ranged-observation.v1` producer验收已存数据：核原729成员归档及当前文件、31个有序捕获、四模态观察与四个私有目标、原PTS/audio trace，以及全部1548环境文件与70个既有映射文件。

严格新增域仅包含原运行实际出现的三份系统文件，分别来自本机libcap2、libnss-mdns、libnss-resolve安装记录；实际SHA和本地包文件清单、MD5记录对应。首次dpkg查询超时和随后独立只读元数据观察均保留。此证据没有被表述为签名软件包验证。

原validator只有明确列出的差分：固定12项既有常量；接收已知完整返回后的特定FAILED；修正请求Range应为 `bytes=start-end`，响应Content-Range仍保持 `bytes start-end/total`；标注新保存数据producer。新程序禁用网络、子进程和模型/codec/selector导入。300秒正常作业预算含180秒协作边界，1CPU/1GiB；本提交时尚未进行这一次只读实际验收。见[源码审阅](natural400_first_range_window_20261226/saved_window_admission_v1/preparation/ROOT_SOURCE_REVIEW.json)。

## 原生导数到训练图

上次发布的十项新原生JVP/VJP测试和37项数值比较结果继续有效。当前正建立独立native weighted-regression研究profile，接入真正调用C0的 `recursive_ndu` 分支。现有 `external_ce` 分支不调用该pullback，不能将新API接线当成已经解决CE restoration的性能问题。实际F64增量协方差不能未经计算就当作精确1；新profile将使用同一p/x/y上的B/C primal与对应VJP，保留既有默认分支。

剩余工作仍包括模型完整恢复、15个原窗口、新producer消费链、64次新encoder forward、匹配成本的训练与比较，以及更大规模泛化。没有把元数据入口恢复、局部导数通过或源码准备记为完整全模态大模型目标完成。
