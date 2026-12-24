# S1 已完成成本准备的纯字节交付

本目录封存已经完成的 S1 原始结果；没有重新计算成本、运行模型、求解 LP、打开 NPZ 或导入科学模块。
源为 ../results_v1/costs-v1，原 MANIFEST SHA 8b8f63893f260bc33e30415a8110eb92b769f2ba3984af84fabf7fc2ee49b030。
COSTS_ORIGINALS.tar.xz 恰好包含原 manifest 列出的 23 个原件及原 manifest 自身，24 个 member 均逐字反读相等。
原结果保持原位、原字节；归档 member 时间/mode 是归档元数据，不代表原科学文件重写。

## 直接审阅

三个 COST 原文和完整 PARENT_RESULT 原文另行逐字复制，便于阅读。SUMMARY.json 只提取保存 JSON 的原 rows、anchors、work、费用、调用数和身份来源。
INPUT_IDENTITIES.json 与 SOURCE_RUNTIME_IDENTITIES.json 保存原结果中 before/after 字段及 worker 已观察输入身份；不重读这些 NPZ、模型或运行时文件。
原 S1 parent/worker/child-driver 的 CPU 与 wall 计量有重叠作用域，不能直接相加。原 parent 的三次 saved-reference-vector 复核费用保留，未在本交付重复。
原 cost_gradient 属于保存的 dyadic anchored smooth reference；actual_qplus_gradient_claimed=false 保留，不能据成本向量文件宣称实际 q+ 硬预算或 LP 方向已通过。
原 S1 H 实际 exit 0、完整/持久/terminal confirmed 和 83/0 双 EOF；公开 S1_H_TERMINAL 是终态投影，完整服务回包另存私有目录。
OWNER_EVENTS 原文中的 session_from_getsid 是本地子进程的 OS session 数值，属于回收证据，不是服务会话 token。服务 nonce/session-token/account 字段不加入公开包。

## 发布与恢复

完整 archive 原件保留；Git 使用固定 196608-byte parts，最后一片可短。ARCHIVE_PARTS 列出顺序、偏移、大小、SHA；拼接后必须等于 archive 全字节。
ORIGINAL_MEMBERS 列出全部 24 原件及字节/SHA，BYTE_READBACK 记录本次字节检查范围。
PUBLICATION_GROUPS 每个文本组小于 500 行；二进制分片每组至多 8 个。root 是唯一 Git 发布者。
PACKAGING_USAGE 只计本次封装；交付外层 H 终态由调用者另外实际读取，不由 writer 在自身结束前自证。
