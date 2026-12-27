# 新 joint/Direct 七窗口 G/R 实际闭环

本快照只记录生成 G 和独立读回 R 已成功；没有 T/S 评分结论。G 为 job 1a2b8e286e9-49c7-b3d，R 为 job 1a2b8ee0147-49c7-c0c；二者 actual normal 均退出 0，完整 stdout/stderr 无截断，科学与控制原档均保存在 ROG 并全量校验。最终重新准入 job 1a2b8f4d300-49c7-c64 核对 R 输入逐字指向同一 G。

固定7行×（joint 24分支 + Direct 16静态诊断分支）共280 bundles、1120硬payload，G 21 phases、5271 named calls；R独立全量恢复typed图、权重/状态/策略/事件律及每一硬payload，0新模型/encoder/native/codec/目标调用。Direct主比较仍为事先固定static15；16菜单不是目标后选择。所有参数、费用、精确α及实际input-only policy在T前已固定。T仍等待独立S源码审查与已授权目标运输门，不能把本快照写成评分通过。

G科学body wall604.9322880320251秒，CPU522.976605576秒，peak RSS270212 KiB；含归档wall646.2579758008942秒。R科学body wall389.22771427594125秒，CPU372.90929300700003秒，peak RSS296004 KiB。实际ROG CPU归因，不将此结果称作Colab/Kaggle执行。规范单路径费用与上述完整分支枚举/读回实际资源分列。

本包保存实际G/R的4份原normal文本、小结果与完整阶段/归档收据、完整重准入与固定策略摘要。2.09GB生成原档只以真实完整哈希/字节数索引，未复制到共享工作盘；其所有成员仍可在ROG读取。public文件无私有目标body、签名媒体URL或凭据。
