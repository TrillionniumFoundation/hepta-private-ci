# source_v2：保留旧现场并恢复原 13 项执行入口

本次变更只修复已确认的源目录污染：Runtime 的 0 字节锁留在 source_v1，使原 exact25 检查收到 26 个条目。旧目录、锁、旧 binding 和失败 H 原件全部保留。

## 修改范围

四份源文件、五处路径行迁移到新的 source_v2 与 NUMERIC_BINDING.source_v2.actual.json。另 20 份共同源文件、四份 v6 数值源、原 Owner/编译器/用例/资源限制保持原字。SOURCE_FREEZE 仍检查 24 份源文件及四份 v6 pin，新目录严格为 25 个条目。

Root 已完成 71 项静态检查，包括全部 15 payload 和 INDEX/MF 的完整字节验证、五个精确替换、两个 patch 的正反向应用、24 份新源与 freeze、binding 唯一路径变更，以及两份固定请求的接合。完整 788 行材料化程序及后续入口也经过独立审查。

## 下一步执行

两个主机分别进行一次 create-only 材料化：先完整读取旧 26 份输入，编译检查 14 份 Python 源，然后创建 26 份新 payload、两次完整回读并核对旧目录和锁仍原样。H 上限 120 秒，工作 90 秒，收尾 110 秒，256 MiB，CPU 100%。这一步没有 Owner、编译器、模型或科学执行。

只有两台主机各自的 H、终态输出、收尾结果及原始 receipt 全部接受后，才填充实际 AUTH_build，继续原定 desktop 11 次 Owner 操作。保留实际 ELF 后转移至 ROG，再执行其原定两次 Owner 操作：四次真实 ORT forward 与一项 Cell 精确用例。固定的 scientific 案例总数仍为 8+4+1。

CONFIG 只填 approved=true 和本次正常来源 commit；请求再填完整 stdin SHA。执行包中的全部源与模板原字保留，当前静态检查不代表材料化或 13 项执行已经成功。
