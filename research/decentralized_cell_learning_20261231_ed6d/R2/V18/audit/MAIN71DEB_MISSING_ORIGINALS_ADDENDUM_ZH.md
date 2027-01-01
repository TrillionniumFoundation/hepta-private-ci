# 固定 71deb 审阅：三份缺失原包的只读恢复附录

本附录续接独立审阅 Git `aa466bb2b1636573fc342165c7765e575c92e072`，只更新其中第 3、5、8 节的原件可得性。原报告、原科学与原失败均保留，不覆盖旧截点的缺口说明。

## 实际恢复

1. **Mixed R6**：从 Library v0 `libfile_fde3_f-888dd6c0898c8191b15269f93efb41f9_8da960a3c0b48191a74898256d846263` 恢复 `hepta_cell_mixed_r6_original_closed.private.zip`；1,964,710 B，SHA256 `e2490c3a06c26f45ecb26c45a842b1b9f92bea63f86a8b35baf84ada71486d81`。13 成员全部流式读出、长度和 CRC 通过。原 JUnit 的 516 个实际行均无 failure/error/skipped 标记；原 before/after 11,879 来源路径逐字相同。原 nextest 的另 1 ignored 属命令摘要，不能从未包含它的 JUnit 行中抹去。没有重新测试。

2. **Gaussian binary R2**：Library v0 `libfile_fde3_f-762036d64b088191bd552c3d2f8fbd21_8da960a3c0b48191a74898256d846263` 保存的是 21,685,341 B /395 成员汇总包，SHA256 `6c4201f1be5bd63b74f860cab51699d074ea1dfec6ac8a7087a1c1f44e983a54`。其 `original/CLOSED_RAW.zip` 逐字恢复为 **24,692,655 B**，SHA256 `4fac50dbf487cf37f825835ef1c394610acb997b56aabd569c61237e6d227c02`，24 成员全部流式 CRC/hash 核验。内层 `raw/GAUSSIAN_NODE_BINARY_QUALIFICATION_R1.zip` 为 24,412,200 B /8 成员，SHA256 `d47e14596d9fa266f7de90bb6c6d25fa60805528451e956acab320e7d1d563f4`；其中完整 `STATES.f64b` 为 23,692,889 B，SHA256 `ba97c01f7f3d479994c5e6ef1a04b922cd7f440649fa605e4c505287bc7c5518`。本次没有导入 codec、重算滤波/误差或执行旧参考；只读原 bytes。它仍不是此前 29,269,170 B 的旧 native/VM 包，两者不得混合资格。

3. **固定 c34 Full82**：Library v0 `libfile_fde3_f-28b6e87a3bd08191a2576d13ddc12f72_8da960a3c0b48191a74898256d846263` 的 root-reviewed closure 为 2,321,824 B /91 成员，SHA256 `5d72fc34a0823935504bf894a0fcbb0c2a76a6856509a285d291adae70da5d89`。其 `original/HCSN_C34_Full82_V2_Original_Scientific_Evidence_20270101.private.tar.gz` 为 2,264,767 B /9 成员，SHA256 `d6e31af06935aa0676f35d28c27b47f02d4034e8266c93e9db3899beb43b5075`；再内层 `science_bundle.tar.gz` 精确为 **2,222,340 B /110 成员**，SHA256 `04b9a15993e6b9e6d8431bfc5d1de89ab18d80854648282efd6c90e062f73f69`。三层 gzip 均完整读至 CRC trailer，全部 regular member 长度及 SHA 已记录，未向文件系统展开任意成员。原 99 candidate inputs＋4 外层合同、82 方法仍是原执行身份，不借恢复转为当前 71deb 整仓复现。

## 范围与保存

所有恢复件在 `/tmp/Hepta_Main71_Missing_Originals/`。已恢复原件在现有 Library 项目内，不重复上传原包，也不重写其版本。独立成员索引、选中 Library 原始元数据与本附录单独封存。Library 搜索第一次未加引号、元数据扩展名过滤未命中 tar.gz，不作为“Library 无该原件”的证据；后续精确标题检索定位到合法原项。

本次没有科学、模型、训练、项目编译/测试、owner、付款、HIA 生成或 ref 写入。解析 tar/ZIP/XML/JSON 和标准身份核对只计原件保管工作。最终 HIA afterimages 的独立审阅仍须等待实际输出，不能借本次恢复提前通过。
