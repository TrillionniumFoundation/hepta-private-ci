# Cache V3 原始工程回执独立接收

ROOT 以纯字节、ZIP、JSON、XML 检查完整原件，2,110 项检查均通过。实际 run 50373299389 / job 155405562985，事件 7c6aef7e557b5397e68ec01f46d9dca82f81df26，测试源 f6c34307bdd884b577783bac6e5617779eaaaae9。

23 件 payload 共 2,487,420 B、原 ZIP 1,461,857 B、319 成员、313 项 gate manifest 全量核对；34 源 pin 与四次快照逐字保持。42 条命令原 JSON 与 stdout/stderr、实际 API run/job/artifact、236 条 JUnit 及七个要求的实际测试叶均独核。未运行交付包内任何代码、测试或作者接收器。

236 / 236 测试通过，零 failure/error/skip；真实 CLI build 1203.0998902320862 秒，just test 922.1446831226349 秒。随后 just fix 在 600 秒预算超时，实际 600.097060918808 秒、退出 143，进程组已不存在；fmt 尚未开始。整个工程门禁仍失败。不得把 236 测试通过改成 fix/fmt 通过，也不得把未来后处理内容称为已测。

原 source.patch 为空，四个阶段均保持固定源。整门 pre-publication wall 2738.317569463 秒，self + 已回收 children CPU 2041.904386 秒；RSS 保留分别值，不相加也不宣称物理限额。1.45 GB CLI 原程序未下载到 ROOT；这里保留 CI 中报告的前后相等身份，未冒称本地重哈希该二进制。

ROOT 接收器的两次路径假设修正已在 ROOT_RECEPTION.json 留痕，仅修改接收器自身：execution_receipt.json 的实际名称，以及 setup/rustup 的实际目录。原始 artifact 未改，也未重跑 CI。
