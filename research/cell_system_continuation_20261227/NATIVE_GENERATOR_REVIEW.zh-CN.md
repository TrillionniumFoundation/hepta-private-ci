# Agentd 原生数值门控：根审阅与接入范围

本次接入现有长期 PlasticityRuntimeOwner 的可选数值一致性门控。默认关闭；部署者固定解释器、consumer、配置、HIA image、ABI、私有 spool 与持久 fence。提案不能选择 executable。原 Rust generator、当前 owner/frontier、Generator/Observer、独立评价、durable anchor 和采用链继续决定候选合法性。

## 已检查内容

根逐块阅读全部七个新增 Rust 文件及三个现有文件的差异；核对全部十个最终源码 Git blob。只读 `verify_package.py --repository .../final` 实际返回成功：94 个归档成员和 10 个源码 pin 一致。根另核对 package 清单的 23 个成员及清单自身，共 24 个文件；未重新启动 Rust 测试或 private service。

原资格作业 `1a2b729ad78-d253-3d196` 在 ai395 执行：Agentd 默认库 279/279；另选 ignored 真 service 测试 1/1；4 次新 native、4 条历史观察、1 次已释放 lease 拒绝。构建基线为 `42a5717d4c79f04160998724c8efb3b3eb366475`，不能替代与 canonical continuation 合并后的回归。原始负控、类型比较失败、旧 fence 别名失败和修复均保留。

归档 `EVIDENCE_ARCHIVE_V1.tar.gz`：356,250 bytes，SHA-256 `aa1ed21187484a3e4b8ef49bfd237c5de2f0924dfc31ddf9d1ac6bcf8b94e35b`，Git blob `64d1abbd677572cecca8125bbb0bba26d9178c3d`。95 个归档项包含一份 manifest。测试可执行文件 SHA-256 `8a42bd3aa45298a55b82ac7a7559a926429203537e09bc636cb3ce3974ecc136` 与 HIA image `89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099` 分别记录。

## 已解决的实际问题

复制 File 共享 open-file-description 与锁；独立 `/proc/self/fd` reopen、inode/设备/权限/长度检查及独占锁修复了双 owner 风险。pending 在启动前 fsync；不确定结果、损坏记录及冷启动 pending 均阻止再启动。未知 native 结果不被自动重试或重置。响应要求十进制字符串类型、原顺序、调用参数、request/config/artifact/generation/lease/release 一致。

## 分片与组合回归

G1 只加入四个测试文件；G2 加入三个实现文件；G3 接入三个现有文件、完整冻结 package 与本文。前两片没有激活新模块。实际组合提交 `fd2ebca193ca6d7ae431ce64ae2882b0e013789a` 已完成一次 Agentd 默认库回归：288 通过、0 失败；1 个 ignored service 测试未选中，未重跑冻结真服务请求。实际 `codex-rs` tree 为 `f85d6821230e21b472caf6b7526f41850c2b320b`。

真实 owner 前置检查使用现有临时 store 与测试密钥；真服务资格使用研究 profile，未伪造生产签名。当前作用是数值门控，未证明加速。管理员部署路径保持不变是既定假设；同 UID 并发替换不在此契约。异常 observe/kill/wait I/O 可能留下子进程，持久 pending 继续拒绝重启，未声明硬进程寿命上界。真实 profile/credit producer、生产 signer enrollment、独立评价、完整选择与采用仍需接入。

源码与完整历史见 [冻结交付](../../tools/cells/agentd_native_generator_20261227/README.md)。

## 组合证据的独立验收

作业 `ai395:1a2b7440a7b-d253-3d4e1` 退出 0，无自动重试。完整 driver 墙钟 200.531398613 秒，Nextest 区间 114.898 秒。根独立核对 60,306 字节原归档 SHA-256、46 个归档项中的全部 45 份源记录、可读 RESULT/JUnit 与原件逐字节一致、288 个零失败 JUnit case，以及交付 subtree `3ff8d161096a935ff4e90f8a9838cb1b32907374`。这项验收未新增 native 调用；见 [根核验记录](NATIVE_GENERATOR_COMBINED_ROOT_REVIEW.json) 与 [完整组合包](../../tools/cells/agentd_native_generator_20261227/combined_fd2ebca/README.md)。

原 978,032,592 字节 Rust 测试 ELF 的自识别及独立哈希回执保留，但未在 Cargo 缓存重用前独立复制。组合后曾观测到另一个 991,787,768 字节 ELF；随后复制尝试在打开源时收到 FileNotFoundError，尚未复制任何字节，原因未确定。原失败作业与后续明确不含完整 ELF 的成功归档均保留。两份完整 Rust ELF 均不宣称独立留存或可复现构建；13,800 字节固定 HIA image 是另一份已留存产物。
