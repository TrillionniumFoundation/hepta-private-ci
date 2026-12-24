# 固定 HIA 编译器依赖取得

普通 Git init → depth-one fetch 精确提交 → detached checkout；只创建新的任务目录。固定 Hepta d3e2c90173cf733e42b299d0c4274df4b593a12f / tree 8d8b0fb8d015fb7edab302498bb9ed4c74ab6f49。正常 Git API 完整树为 2,580 个 regular 100644 blobs，共 72,216,576 B。

完成后逐文件核 Git blob、完整 SHA256、文件模式和首末身份，并核固定 contract 的全部 915 个 cold 成员。NativeBuild 原依赖校验继续保留，后续实际构建还会执行；本步骤不构建、测试、安装依赖或执行模型。

使用已读完整身份的 /usr/bin/git 与 /usr/bin/python3.14。只禁交互终端提示，不改变 Git 配置、授权或凭据，不搜索凭据。原 checkout、ref、模型、训练进程及旧 UNKNOWN 任务不动。任何失败留存，不自动改路径或重试。

H 上限 600 s、CPU100、512 MiB；内部 540 s。fetch 最长 240 s、checkout 120 s；文件最大 128 MiB，最终目录 256 MiB / 6,000 文件，起始 1 GiB 空闲、保留 512 MiB。源码读取只作身份核验；Git 网络响应日志保存在自有任务根，不在聊天输出。实际退出 0 和完整读回后才能记为已取得依赖。
