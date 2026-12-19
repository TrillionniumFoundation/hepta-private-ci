# 首批四模态 encoder：实际 12 forward 的 ROOT 独立接收

正常 hepta-runtime job `1a28af3f5d1-774e-6582` 已成功退出 0；完整、持久终态与 stdout/stderr 原件均保留。本次是旧 loading-report JSON 错误修复后的独立新任务，旧失败原件继续保留；不把新任务改写成旧任务成功。

ROOT 以独立纯字节/JSON/ZIP/F32 接收程序核对 30 个交付文件共 943,754 字节；完整 ZIP 211,272 字节、14 个成员、13 个 manifest 项、解压共 209,940 字节。全部 SHA256、Git blob、CRC、正常分页版本/游标与日志区间一致，281 项检查通过。接收程序未执行候选 receiver、模型、decoder、训练、AST 或 RNG。

四种模态各有 base/control/repeat；12 条记录各含 768 维 pooled 和 normalized 两份 F32，共 6,144 字节。四组 base/repeat 的整条向量逐字节一致；各 control 的媒体、processor 输入摘要及输出向量不同。记录的整数 input_ids/attention_mask 还可由原整数值重建后复核摘要；未重建隐藏状态和图像张量。实际塔调用计数为语言 12、视觉 6、音频 3，符合输入路径。数值门通过；生成质量、语义质量、portfolio policy、自然 64 输入 bank 与训练通过仍为 false。

实际总 wall 117.24950439995155 秒、CPU 111.485997 秒、Linux ru_maxrss 5,148,684,288 字节；receipt 出版后计时 117.26629535295069 秒。12 次 forward 区间相加 74.34541301382706 秒；余下 42.90409138612449 秒包含导入、准入、加载、核验等，不能写成独立模型加载时间。视频单次 19.55—19.71 秒、图像 4.07—4.25 秒是这批合成输入的观测，不能担保自然 64 输入在预算内完成。

运行源为 `35303f378a57f62000c62908d72c9149f73e9104`，模型版本 `f9972ac22e696a105c482202646979e33e4b5a1e`，runtime lock `2e57ba51cea8f9188b8099881d92517a9f99a4bc`。39 个版本项、10 个 Transformers 源针及前后 15 个模型对象身份完全一致。模型完整文件摘要来自已验收的远端组装和本次源报告；ROOT 没有声称本地另下载、重算 1.5 GB 权重。

`DELIVERY.json` 为作者原件；`ROOT_RECEPTION.json` 与 `read_originals_ROOT.py` 是独立接收证据。输出版保留早期 progress 数值门 false 与最终 result true 的各自原件，不用最终状态覆盖历史。
