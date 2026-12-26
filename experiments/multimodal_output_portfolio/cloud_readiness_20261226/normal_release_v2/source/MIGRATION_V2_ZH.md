# 正常发布工作区迁移 v2

首次 v1 build正常作业 1a2b2739c28-d253-2f875 在source_admission读取前拒绝共享work祖先mode0775。没有candidate、canonical目录或生产wrapper/map写入。

本版把所有新source、candidate、operator日志与观察输出放到 /home/qian-qi/.hepta-ndu-work/readiness-release-29c21622-v2，其所有新祖先0700，现有/home/qian-qi为0755。release_common.checked_parents与regular的所有权限/owner/单链接/原字/稳定读取检查逐字保持，不chmod共享目录，不扩大允许mode。

已通过离线26的完整原始ZIP及receipt、source快照与完整normal控制，以实际原SHA复制到私有evidence；不再次执行资格。原request/start/status/logs、stdout、process和receipt中的原路径、原job id均原字保留。admit分别绑定original_source/output用于核原normal命令，snapshot用于严格私有路径读取。完整90 ZIP成员、全部源文件、26/64原返回由旧validate与source_admission再读验证；正常call既不替换旧权限门，也不读取凭据。

新canonical目的地采用-v2且必须全部不存在；原v1源码和失败记录留存。其余四overlay、原dispatcher与生产父文件身份不变。所有运行仍需本v2源真实Git发表、完整读回及source receipt后进行。
