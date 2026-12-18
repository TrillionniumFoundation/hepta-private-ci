# 已曝光世界账本：3,952 个完整物理身份

本次只对账已保存的旧实验，不产生新世界、Actor、DP、求解、反向传播或随机数。旧 3,824 个唯一完整 signature 与上一批已读完结果的 128 个 signature 逐项去重，交集为 0，合并得到 **3,952**。新附录为 IID 64、OOD 64，每组 index 0–63 完整且唯一；旧历史文件作为前缀逐字保留。

旧历史 SHA、128 附录 SHA、原完整 RESULT SHA、原冻结协议 SHA 都固定后读取。结果状态 COMPLETED、128 个完成 slot、56,314 状态与原协议身份一致。新增账本 `NEXT_KNOWN3952.private.jsonl` 为 1,595,276 字节，SHA256 `0e68393c91278d7478fc3252f04bceba790b624c632baa431f7af1dccbcf61e9`；完整 SHA256 镜像为 126,464 字节，SHA256 `c115304bf7754981f669d6e3efa9f5f42eef7c37a8b6129bc767cd09b8b6eec1`。

实际只读核对约 0.3095 秒，在原 desktop Python 环境运行，CPU 10/12 秒、AS 256 MiB、单文件 4 MiB、外部 30 秒上限。原 job exit 0、output_complete/durable/terminal_publication_confirmed 均真。保存的私有证据包 389,099 字节，SHA256 `df8a606bf86d517af279afa7aaf3118db59bbfae5551c6f3294a3838d973e49b`。

这个账本明确将上轮 128 个世界标为已经曝光，可用于下一次预先冻结的新世界采样排除。没有重新验证各世界图、Actor 输出、价值、历史随机发生过程，也没有分配新 alpha、选择新候选或作质量/显著性结论。尚未启动下一次新世界挑战。

完整 signature 与原实验结果放在私有证据包，Git 保留可复核源码、原小回执与执行身份。源码 Git blob `db25bd684e02e07a488e366300c7ad5c77fb3c53` 在唯一一次只读运行前已保存，程序自身 SHA256 为 `b8796111ed1f0f6dd40807ceef1b41ce72fdb77a7047b8db8f1b4a563eb1977e`。
