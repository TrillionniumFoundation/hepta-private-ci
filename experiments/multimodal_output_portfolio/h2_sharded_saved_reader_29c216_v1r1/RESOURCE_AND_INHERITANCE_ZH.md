# R1 静态 I/O 计数与未改变的资源门

## 保持的硬上限

|阶段|work / close|CPU soft / hard|AS|normal|
|---|---:|---:|---:|---:|
|plan / CAS / comparison|300 / 60 秒|240 / 270 秒|2 GiB|420 秒|
|graph / join|600 / 60 秒|540 / 570 秒|2 GiB|720 秒|

每个 normal 仍为 1 CPU、nice 15，保持原 `min(allowed_affinity)` 选择，并新增保存选择前的完整 allowed affinity。没有移到另一 CPU、解除 affinity 或修改权限。共享调度造成的 wall 不可由 source 预先保证。

全部原门保持：source 8 MiB、INDEX 128 MiB、file 128 MiB、blob 32 MiB、raw 48 GiB、原树 12 GiB / 240,000 files、每 journal 64 MiB / 每行 8 MiB、单 stage 原件 128 MiB、小 ZIP 160 MiB、新输出总 4 GiB、最终成功 shard ZIP 总输入 2 GiB。分片 table、1M nodes / 16M visits 的原单图门、MAX_TASKS 8192 与 max_parallel 1 都不变。新增遍历目录数 240,000 / 深度 128 是资源拒绝门，不授权漏项。

## 可由源码证明的变化

设 F 是实际文件数，D 是目录数，E=F+D-1，B 是 inventory JSONL 总字节。

1. 旧 snapshot 使用整树 eager `sorted(root.rglob('*'))`，第一个 loop checkpoint 直到求值结束。新 walker 在每个目录/每项枚举前后检查期限；内存排序每次仅对一个已受总项数门限制的目录执行。全树排序改为每目录排序，总比较阶为 `sum n_d log n_d <= E log E`，路径对象不再为整棵树同时建立。
2. 旧 loop 对每个普通文件显式查询 is_symlink、is_dir 和 lstat；新 loop 用一次 no-follow DirEntry.stat 完成三项判定。目录增加两次 fd stat 和进入身份核对，文件内容 SHA 读取不减少。这里计的是源码操作；不把 filesystem 缓存和系统调用合并差异冒充实测加速。
3. 原 47,363 次 entry 完整 SHA/JSON 读取和 graph scheduling hints 不变；其 source read 每件仍保留 fstat-before、fstat-after、path lstat/完整 EOF。新阶段事件将它与 inventory walk 分开观察。
4. 普通 JOURNAL 仍 128 行/1 MiB。inventory 阈值改为 4,096 行/1 MiB。阈值触发的块数至多 `floor(F/4096)+floor(B/2^20)`，再加末尾一次同步；初始化另一次 file fsync。以 F<=240000、B<=64 MiB 计，阈值/末尾同步总至多 123 次，初始化另计。旧相同上界为 1940 次，初始化另计。这是最坏静态上界，不是 V1 实际次数；V1 inventory 0 行，未发生库存行批量同步。
5. 每条原 JSONL 仍写一次；最终 SHA/EOF、archive 输入全 SHA 和完整 ZIP SHA/CRC/EOF 均保留。部分 inventory 的每条写入没有成功 ACK。byte cap 未按压缩率放宽。

## 内存与时限边界

原 INDEX JSON、预期文件字典、所有 scheduling rows 仍要同时容纳。新 walker 存每层排序条目和已见目录 identity；没有把这些 Python 容器体积伪称精确 RSS 界。2 GiB 是运行拒绝门，不是作者测得的需求。文件/目录项数、日志字节、深度和输出门使逻辑工作有界，但共享 CPU/磁盘的耗时无静态有限上界保证。

新增诊断最多 14 个阶段事件和一件小 INVENTORY_STATUS，仍从同单 stage 128 MiB 余额扣除；未另加额度。只读 side 文件和实际成功源/控制读回照旧，初始及结尾 source/input identities 照旧。最坏截止没有额外补档保证，已 fsync 原件留在唯一失败目录。

## 继承范围

所有数学、完整 inert graph、CAS、native saved wire、projection、global semantic joins、原正常控制历史和原 source provenance 逐字继承。变化限于新 namespace/key、inventory 遍历/同步政策、可关闭流的持有权、deadline 异常类型和阶段元数据。`metadata/R1_SOURCE_DIFF.patch` 与完整差分列表逐项给出；旧 STATIC_REPORT / RESOURCE_BOUNDARIES 等 metadata 作为 V1 原字历史保留，不当新 R1 实际报告。

本修订没有执行任何 planner/worker/join，也没有重读远端 195,073 件原件。只运行作者的本地文件身份与 AST/ZIP 静态封装，不提供新的数值、性能、导数或训练结论。
