# Provider 八组合成控制的 Root 源码审阅与单次执行准入

本次准入仅覆盖固定八组合成控制及其精确环境供应。原 Provider 的 35 件文件、原 31803 B owner、原五直接包版本与全部控制语义保持不变。真实 checkpoint、模型资产、模型加载、分词、训练及真实 gate 查询均为零。

Root 完整读取了 36605 B 供应 owner、31803 B 原控制 owner、12907 B 封存器、工作流、协议、资源账本及变更清单；在前轮 Provider 关键接口与控制源码审阅基础上，再次核对 52 个 Git blob 全部字节。43 件组合 freeze 的 SHA/长度全部通过。原 35 文件逐字一致；18 项 worker 变更、27 项 supply owner 变更以及新增 exec/环境记录函数，经逐字还原与 V5 已审源码对应。29 件 Python 源只做 AST 解析，没有执行产品源码或控制。完整检查见 ROOT_STATIC_REVIEW_V1.json。

供应固定使用 39 个原 wheel 和官方 Python source，共 40 对象、275954956 B；原 12 个模型资产完全排除。供应六个 child 完整 wait4、cleanup、源/输入前后身份通过后，同一父 PID exec 到原 owner；原 owner 再创建唯一控制 child。每个阶段的成本分别记录，同 PID exec 前后的累计 RUSAGE_SELF 不直接相加。32 项供应 parser 控制与八组 Provider 控制分开列账。

固定控制 child 只做四次 synthetic body 与一次 InterfaceDouble forward。CPU30/35秒、AS8GiB、wall65秒加共享cleanup5秒、单CPU、日志和产物边界保持。供应依旧是有界的一次请求，工作流只接受指定 research branch、fresh push 的 before/after 和 run_attempt=1。一次失败或 UNKNOWN 不触发自动重放。

封存器在控制结束后再核全部 43 源与供应开始前的身份，完整保留 stdout/stderr、控制 JSON、执行意图、终态与辅助文件。唯一合成 symlink 的目标文本记录明确，上传可能解引用；不宣称复原相同 inode。artifact_ready 只表示可交付字节，具体控制是否通过由控制回执和真实终态决定。

Root 现批准新 namespace `pft971240-runtime-provider-controls8-v1` 的一次供应及原八组控制。ADMISSION.json 绑定本次新鲜父提交、固定 source-freeze，最终工作流绑定其完整 SHA256。原 prepared/template 中的 SOURCE_ONLY 与 root_admitted=false 保留为准备历史；不能将它们当成实际终态。源码未部署到 Runtime main。

Native88 V5 已观察到五项科学门失败，本轮不会把其 Actions 成功改写成模型成功。此合成接口控制也不证明真实模型的 hidden/outside 逐位保持、margin、EOS、生产 lease、跨主机 CAS 或去中心化效率。真实 Provider 的下一阶段须保留历史负结果，另做同进程父模型与候选配对。原 Colab/Kaggle 未就绪与 HeptaRuntime UNKNOWN 请求保持，不重放；本次使用独立 GitHub Actions 供应路径。
