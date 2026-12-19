# 完整 Natural36 原件的普通 Git 归档

本步骤只传输已经结束的 desktop 科学任务 `1a286f5a904-774e-3f92`。
固定原 manifest 为 `b47526826e25e68866a5b747c8be127f6a8199e1`；
10 个成员加 manifest 共 11 件、5,469,231 字节。保持原字节，含所有负面结果。
不导入模型、Torch、指标或 RNG，不重跑训练、生成或旧 Colab 任务。

## 源和执行

归档源 blob 为 `75f2b35b92b5c1fec007cd6e6c12db340594bd9b`，独审
`d220c2bbb72257a570a3b53a334051b42ca98533`。最后一次远端源码文件替换遇到
传输 deadline，随后 file_info 遇 SSH255；该文件的更新状态尚未知，未执行。

执行将通过正常 H process_start 的正式 stdin 接口传入最终冻结源码，
argv 为 `/usr/bin/python3 -I -B -u - <本提交精确 SHA>`。
使用 configured host desktop，固定一次性 operation key，outer 240 秒、
1 GiB MemoryMax、CPUQuota100%、nice15。
源内 180 秒是 Git 调用共享预算，未声称最终 receipt/stdout 具有独立 180 秒硬门。
H 外层限制与实际终态分别归档；不会据传输断线重发未知 push。

## Git 写入范围

普通 `/usr/bin/git ls-remote` 已实际成功，使用既有正常凭据；
不读取凭据文件、不切换账号、不改全局 Git 身份。
全新 shallow/filter-blob-none/no-checkout clone 绑定研究分支的精确 parent。
完整 parent index 保留；只 stage 新目标目录中的 11 个原件。
所有源的 regular-file/单链接/前后 stat/size/SHA 先校验；stage 后要求只有这 11 个 A，
并核每个 Git blob。commit-tree 的临时作者为 Hepta Research Automation。
先保存 parent/tree/commit 的 push_intent，再重新核 remote parent，只进行一次普通 nonforce push。
发生分支变化、超时、拒绝或未知终态时保留原件与意图，先核 Git 远端和原 job，禁止盲重放。

源只能创建其自己的 `artifact_archive_v1`；若已存在立即拒绝，且不得向旧目录追加 failure。
本任务不删除工作树、科学输出或其他任务文件。
归档成功只证明原件可回收和字节完整；NPZ 指标复算及模型质量结论另行核验。
