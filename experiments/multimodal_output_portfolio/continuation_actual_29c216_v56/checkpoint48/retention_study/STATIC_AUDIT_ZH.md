# DS 保全写入路径与成本：独立静态审阅

## 结论与范围

只审查冻结 DS `bfd3251a1fb672b9f5cb050958ac1d72be603da9eb8ac137340faaf9e2aa6758` 源码及 root 已保存的只读观察。没有运行 DS、模型、数值 reader、native、codec、存储原型或新 H 作业，没有修改旧作业或冻结源。fresh `571b4bf5…` 的 field-specific wire 修复另行冻结，不是存储实验。

每个成功新逻辑 evidence 文件经过文件 fsync、父目录 fsync、完整读回后 `_write` 才返回。正常 capture 各有一份 entry 和 comparison，所以仅两份小元数据就至少有四次 fsync，新 CAS、stencil、失败原件和 INDEX 另计。entry 引用 CAS、dense words、stencils，不代表它自己包含全部科学内容。减少物理文件不能自动删除原有类型、字节、alias 与 prefix 检查。

优先候选是**每个逻辑写返回前仍单独同步的 append-only packing**：去掉每逻辑写的目录项更新，保留 `_write` 耐久边界。跨逻辑写或跨 capture group commit 会改变失败 prefix，不能作为同语义直接替换。本包只给设计和有限资格合同，不声称性能加速或 actual PASS。

## 1. 实际观察及其限度

`observations/LOGS_BYTES_01.original` 是原工具 stdout 的 bytes_hex 完整投影，2057 B / `cc2ad12a4323b6bc75810afacb5409aaed18a78d4ca44ec43612535c6f02b7eb`。NORMAL、START、STATUS00、LOGS00 全封套保留，未以重新序列化 JSON 替代原字。

| 原字段 | 值 | 可作出的判断 |
|---|---:|---|
| job | `1a2c6f4dd2e-49c7-222f6` | 被观察的原任务 |
| entry_count | 12141 | 遍历 entries 目录遇到的正规文件数 |
| entry_bytes_seen | 18005844 B | 当次 stat 的这些文件长度总和 |
| 最新 sequence / label | 12139 / active.candidate.3.partial | 四份完整读取之一的原字段 |
| phase | ds_current_r0_generate | 相应 entry 的原 phase |
| child 状态 | D | 一个 /proc 读取时的字母 |
| child ticks | user 225729 / system 3251 | 没有取得并套用 CLK_TCK |
| snapshot_atomic | false | 目录遍历、内容读取与进程观察不是同一时点 |

观察器并未仅计数完成 capture；同目录可有 stencil 或失败记录。最新 mtime 晚于观察开始时间，也说明这是非原子遍历。不能把12141当作成功 ACK、CAS、全部图或全部磁盘字节数。18005844/12141约1483.06 B/文件，是小 entry 的大小证据，不是全部 raw/payload 分布。精确分数见 QUANTITATIVE_RECORD.json。

单次 D、累计 ticks 和 mtime 不能分解 fsync、磁盘等待、模型算术、压缩或图编码耗时，不能证明卡死或 I/O 为主因。本稿不据此重启、更换 key 或修改运行源。

## 2. 真正调用的 I/O 来源

`ds_retention.py` 明确 `import gh_io as io`，不是 ds_io。绑定链是 ds_sources.configure → 原 hq_live_sources.configure 与完整 LEGACY_SOURCE_LOCK → 私有58b6副本的 eg_sources.configure → gh_bootstrap.configure → hard_gc/source/gh_io.py。DS 自有外层另用 ds_io 写 run 元数据与分段归档。这是冻结合同的源码结论，不冒称新取运行中的 loaded-module token。

本包只从现存 donor ZIP 选取指定完整成员并对锁核字节；不声称本轮重验全 donor archive。精确路径见 SELECTED_SOURCE_ORIGINS.json 与 FINAL_READSET.json。

| 原件 | SHA256 | 作用 |
|---|---|---|
| gh_io.py / 8722 B | 65bb0e0676c3cb2229facdfc89a995a633939181d8cfb9f4521e4ea44118677c | 新文件同步与读回 |
| hl_retention.py / 15557 B | 8cc33f7ca590b8521855c5e563e2852e535ddd4e2dde1a6ef637356a376ee041 | 继承 raw/load_part/graph |
| hl_io.py / 9906 B | c86ab3df2af1ad3bb5ee1757b66375fe5e354c75034115e00866b561a3aea832 | 完整单链接读取 |
| ds_retention.py / 22177 B | f52f579d0787febd6e680e2c63d3885da222dfade357360ec0dc42719e29370f | Store、原图与 ACK |
| dsr_retained.py / 21563 B | 3f5d1377ec101999fa79d0f7bde756b4da326869e11f3126a609b8b58a4de490 | 独立 CAS/图/ACK 验收 |

gh_io.directory 对已存在正规目录直接返回；这里不是每次递归同步所有祖先。新目录建立才 fsync 自身和父目录，不能把旧 COPY 的重复目录同步问题直接套到本路径。

## 3. 原顺序与不可移动的屏障

### 每次逻辑写

Store 先检查 deadline、唯一 name、单文件/累计 bytes/files 帽与 INDEX 预留，增加不可退款 reservation。gh_io.write_file 用 O_EXCL / O_NOFOLLOW / 0600 建新文件，完整写入、fsync(fd)、关闭、fsync(parent)、完整逐字读回，最后返回 pin；Store committed 计数在返回后增加。短写、同步或读回失败不退款、不返回成功 pin。

### CAS 与图

新 CAS 使用原 zlib.compress(raw,3)，完整 `_write` 后，仍经继承 self.raw 核 compressed pin、解压 EOF/无尾随、raw SHA 和逐字比较。只有已登记的同 SHA/长度 CAS 才复用。emit_part 完整保全 arrays、node JSONL、byte values、part 描述。首次 stencil 写完整 entry 再比较；重复 stencil 不同会尝试保存完整实际失败图。dense raw words、instance 编号与 tuple/list/alias 语义不可因物理 packing 变化。

### Capture 与 ACK

通常 project/encode 后先写完整 entry，再对持久原图 `_compare`，再持久保存成功或失败 comparison。全部成功才返回六字段 ACK：durable、sequence、sha256、run_identity、representation、phase_id。SHA 指逻辑 entry 原字，不含 inode。

确切例外：重复 candidate 在新 entry 前比较已持久旧 graph；不等时完整保存实际失败 graph。因此“每次比较都晚于当前 entry 写入”不是正确的不变式。后继必须保留此分支。

### 收尾与 reader

readback_all 重检全部 dense/stencil/entry、materialize 和引用，close 最后保存 INDEX。preserve_incomplete_index 只保全失败前缀，不造成功 ACK。ds_run 用原绝对工作/关闭期限和 hard_exit；只承诺此前耐久 prefix，不能保证截止前必然有完整 ZIP。

saved Progress 已是64项已完成报告一批，明确“不声称逐报告耐久”。这些报告不是 producer 科学调用依赖的 ACK，不能据此批准 producer 每64 capture 才 fsync。

## 4. 可复核的成本模型

设成功 `_write` 数为 F、新 unique CAS 数 B、正常成功 capture 数 N、stencil/失败保存/INDEX 等额外成功写数 X、新目录数 D。对这些实际成功调用的控制流：

\[
F=B+2N+X,\qquad C_{old}=2F+2D.
\]

这是源码级 fsync 调用计数，不是 syscall trace。异常路径可中止。12141 是扫描文件数，本稿不把它当 N；QUANTITATIVE_RECORD 中若给 N=12141 的数，只是标明假设的反事实示例。

每次写还有创建/关闭、完整读回、hash，CAS 又有解压和 raw 比较。时间分解为不变计算、写入、file fsync、directory fsync、完整读回和 close；各部分未独立测量。Packing 增加 frame/hash/range scan，仍保留编码、压缩与全部语义核验，不能把同步次数减半直接推成时间减半。

## 5. 未来新 profile 的精确差异矩阵

| 层 | 必须保留 | 必须显式适配 |
|---|---|---|
| Store | Encoder、zlib 字节、logical name/pin、alias、phase/sequence、每 `_write` 耐久返回 | 新 physical sink；不全局 monkeypatch 原 gh_io |
| Producer 读回 | compressed/raw SHA/EOF、GraphView、compare_original | RetainedView.raw/graph 与 Store.readback_all 三处 logical read |
| Source | model/kernel/owner 与全部数值父 pin | 新 storage module、loaded-path、before/after 与新 identity |
| Archive | 原逻辑字节、两片 whole SHA/CRC/EOF | physical pack/loose 与 logical members 两份目录 |
| Saved reader | 原 CAS、ACK、alias、数值及生命周期全门 | 独立 physical scan + virtual raw/json/infos/hashes |
| Budget | 原逻辑帽、非退款、final reserve、钟/AS | frame/header/physical files/异常尾部单列 |
| Result | typed ACK、loaded-result、三 prefix 完整 join | 唯一新 storage profile 和对称证据 |

旧 dsr_pipeline 要 receipt.member_count==len(a.infos)；旧 dsr_storage 把物理 expanded bytes 与 evidence/* 文件集合直接作为逻辑预算。只添加 range reader、其余不动，会产生确定 ABI 错配。需要 physical closure 与 logical closure 分栏，而且任何多余物理尾部/隐藏逻辑成员都拒绝。

## 6. 覆盖和未闭合项目

已全文读本稿涉及的 Store、gh/hl I/O、RetainedView、DS producer 收尾、saved retention/pipeline/storage/archive/run 和来源配置链。完整原字及精确覆盖记 FINAL_READSET；manifest/lock 字节检查不被计成全仓语义审计。

尚无 syscall 耗时归因、pack 可执行实现、独立新 reader、新物理峰值入场门、byte-only 对照或故障注入 actual。新原型与运行结果全部 null。此次只做文件/ZIP/AST 元数据与整数/有理成本核算，无新增科学。
