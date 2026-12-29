# Gram v2 源码与实际静态准备复核

根代理已全文复核新 QPLog、十项纯 I/O 夹具、两入口、identity 消费门和实际外层 execute_once。与 v1 原字比较确认 95 个旧科学文件不变；其中 86 个 vendor 原字不变。v1 审查及 GT-LOG-1 保留；v2 另目录发布。

固定 role_events 与活动 request 共用同一个 Work 和原 256 MiB 聚合上限；拒绝先保留不可变字节，真实 quota/I/O 错误不得冒作成功。请求和角色日志分别关闭，最终计数/关闭状态、PROCESS、manifest 与实际外层终态共同决定准入。新十项夹具只检查这些故障语义，未包含 QP 或模型数值。

独立复核绑定 science 18689d17cc20512fdfb1d679490215876824a11cb16dbbb870430e9b6d4f752e 与 executor 746232bd507e1b3a5657f0a880d408103b76eb83f65cf50293beb1009bfce626。静态 job 1a2b05a3caf-d253-2ba88 的真实状态由根直接读取：exit 0、stdout 307 B、stderr 0 B、complete/durable、无截断。根直接读取的 28176 B STATIC_PREPARATION.json 与交接原文相等，SHA256 7fc47f5c33757108a719185404ed950b1a7b6fdac70b1d6f49e52a60b0787845。它只证明 111 文件绑定及 77 Python AST/compile；未运行 I/O 资格、QP 或模型。

下一步在完整 Git 回读后唯一首次运行 io 角色；真实 host 终态及完整结果通过后再运行 assembly。训练必须另消费同版、同环境的 assembly 完整通过原件。每个角色保持独立首次尝试，旧失败不抹除。资源、CE 门、19/37 费用、32 更新/96 候选/1344 QP 计划均未调整。

模型身份范围：847 字 anchor 是先前已资格的派生 anchor；没有恢复旧生产模型的原参数身份。本片仅训练 378 字 head，复用完整 400 状态 forward，不是 encoder/body/controller 联合训练。v1 独立审查中的“原 anchor”仅指这一固定已资格派生对象。

截至本源码提交，真实 I/O/assembly/train 结果均未产生；源码审查通过不替代实际运行。
