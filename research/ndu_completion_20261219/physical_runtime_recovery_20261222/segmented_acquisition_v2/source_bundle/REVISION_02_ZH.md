# 分段恢复 r2：末次实际 hash 与原声明相连

原 B2 v1 已冻结发表 ef2f60db79fa6a29d4f570374d9b7c2e9df50579，但没有 AUTH/H/下载，保持不变。独审指出末次 own_output hash 只进入 MF，未与先前正确原 pin 比较；若中间 artifact 被更改，原 v1 当前 H 可错误标成功，虽后继会拒绝。

本修订只在原末次完整 hash 与 MANIFEST 保存以后、成功判定以前，比较当前实际 MF artifact 的 bytes/SHA 与已核原 range 或十二轮子的原 pin，且核完整 artifact 集合。没有新增读取。若比较失败，实际 MF 已保存，FINALIZATION_FAILED 保存首错/cleanup，真实退出非零；旧 RESULT 不作独立终态通过。

两个源码常量及 REQUESTS argv 指向新 source v2；没有执行过的 output/key/work unit 保持原请求，任何旧失败均不重放。原九个 range、官方 URL/所有 SHA、时间/RAM/CPU/读写帽、首段单独派发和 C 未授权均不变。resume_admission.py、原协议与 AUTH 模板逐字复用；原 source v1 保留。

这里只做源文本修订、create-only写入和全文字节回读，0 import/AST/H/HTTP/安装/模型。
