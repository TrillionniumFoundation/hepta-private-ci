# S3 全量原件归档协议

本任务是字节归档。原科学 H1a2a5de25fc-d253-17724 已完整 actual exit 0，科学接受结果为三个 seed 全 false。
原 source commit 是 2500f4258e07c9691266730233f6e54b8bc6a6b9；归档不修改任何科学门或原文件。

## 输入与完整性

- 原根为 PLAN.json.input_root，固定 264 个 regular files，共 720260587 字节。
- 原 MANIFEST.json 列 263 个其他文件；INPUTS.json 加入该 manifest 自身的 33603 字节及 SHA256。
- 所有文件必须与 INPUTS.json 的完整字节长度和 SHA 相同；追加、遗漏、软链接、硬链接、stat 改变均拒绝。
- 所有 96 ARRAYS、96 TRACE、6 trial 的全量负项和未接受结论完整进入 archive；不会按科学结果过滤。
- 另复制 72 个非大卷原件共 5976751 字节为 core，目录明确 core 不是全量；全量保留在 archive/parts。

## 执行与资源

唯一授权启动由 root 在审阅后执行。不得自动重放失败或换输出根掩盖失败。
ROG Python 3.14 标准库，-I -S -B，900 秒，MemoryMax 512 MiB，CPUQuota 100%。
脚本合作截止 850 秒；CPU RLIMIT 为 850/851 秒；单文件 RLIMIT 800 MiB。
创建新输出目录；启动至少 4 GiB 空闲，每个流式阶段保留至少 2 GiB。
归档最大 800 MiB，整个新目录采样/逐写累计上限 1792 MiB；不是内核目录硬配额。
xz preset 3，tar USTAR。统一 archive header 的 mtime/mode/uid，原成员内容逐字保持。
程序不导入 NumPy/Torch/研究源，不打开 NPZ 内部，不重做概率律、exp/log、梯度、LP 或端点。
CPU/墙钟与有范围说明的逻辑读写字节分别保留；不将逻辑 IO 称作物理磁盘 IO。

## 原件对照和分片

归档时每个原件流式 hash 并检查前后 stat。
随后逐个解压 tar member，同时流式读取原文件并比较每个字节、长度、EOF 与完整 SHA；必须完整 264 个。
全档按 196608 字节切片，每片保留序号、bytes、SHA256 和 Git blob。
重新按序读取全部分片，完整重组 hash/长度必须等于全档；不依赖尾部样本。
全部原件的 archive 保留在 output 根，public 中含完整分片、manifest、逐 member 对照、72 core 和解释报告。
私有 H 原 envelope 不进入 public；公开 H 只列本 agent 实际读回的 status/完整 stdout/stderr。
SOURCE_FREEZE 是源文件身份，不是执行通过；归档实际终态须另由 root 读取原 H。

## 计数范围

PACKAGE_RESULT 的 cost 在关闭最后 manifest 前截取，其 scope 明示。
最终 stdout 包含追加关闭工作后的时间/字节计数；H 终态另覆盖进程返回。
原科学 driver CPU、父 collector CPU 与归档 CPU 独立列示，不能把科学子阶段重复相加。
输入、脚本和已有结果保持；失败留下部分输出和可写出的 FAILED.json，科学原失败行不变。
