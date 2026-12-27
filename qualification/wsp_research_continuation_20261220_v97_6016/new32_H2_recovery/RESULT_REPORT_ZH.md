# H2：原科学成功，完整工件仍不可得

原 H2 权威云端记录为 succeeded / exit 0 / submit_attempts 1 / stopped。第一次正常 collect 退出 2；这不撤销原科学完成。后续已逐字取回并核验 **10 项科学工件与 2 份日志，共 300,379 字节**。另外 20 项科学工件不在所检查的原任务缓存或已发布输出目录中；只准备而未执行的完整导出位置也不存在。原32项的字节数、SHA与可得状态见 [RETAINED_ORIGINAL_IDENTITIES.json](RETAINED_ORIGINAL_IDENTITIES.json)。

## 精确恢复结果

最新调用保持原业务、适配器任务与 provision，使用正式 CLI。三个已有缓存的文件正常校验返回；原 RESULT.json 获取明确返回 IntegrityError / fixed_cloud_runtime_no_longer_exists。该正式源码在同一 endpoint 已不在官方分配列表时拒绝构造 provider。未重新分配资源、重提模型、修改认证、ownership 或 lease。503,387 字节私有文件系统调用诊断已经完整保留并核验。

早先 5 字节 FAILURE.json 获取只返回 FileNotFoundError，且无新 refresh 事件；其唯一原因仍未证明。不能用最新 endpoint 缺席倒推，也不能将常见的可选 journal 或字节码缓存探测失败当作依赖损坏。没有合成 null 或空文件补齐缺件。

正式缺席核销要求已登记且完整验证的输出，lease_until=0 不豁免。当前仍保留 REMOTE_TERMINAL、输出未登记、release effect/receipt 均无的事实。**不宣称 COLLECTED、释放确认或 RETIRED_REMOTE_ABSENT**。见 [ACTUAL_RECOVERY_PROJECTION.json](ACTUAL_RECOVERY_PROJECTION.json)。

## 完整保留成本，暂不公布质量胜负

原字 [COSTS.json](COSTS.json) 报告三个端点完成、224 次 forward、608 条生成行、72 个 PPL 窗口、10 次公开下载共 1,000,340,605 字节、三次恢复与八次全参数哈希；训练、编辑器、DAG和模型自动重试均为零。worker 墙钟169.632309692秒、自身CPU122.40983414秒；原云进程区间171.67418551445007秒。它们不是GPU活跃时间；相互重叠的控制等待不能相加成GPU费用。此前安装/tokenizer下载失败与两次夹具费用继续按原记录累计。

上述原文件已通过字节校验，但完整 RESULT、后四个生成分片、全参数身份、恢复明细和PPL原行仍缺。源程序成本与完成声明不能替代原定完整质量/恢复独审。不从仅存的一个生成分片选结果，不报告三个端点谁赢。

## 独立 H3 源码提案

仅准备新的 H3 身份，保留原32实体、三个已固定端点、六格式、评分、224 forward 与600秒预算；不重抽、不重训、不重选。H2已经运行这批问题，H3会明确作为相同实验的证据完整性复现，不称新鲜未见测试。

拟在原30工件和索引完成后，于原预算内生成含完整manifest的单一有界归档，并让正常 collect 仅声明该一个科学归档，减少逐件网络往返。H2全部成功、失败、未知观察与费用保持独立。此报告不代表H3资格、计划或模型执行已经通过。
