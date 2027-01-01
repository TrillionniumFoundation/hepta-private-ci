# Canonical reference：完整原件接收与主审接合

已完整保存并复核本次 canonical reference 执行的 123 个归档成员。其中 122 个 run 原件合计 72,660,277 字节，含 16 条完整数据流、25 个物理分片。277 页远端原始响应均有原版本与摘要绑定；完整压缩包 18,088,560 字节，保存在 Library。

独立保存数据核验通过 996 项字节和结构检查；主审另外逐个读取全部归档成员，核对 manifest、原 OWNER/WORKER 身份、固定参考尺度和条件结论。两次复核均未重跑科学程序。

图像 T0 的已保存 canonical reference 误差上界约 6.139234e-10；语音 T1 约 5.967464e-9，语音 T2 约 5.888712e-11。它们是固定有理尺度 6369051672525773 / 2^53 下的条件界；旧程序实际尺度字节仍未观测，因此不把上述界移植为旧程序的无条件浮点误差界。

9 条 LOCAL 流保存 465 行局部输入声明，最终 LOCAL 输出尚未求出。原 Q2 collection complete 仍为 false；该事实与旧失败记录在完整包中原样保留。

## 完整交付

- Library 完整原件：ACTUAL_COMPLETE.tar.gz，libfile_fde3_f-9cd4657f9720819198d690555b373534_8da960a3c0b48191a74898256d846263。
- Library 链接：https://chatgpt.com/library?file_id=libfile_fde3_f-9cd4657f9720819198d690555b373534_8da960a3c0b48191a74898256d846263&account_id=personal
- SAVED_AUDIT_PACKET.original.json：完整 24 成员复核包的原文本与原摘要；包含 V1 失败、V2 更正、全部源码、完整结果、277 页索引和外层工具回执。
- ROOT_ACTUAL_ARCHIVE_JOIN.json / ROOT_ACTUAL_ARCHIVE_JOIN.py：主审独立归档接合及其源码。
- SAVED_AUDIT_ZH.md：具体数据流、原始限制、全部中断与更正。
- LIBRARY_DELIVERY.original.json：原 Library 回执和两个精确版本身份。

这一交付不增加仓库语义审计计数。固定审计基数仍为 1953/3898，剩余 1945；真实模型、概率律、原始浮点过程和实际费用的接入继续单独推进。
