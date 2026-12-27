# T V3r2 只读消费者：独立源码物化请求

本目录只新增物化器、完整压缩输入和正式 normal 请求。已冻结的只读消费者 26 份源码与 15 份实际控制原文逐字不变。

根代理先按 `UPLOADS.json` 用正常文件通道 create-only 写入三份文件并核完整 SHA，再审阅并启动 `NORMAL_STATIC_REQUEST.json`。本交付没有调用 START。若响应未知，只检查原 key 与固定 `preparation_v1/PROCESS.json`、`STATIC_HANDOFF.json`；不换 key，不覆盖已存在输出。

物化器只使用标准库。它核既定 Python 文件，核压缩包、原消费者 packet、26 份源码与 15 份 normal/history 原文的完整身份；逐文件 create-only 写入并完整回读；对 18 个 Python 文件做 AST 与 compile，不 import 或执行它们。第二遍读取全部 41 个文件并保存身份。只有源码、历史 normal 控制和模板落盘，不读目标、模型、原科学 journal 或数值数组。

固定 normal 上限 120 秒、1 CPU 配额、1 GiB，进程工作边界 90 秒、CPU 30/35 秒、AS 512 MiB；剩余时间用于失败控制与完整小档案封口。源码准备成功不等于只读验收成功，更不等于科学结果通过。`INPUT_BINDING.json` 和任何 `first_readback_v1` 目录都不由本物化器创建；后续只读实际仍由根发布后授权。

固定目标根 `/home/qian-qi/work/ndu-text-block-v3r2-readonly-29c21622-20261226-v1`。除上传的 preparer/transport/request 外，`source`、`inputs`、`preparation_v1` 等目标必须不存在；只要已出现就拒绝。原科学目录和所有历史失败保持不变。正常终态和完整 stdout/stderr 需外部独立保存；`PROCESS` 明确只是封档前状态，最终同时核 `STATIC_HANDOFF`、完整 ZIP 和 normal 终态。
