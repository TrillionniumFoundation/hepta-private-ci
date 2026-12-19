# JointAtom 参考实现：原始执行与完整回收

原始 job `1a2872cdcdf-774e-41e1` 在 Mac 上执行冻结 RUN.json 四源，仅启动一次子进程。权威状态 succeeded，exit 0，无超时；3 组、9 次正向 backup、11 项准确原因拒绝全部通过。child CPU 0.127834 秒，child 峰值 RSS 23,592,960 B；parent pre-receipt 0.159080708 秒，父子峰值 RSS 之和 44,449,792 B，进程组已消失。Mac 的 RSS 为观测值，不能改称硬内存上限。

本目录 original/ 保留原 10 件文件，共 65,639 B；transport/ 保留 H 原始 content.text。RECOVERY_VERIFICATION.json 核对大小、SHA256、Git blob 与原 inventory，四件 source snapshot 与冻结输入一致。后续回收没有重跑 verifier、Rust 或科学计算。JSON 中原整数与原始文本逐字保留。

验证覆盖经验联合原子、旧风险中性摘要兼容性、区间线性备份及同边际不同耦合产生不同非线性排序的反例。生产 Rust API 未改变；结果不构成总体分布误差界、外层一般 NDU/BSDE 完整后端、模型训练收益或全模态生成能力。
