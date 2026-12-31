# 单数解析修复：实际控制与原日志后验结果

生产解析补丁固定在 `3486c287b42b4e434b1bea0a42a33a80430fcb27`，helper blob `ef05ee35d249363e27b76b88ed9dfd094dcd527a`。随后 `3b9fac9c1ace546996cd25a9506200791cfb3ab6` 只修正一项控制中的 SLOW 假设并保存首轮失败；生产 helper 没有再改。

首轮实际 14 个 Python 控制：13 通过、1 失败，原因和原日志见 `CONTROL_CORRECTION_ZH.md` 及 `controls-v1-run1/`。后继没有重跑 13 个未改控制，仅执行已冻结的修正项：1/1 通过，unittest 0.048 秒，完整子进程 0.256530 秒，日志 311 字节，SHA256 `4ae3ac63b9c321b094d80f56d6d851d7b8c06b9b9056383dbae8a665371d4680`。这不是“新源14/14一轮全通过”。

另一次原件后验验收函数实际退出 0，耗时 0.211337 秒。读取原 run 的完整命令回执和原始日志，逐名接受 4+18+4+1=27 项；同时核对原 run/source、clean before/after、四条命令退出码、真实同源 CLI 原回执和四次后读、原两份 lock 身份。产物为 `controls-v2-targeted/POSTHOC_NAMED_CASES.json`。执行前后 40 个冻结输入逐字节保持一致。

实际原 run `52915063172` / job `163821457064` 仍为 workflow failure。原 `06-native-model-only.cases.json` 的拒绝与原 `SUMMARY.json` 不变；原 fix/fmt 没有启动。后验解释是：该固定源码的 27 项原 Rust 命令实际成功，编排器因单数语法误拒绝；它不能把原 workflow 追改为成功，也不能把尚未运行的后处理记为完成。

本后继执行了 0 个 Rust 测试、0 次 CLI 构建、0 个模型调用、0 个新 workflow。所有负控制仅作用于临时日志副本。后处理后的源码若将来产生变化，不继承“同字节已测”的表述。
