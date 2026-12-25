# CUDA 单文件来源候选交付

最终只读候选位于 candidate_v2/；candidate_v1 与 draft_02 的早期文本均保留，不作为执行来源。
SOURCE_MANIFEST.json：1180 B / SHA256 202fee4fe0766ebfbd876d4dc7b47d3b583f2a2b73e19b1e90c5fbcca224760a。
provider_cuda_copy.py：194 行 / 10038 B / SHA256 90955b52d57493e9eddf98b72ad64f2239a78a4c11f333bd83c92051dda5a453。
loaded_closure.py：722 行 / 43063 B / SHA256 b9e6f6331e7d454f10845ee14f1639c9d95bc79e40a970af32868454d3dda628。
REVISION_01.patch：6151 B / SHA256 d779c347201b2842c6711fb0133e8ad5465613060921c82e4afa9ff6a473460f，实际生产接线只有 30 新增行。

唯一正常元数据 H：1a2a5dbd31c-d253-176e7，actual0，821 B stdout / 0 B stderr，双 EOF、完整/持久/终态确认。
操作仅 AST、固定父字节替换、源码写入/前后 SHA/回读；0 候选 import、0 qualification、0 Native、0 模型、0 cloud。
ACTUAL_ASSEMBLY.private.json 包含完整 request/start/status/read，留 private；ACTUAL_ASSEMBLY_PUBLIC.json 是无会话字段投影。
SOURCE_READBACK.json 为最终 8 文件完整 H 字节回读；父 loaded_closure、官方保存 receipt/RECORD、draft 首末未变。

实现不新增网络请求：只消费当前运行已完成的官方 whole-wheel/RECORD cache、distribution 与 known；唯一路径完整 SHA、全 bytes equality、ELF、root/nonlink/单链接/不可群组或全局写、maps dev/inode 必须全部通过。所有未命中路径仍走原门，不放宽 SYSTEM_ROOTS。
两次 bounded 文件读取均有 fd/路径首末核验与 deadline；实际 I/O 最多 2048 次 read。两个最终 body 各704288 B，join 时瞬时最多约三个同等 payload 加分块/元数据对象；原内存/时间限额不变，没有把它记作零成本。
close 重新核整个来源；返回的是磁盘来源等同，不是 pip 包归属、进程内存、ABI 或模型证明。provider 文件当前没有已核 bytes/uid/mode/ELF，未来若任何一门不符必须拒绝。

建议发布两组：
A：原生产目录 loaded_closure.py 应用 30 行增量；新增 provider_cuda_copy.py、PROTOCOL_ZH.md、SOURCE_BINDINGS.json，共264 changed lines。
B：QUALIFICATION_PLAN_ZH.md、完整patch、STATIC_REVIEW、SOURCE_MANIFEST与本交付/AST脚本/实际元数据投影/回读，保持合计<500。
loaded_closure 全文快照用于审阅，不能把722行在新Git路径整件复制后声称<500新增。
具体 Git 映射在 SOURCE_BINDINGS；正式 cloud profile/capsule 新增 helper role 后必须重新冻结发布，旧54/46计数不沿用为新实际结果。

当前资格只有明确计划，没有实现/执行 checker，也没有取得额外官方 wheel 字节。后续可先冻结有意义的纯离线资格，根审阅/发布后授权；本交付不据AST宣布通过。
