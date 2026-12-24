# 固定来源候选的有限资格设计（未执行）

本文件是后续资格输入合同，不声称已实现或跑过 fixture。实际 checker、全部固定 case 数及唯一请求须另行冻结并经根审阅发布。

输入：已核完整官方 wheel（2243632 B/SHA7f82250d…）及完整 RECORD；若 ROG 未留该完整归档，不从 provider 或其他版本补齐，不自动下载。根可另授权固定官方 URL 的普通有界 byte acquisition；完整 SHA/安全 ZIP 成员通过后才提取唯一 704288 B 原 member。本候选源装配不执行此步骤。

正向资格必须含真实官方 ELF 原 bytes 的解析、sha 与 byte equality；文件系统仅用显式 fake OS/fd 模型，不往 /usr/local 写，不导入 Torch/CUDA。完整现场 provider 通过仍只能由未来正常已授权运行观察。

必要的拒绝/边界集合：
- whole-wheel receipt 的 name、version、URL、完整 SHA/full_sha_verified、RECORD SHA/member identity 任一不符；missing known/distribution、错 reference owner/stat/base。
- 错 provider 路径、alias、symlink 父目录/末文件、非 root uid、group/world 可写目录/文件、nlink>1、特殊文件和错 extent；特殊末文件在 open 前拒绝。
- 完整真实 body 的任意一字节修改、截断、额外字节、早 EOF；合法短 read 拼接与真 EOF成功；1024 次仍无 EOF拒绝。
- deadline 在打开前、循环 read 前/后、返回前耗尽；读/关闭异常保持第一错误，所有已持有 fd 均尝试关闭。
- 路径/父目录/文件 stat 在末次复核改变；ELF class/endian/type/machine/越界 headers/不存在 executable PT_LOAD/writable-executable segment（这些结构反例需清楚标注因固定完整 SHA 已会先拒绝，纯 elf() 单元仅核解析器）。
- map region 错 shape/ASCII、dev/inode、shared permissions、W+X、零 executable、过量 region；原 deleted/其他绝对路径仍走原拒绝规则。
- LoadedClosure 真实方法的 narrow 接线：只此精确 mapped-file 角色，其他 _provider_system 字节规则不改；close必须重核、变更拒绝；失败时 maps rejection 获得本次 observation，不残留前一个文件的 context。

所有参考读取与输出计费，允许失败保留 partial，不把 mock通过升级为云现场/ABI/model通过。禁止 fixture 改生产常量以制造正例，禁止试探匹配多个候选库/哈希、运行 setup/build/install、加载共享库或新 checkpoint。
