# B04：官方 Zenodo 元数据八位说话者原件审计 V1

状态：**COMPLETED_METADATA_ONLY / PEER_READY**。本报告来自已取得的 JSON ZIP 原件；审计没有下载或读取音视频、alignment、模型、权重或目标像素，也没有重放旧 M0 的 17 GET 或旧 RUN。

## 1. 本次闭合了什么

预定八位说话者共 800 条原始记录，逐位恰好 100 条，条件字段实际为 `p/l` 各 400 条。原件的八个字段全部是 JSON 字符串，字段名是 `BLOCK` 和 `TRANSCRIPTION`，不是此前网页说明中出现的 `SESSION` 或 `TRANS`。这一结论限于本次读取的官方归档版本及八位说话者，不将旧网页的 `l/r` 静默映射为新原件的 `p/l`。

发现 19 条 `WRONG`；其余 781 条为 `CORRECT`。按同一说话者、完全相同 `UTTERANCE` 配对，有 399 组各含一个 `p` 和一个 `l` 的提示对，另有 s6 的两个单独记录。训练、开发、测试之间的原始提示串以及非占位转录串没有精确文本交集；三组转录原字段交集均只有字面量 `-`。

这些结论闭合的是元数据结构、原始标注分布和字面匹配。它们尚未证明媒体文件连接、时间单位、同步、真实口述内容的词级展开或独立同分布采样。

## 2. 来源、输入身份与读取范围

官方发布记录：[Zenodo 3736465](https://zenodo.org/records/3736465)。本次只获取页面已列出的 `lombardgrid_json.zip`，观察到的下载链接为 <https://zenodo.org/records/3736465/files/lombardgrid_json.zip?download=1>。作者官方入口为 <https://spandh.dcs.shef.ac.uk/avlombard/>。下载来源与页面可见许可信息沿独立 acquisition receipt 保存；本报告的统计依据是取得的归档字节，不是网页摘要。

| 身份 | 实际值 |
|---|---|
| 原件路径 | `/workspace/shared/b04_zenodo_metadata_acquisition_v1/lombardgrid_json.zip` |
| 字节数 | 64,938 |
| SHA-256 | `1de3299baaa6a13d8bcd458a688c94f2288a0ecca8b5a6817a055b393f5a98a6` |
| MD5 | `070bf2b1570d9381215e7e57d8f58a21`，与官方页面列值一致 |
| ZIP 中央目录 | 55 项；其中 54 个 JSON 文件 |
| 本审计完整读入的 JSON | 8 个；171,553 解压后字节；800 条记录 |
| canonical 审计运行 | 一次，退出 0；8 次成员读取；0.397795594 秒 |
| 原件保护 | canonical 审计前后归档大小及 SHA-256 相同 |

ROOT 另有全 54 JSON 的只读核验。本报告不把那次工作列为自己的 54 成员独立读取；本次独立范围是中央目录及选定八个成员。每个选定成员完成完整读取、CRC 校验、SHA-256、重复 JSON 键拒绝及 JSON 解析；未将成员解出到媒体目录。

本次读取预算是归档不超过 1 MiB、目录不超过 128 项、每个选中成员不超过 64 KiB、选中解压总量不超过 512 KiB、每位 100 条、每个结果文件不超过 4 MiB。实际值均在预算内。审计入口为 `audit_metadata.py`，14552 B、296 行，SHA-256 `f4a75351d7dd4b9fa8e9309e07133f6cbad31ce7be2b8cd02e5ead1b2c98c529`。

初次结构查看把旧网页 basename 当作 ZIP 成员名，在检查中央目录时断言失败，尚未读任何选中 JSON。实际成员路径是 `lombardgrid/json/s2.json` 等。此后有两次元数据查看，各读取八个成员，再进行上述 canonical 审计。`INSPECTION_HISTORY_V1.json` 保留这一审计工具的命名假设错误；不能将它写成语料损坏，也不能宣称本任务总共只读过八次 JSON。

## 3. 全部字段与实际值域

每行恰好包含下表八个字段，800 行均全部存在；全部值为 `str`，空字符串和 JSON null 均为 0，没有重复对象键。

| 字段 | 本次全体原始分布 | 解释边界 |
|---|---|---|
| `SPKR` | `s2,s3,s6,s7,s4,s8,s5,s10` 各 100 | 与对应文件说话者相同 |
| `BLOCK` | `"1"`:400；`"2"`:400 | 保留原名和字符串类型；不重命名为 session |
| `INDEX` | 字符串 `"1"` 至 `"10"` 各 80 | 每个说话者各值 10 条 |
| `SUBINDEX` | 字符串 `"1"` 至 `"10"` 各 80 | 每个说话者各值 10 条 |
| `COND` | `p`:400；`l`:400 | 选中原件没有 `r`；不据此改写其他元数据版本 |
| `UTTERANCE` | 401 个不同字面串；399 个出现两次、2 个出现一次 | 完整 401 项频数在 JSON；本审计不扩展为英文句子 |
| `STATUS` | `CORRECT`:781；`WRONG`:19 | 保留标记，不以其他字段覆盖 |
| `TRANSCRIPTION` | `-`:781；17 个非 `-` 字面串共 19 条 | 下表给出全部字面值，不作 fallback 或清理 |

`BLOCK="1"` 对应 `INDEX="1"…"5"`，`BLOCK="2"` 对应 `INDEX="6"…"10"`，每个 index 各十条。同一 index 的十条只有一个条件值，但条件随说话者/index 变化。下表按数值显示 index 1→10，仅用于展示；原字符串未改。

| 说话者 | index 1→10 的 COND 原值 |
|---|---|
| s2 | p,l,p,l,p,l,p,l,p,l |
| s3 | l,p,l,p,l,p,l,p,l,p |
| s6 | p,p,l,l,p,l,p,p,l,l |
| s7 | p,p,l,l,p,l,p,p,l,l |
| s4 | l,l,p,p,l,p,l,l,p,p |
| s8 | p,p,l,l,p,l,p,p,l,l |
| s5 | l,l,p,p,l,p,l,l,p,p |
| s10 | p,p,l,l,p,l,p,p,l,l |

因此不能用 `BLOCK` 或简单奇偶规则替代真实 `COND`。本 JSON 没有媒体路径、采样率、帧率、起止时刻、alignment 单位或同步偏移字段。

### TRANSCRIPTION 全部分布

| 原始字符串 | 次数 |
|---|---:|
| `-` | 781 |
| `#lwi(zee)4s` | 2 |
| `#pgb(zee)3p` | 2 |
| `bbam2p` | 1 |
| `bbif8a` | 1 |
| `bgad2s` | 1 |
| `brag2n` | 1 |
| `lbbh2a` | 1 |
| `lrbizp` | 1 |
| `lriy4a` | 1 |
| `lwia1n` | 1 |
| `pbae8p` | 1 |
| `pbiczn` | 1 |
| `prwg3s` | 1 |
| `pwbk7a` | 1 |
| `pwwx5s` | 1 |
| `sgbx4p` | 1 |
| `swip9a` | 1 |

781 条 `CORRECT` 的转录均为字面量 `-`；19 条 `WRONG` 均有非 `-` 转录。这是原件相关关系，不是把 `-` 当语音标签或把所有 `WRONG` 自动“修好”的规则。转录字符串长度分布为 1:781、6:15、11:4。四条 11 字符标注包含 `#` 和 `(zee)`；本审计不删这些字符、不截断至六位、不猜注释语义。

## 4. 预定 split 与每位统计

分配在读结果前已固定，未按异常数量、文本或任何质量重新选样：train=s2,s3,s6,s7；dev=s4,s8；test=s5,s10。

| 说话者 | split | 记录 | p / l | CORRECT / WRONG | 不同提示串 | 精确 p/l 对 | 两条均 CORRECT 的对 |
|---|---|---:|---:|---:|---:|---:|---:|
| s2 | train | 100 | 50 / 50 | 100 / 0 | 50 | 50 | 50 |
| s3 | train | 100 | 50 / 50 | 90 / 10 | 50 | 50 | 40 |
| s6 | train | 100 | 50 / 50 | 96 / 4 | 51 | 49 | 47 |
| s7 | train | 100 | 50 / 50 | 99 / 1 | 50 | 50 | 49 |
| s4 | dev | 100 | 50 / 50 | 99 / 1 | 50 | 50 | 49 |
| s8 | dev | 100 | 50 / 50 | 98 / 2 | 50 | 50 | 48 |
| s5 | test | 100 | 50 / 50 | 99 / 1 | 50 | 50 | 49 |
| s10 | test | 100 | 50 / 50 | 100 / 0 | 50 | 50 | 50 |
| 合计 | 固定 3 组 | 800 | 400 / 400 | 781 / 19 | 401 | 399 | 382 |

| split | 记录 | CORRECT / WRONG | 不同 UTTERANCE | 非 `-` 转录种数 | 提示及非 `-` 转录并集种数 | 精确 p/l 对 |
|---|---:|---:|---:|---:|---:|---:|
| train | 400 | 385 / 15 | 201 | 13 | 204 | 199 |
| dev | 200 | 197 / 3 | 100 | 3 | 102 | 100 |
| test | 200 | 199 / 1 | 100 | 1 | 100 | 100 |

本次已查看 test 元数据，不能再称 test 元数据完全未触及；test 音视频和模型评分尚未读取或运行。先前官方文档提及的 s6/s29、s25/s26 提示重复组未同时纳入本八人集合。本报告没有重新读取未选中说话者记录去验证这些全库关系；对选中八位的实际两两交集另作了完整检查。

## 5. 全部 19 条 WRONG，保持原件

以下行号为对应说话者 JSON 数组的零基下标；B/I/S 分别是原始 BLOCK/INDEX/SUBINDEX。所有这些行的 STATUS 仍为 `WRONG`。

| speaker | row0 | B/I/S | COND | UTTERANCE 原值 | TRANSCRIPTION 原值 |
|---|---:|---|---|---|---|
| s3 | 40 | 1/5/1 | l | srwjza | sgbx4p |
| s3 | 41 | 1/5/2 | l | lrwl8a | lriy4a |
| s3 | 42 | 1/5/3 | l | lwia1n | bbam2p |
| s3 | 43 | 1/5/4 | l | lwwu7p | bbif8a |
| s3 | 44 | 1/5/5 | l | swwp8s | brag2n |
| s3 | 45 | 1/5/6 | l | lgia9a | pwbk7a |
| s3 | 46 | 1/5/7 | l | pridzs | swip9a |
| s3 | 47 | 1/5/8 | l | sgbx4p | bgad2s |
| s3 | 48 | 1/5/9 | l | bwbc3n | lwia1n |
| s3 | 49 | 1/5/10 | l | bwwb8n | prwg3s |
| s6 | 16 | 1/2/7 | p | lwiz4s | #lwi(zee)4s |
| s6 | 18 | 1/2/9 | p | pgbz3p | #pgb(zee)3p |
| s6 | 23 | 1/3/4 | l | pgbz3p | #pgb(zee)3p |
| s6 | 30 | 1/4/1 | l | lwiz4s | #lwi(zee)4s |
| s7 | 79 | 2/8/10 | p | pbiczs | pbiczn |
| s4 | 66 | 2/7/7 | l | lbbh2a | lbbh2a |
| s8 | 52 | 2/6/3 | l | pwix5s | pwwx5s |
| s8 | 72 | 2/8/3 | p | lrwizp | lrbizp |
| s5 | 20 | 1/3/1 | p | pbae8p | pbae8p |

s3 十条错误集中在实际 index5，但本次不按位置重新排列或替换提示。s4/s5 两行的提示与转录字节相同也不能把 STATUS 改成 CORRECT。若未来任务需要实际说出内容的监督标签，必须独立冻结注释解释和纳入/排除规则，保留上述原始字段与身份；当前未实施清洗或排除。

## 6. 唯一性、提示配对与同次 utterance 的区别

本八位 800 条记录在以下键上均恰有 800 个唯一值，额外重复数为 0：`(SPKR,BLOCK,INDEX,SUBINDEX)`、`(SPKR,INDEX,SUBINDEX)`、`(SPKR,COND,UTTERANCE)`。完整原始行重复数也是 0。第二种键的观察性唯一不能授权后续删去 BLOCK；第三种键的唯一也不是媒体文件实际存在或同钟同步证明。

原始 take 记录应保留完整键、COND、源成员 SHA-256 和行下标。以后 audio/front-video/derived-frame 应连接到同一 take 的身份；静态帧来自视频，不增加独立样本。`(SPKR,UTTERANCE)` 仅用于同提示的两个条件录制之间的配对，不能将 p 和 l 的不同录制当作同一时间轴上的互补模态。

401 个提示键中，399 个恰有 p/l 各一条。382 对两条均为 CORRECT，17 对至少一条非 CORRECT。原始 TRANSCRIPTION 完全相同的对共 384：382 对是两个 `-`，另外两对是 s6 重复的同一特殊注释；此计数不能代替实际口述内容一致性。

两个单独记录均在 s6，且两条均标 CORRECT：

| 提示原串 | COND | row0 | B/I/S | TRANSCRIPTION |
|---|---|---:|---|---|
| pbak2p | l | 94 | 2/10/5 | - |
| pbwk2p | p | 46 | 1/5/7 | - |

二者字母不同，本审计不合并、不拼写修正、不判哪一个为原意，不把 399 对称为 400 对。`PAIR_INDEX_V1.json` 保存全部 401 组和每一条来源，可在后续明确的新协议中定义严格配对子集；当前 800 条原始记录全部保留。

## 7. 跨 split 精确字符串交集

比较不改变大小写、不删字符、不扩展词、不以 TRANSCRIPTION 覆盖 UTTERANCE。分别检查 U=全部原始 UTTERANCE、T=全部原始 TRANSCRIPTION、T*=T 中不等于字面量 `-` 的串，以及 A=U∪T*。

| split 对 | U∩U | T∩T | T*∩T* | A∩A | 双向 U∩T* |
|---|---|---|---|---|---|
| train / dev | 空 | 仅 `-` | 空 | 空 | 两向均空 |
| train / test | 空 | 仅 `-` | 空 | 空 | 两向均空 |
| dev / test | 空 | 仅 `-` | 空 | 空 | 两向均空 |

另外，选中八位的全部 28 个说话者对，其 A 集合交集也全部为空。三组共有的 `-` 是实际占位字面量，不能当作同一句口述文本泄漏。此检查只能证明当前标注字符串在给定比较规则下不重复，不证明自然总体 IID、语义独立、音频不重复或真实条件核标定。模型或任务改变后，也不能将这些描述性计数直接当作新的统计保证。

## 8. 下一接入点及仍未知项

元数据提供可保持的完整 take 身份、条件、提示和原转录注释；未提供本批音频/front-video 文件名的实际解析表、alignment 起点/单位、媒体时间戳、同步误差或每条素材缺失状态。所有这些项在机器报告中为 null/未核，不能根据论文总体录制方法猜填。

后续最小接入应先以实际媒体索引验证完整 take 键到 audio/front 的唯一连接，保持 p/l 同一 speaker/prompt 在同 split，再验证 alignment 与实际 clip 的时钟及单位。annotation `#…(zee)…` 的解释、CORRECT 的 `-` 如何取目标、WRONG 同提示串等情况必须保留可追溯决策。未完成这些门前，本包是可复核元数据输入，尚非可执行的联合生成训练集。

给 encoder 的输入边界需由新任务明确；目标 utterance 代码、TRANSCRIPTION、STATUS、包含目标代码的文件名不能未经声明混入输入。联合 text/audio/frame/video 返回必须来自同一真实 take；跨条件提示配对不能替代同 take 同步。任何后续联合 NDU 评价应同时报告完整联合任务和每个必需模态的冻结 baseline，尤其 silence，防止其他模态收益遮盖语音退化。本次不变更旧四臂语音输给 silence、NDU 相对 mean 不利等既有结果，也没有作新的质量比较。

## 9. 交付物与可复核性

本报告与下列文件一起冻结：

- `audit_metadata.py`：实际运行的纯 stdlib 审计器，固定输入 SHA 和八人 split。
- `INPUT_SOURCE_FREEZE_V1.json`：canonical 审计之前的源/输入绑定，原样保留。
- `INSPECTION_HISTORY_V1.json`：前置元数据查看及错误文件名假设，不覆盖历史。
- `results/SOURCE_IDENTITIES_V1.json`：55 目录项及八个成员的完整 CRC/SHA/大小。
- `results/METADATA_STATISTICS_V1.json`：全部八字段全体、逐 speaker、逐 split 字面频数和所有交集。
- `results/PAIR_INDEX_V1.json`：全部 401 提示组的真实行位置/键/条件/标注，不造媒体映射。
- `results/AUDIT_RUN_RECEIPT_V1.json`：一次 canonical 元数据审计的状态、预算和输出身份。
- `COMPACT_READOUT_V1.json`：机器可读紧凑事实及明确 unknown。
- `FINAL_IDENTITY_V1.json`、`MANIFEST_V1.json`：最后字节核对和交付索引。

完整字段分布和配对表在 JSON 中，无须重新读取媒体。源码作者完成了输入/统计核验；状态是待独立 peer 的实际元数据审计结果，不冒称已经独立审阅通过。原 ZIP 保持私有获取位置与 Library 原件，发布只使用经审核的元数据统计、审计源码和身份，不复制音视频或旧 M0 不可读原件。

