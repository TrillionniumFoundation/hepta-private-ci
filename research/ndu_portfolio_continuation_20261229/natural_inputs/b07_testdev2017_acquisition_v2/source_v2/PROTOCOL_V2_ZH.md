# B07 官方 Test-Dev 2017：固定 30×8 JPEG 获取协议 V2

状态：SOURCE_ONLY。本文和代码第一次冻结只授权审阅；实际 HTTP 与 ZIP 解压必须由 runtime 在 ROOT 对最终源码、调用和资源门通过后唯一执行。没有执行获取器，没有读取 JPEG、解码像素、导入 Torch、调用模型、原生 NDU、评分或训练。

## 1. 固定对象与证据

唯一网络对象为官方存储的
https://data.vision.ee.ethz.ch/csergi/share/davis/DAVIS-2017-test-dev-480p.zip 。

已保留的 metadata 给出 archive 长度 316,305,600 B、强 ETag \`"12da70c0-54ce418d3c6e8"\`、Last-Modified \`Tue, 11 Apr 2017 13:30:36 GMT\`、central-directory offset 316,064,095。它们是此前只读文本/目录获取的观察，本次仍须真实重新 HEAD 核验；不能用旧观察代替新 HTTP 返回。

候选逐字绑定八份已有元数据：完整 2,187 行 central-directory JSON、官方 test-dev.txt、原 metadata receipt、原 README、SOURCES.md、30 序列 attribution scope、SOURCES 文本补取 receipt，以及已冻结有限总体索引。所有原文件只读，并在实际开始、完成/普通失败时再核 SHA。SOURCE_PINS_V1.json 列精确路径、字节、摘要。

固定 30 名字、官方顺序、window_start=0、每 capture 权重 1/30 全部不变。每序列只允许帧 00000.jpg–00007.jpg；0–3 为 past，4–7 为 future。每个 capture 的第 9 个成员 00008.jpg 只提供此前目录中的 offset，实际不读取其 local header 或 payload。不得取其它窗口、其它序列、音频、网页媒体、SOURCES 外链或整个 ZIP。

## 2. 元数据布局及一次请求方案

对每个 capture，以第 0 帧 local-header offset 为 start，以第 8 帧 local-header offset 减 1 为 inclusive end。对完整 central directory 按 offset 排序后，本区间恰有指定的八个 JPEG local entry，没有目录项或其它成员。每个 entry 的 header/filename/extra/compressed payload 总跨度由下一 offset 唯一约束。

SOURCE_ONLY 元数据结构核验实际得到：

| 项目 | 冻结值 |
|---|---:|
| 独立 capture Range | 30 |
| 选定 JPEG | 240（past 120 / future 120） |
| Range 正文合计 | 35,219,964 B |
| 最大单个 Range 正文 | 2,135,898 B |
| 解压后 JPEG 文件合计 | 35,286,492 B |
| 最大单个 JPEG 文件 | 275,047 B |
| 最大 compressed JPEG payload | 274,772 B |
| 每个 local extra 长度 | 28 B |
| selected flags / method | 0 / 8 |

这仅是目录中的声明与 offset 算术，不是 JPEG payload 成功取回或 CRC 通过。RANGE_PLAN_V1.json 保存每个 capture 的 start/end、八成员完整目录行、角色、跨度、extra 长度以及未读取的第 9 帧边界名字。运行入口重新从已钉 central JSON 独立构造期望并逐项比较计划。

成功路径只有 1 次 HEAD 和 30 次 GET，顺序固定。失败立即停止，不更换样本、URL、Range 或预算，不自动重试，不把 200 整包响应当 206 部分响应接受。若以后需要恢复未取得帧，必须另立版本/调用并保留此次失败，不能继续写进当前不可复用目录。

## 3. HTTP 身份、计量及上限

HEAD 必须为 200，Content-Length 等于固定 archive 长度、ETag 和 Last-Modified 精确相同、Accept-Ranges 为 bytes。GET 带精确 Range 和 If-Match，必须为 206；Content-Range 必须精确等于 \`bytes start-end/316305600\`，Content-Length 必须等于该区间长度。同样核 ETag/Last-Modified。拒绝重复关键 header、Content-Encoding 非 identity、Transfer-Encoding、重定向及任何 URL 变化。TLS 使用系统验证，禁用环境代理与自动重定向；不带用户令牌或凭据。

每次 request 在发出前保存请求记录；收到 response 后保存 status 与有界 header 文本；读取正文按不超过 64 KiB 的块写独立 raw 文件。Content-Length 已核后仍要求实际读到精确正文长度。截断、额外正文、HTTP error 或超时均失败，已有字节与 fsync 记录保留。HTTP error/redirect body 不读取。无法从库异常取得的未返回网络字节不伪称已经保存。

冻结限制：

- 31 次逻辑 open 尝试，其中 GET 最多 30；零自动重试。
- 每 response 的应用读取正文加渲染 header 文本不超过 3 MiB；header 文本最多 16 KiB。
- 所有 response 的应用读取正文加渲染 header 文本不超过 48 MiB。
- 单个压缩成员不超过 512 KiB，解压后 JPEG 文件不超过 512 KiB。
- 输出全部文件长度总和不超过 80 MiB、regular files 最多 512、目录最多 128；单个 JSON/元数据副本不超过 1 MiB。
- 单次 socket timeout 最多 20 s，且不超过尚余内部预算。
- 单 CPU affinity；逐进程 RLIMIT_AS 为 256 MiB，RLIMIT_FSIZE 为 3 MiB；请求外层 H memory 256 MiB，但不把请求值或 AS 当实际 aggregate cgroup 证明。
- 获取/解压阶段内部 wall 300 s；独立 H 外层 600 s。没有子进程、并发下载或后台任务。

应用正文及渲染 header 字节不等于 TLS/TCP 实际 wire bytes；后者 unknown。header cap 是标准库解析后的应用/保存边界，不宣称在 socket 层把整个响应 header 的 wire 流量限制为 16 KiB。拒绝的过大 header 只保留长度与有界前缀。成功预算按目录总正文加 31×16 KiB 的保守 header 上界事先可容纳；实际必须以运行计数验证。

内部超时停止获取并进入已有证据的有界保留阶段，不允许再联网。普通异常保留原始 primary traceback，response close、fsync、写报告失败记录为 secondary；外层 600 s 仍是整个工作进程的最后界限。硬 kill 不保证未完成 fsync 的内存证据持久化。

## 4. 本地 ZIP 验证与无媒体解码

每个已成功 Range 先核自己写回的长度/SHA，再按冻结八成员顺序解析，不调用通用 \`extractall\`：

1. local signature 必须 0x04034b50，needed version 20、flags=0、method=8；拒绝 encryption、data descriptor、其它压缩方式。
2. local CRC、压缩/未压缩长度必须与已钉目录一致；ASCII 名字逐字等于预定 capture/frame 路径。
3. local filename/extra 长度和完整 entry 跨度必须等于目录边界推得的值；extra 恰 28 B，按有界 TLV 遍历，拒绝 ZIP64、重复 extra tag 和残缺字段。
4. 每个 raw-deflate 调用的最大输出为已声明未压缩长度加 1；要求输出长度精确、eof、无 unused_data/unconsumed_tail，CRC32 相等；不调用无界 flush。
5. 最后 cursor 必须精确消耗整个 Range，恰八个成员、无零长度目录或其它额外内容。

这产生原 JPEG **文件字节**，不解码像素，不改尺寸/颜色、不做 RGB32/灰度转换。CRC/ZIP 校验并不证明 JPEG 语义可解码或模型可用；后续准备器需要另行冻结并授权。本次不会建立任何 return、质量或 NDU 校准数值。

## 5. 私有布局与输入信息隔离

新根固定为：
\`/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs/b07-testdev2017-selected-jpegs-20261229-v2\`。

它必须不存在；原数据、旧 acquisition、旧模型/结果不动。目录 0700，文件 0600；所有写入为独占创建，不覆写、不在失败后复用同目录。

- \`past/<capture>/00000.jpg..00003.jpg\`：允许后继 past-only 准备器使用。
- \`future/<capture>/00004.jpg..00007.jpg\`：只能给隔离 terminal scorer。
- \`raw_transport/\`：包含完整八成员的压缩 Range，因包含 future，**禁止作为 policy 输入**。
- \`provenance/\`：原许可/目录/索引文本字节；\`http/\`、\`progress/\` 保存请求及每个完整 capture 的原件。
- \`PAST_MANIFEST.json\` 与 \`FUTURE_MANIFEST.json\` 各只列本角色的文件。两者均有 30 个 capture 行，保持 1/30 权重；缺帧为 incomplete，没有重加权、删除或填零。成员级完成不等于整体获取成功，后继入口须先核最终 ACQUISITION_RECEIPT 的成功/身份。
- 总 receipt 和 HTTP ledger 可列两侧 provenance，保持私有，不给在线 policy。

原 JPEG、raw Range、future、任何后续 Tensor 都不进入 Git。公开资料仅允许 source/protocol、身份/计数/安全状态投影；实际原始 HTTP/header 与完整私有输出由 runtime 留在原目录，不直接作为发布白名单。

## 6. 失败、完整性与解释边界

source/metadata/plan 开始核验失败时零网络，外层保留 stderr/stdout。进入新输出目录后，每个请求、已写成员、完成 capture、当前 stage/frame/计数均可追溯。普通失败尽可能写完整 fixed-denominator manifest 与最终失败 receipt；已经落盘的截断 Range 不改名冒充成功，部分 JPEG 也不代表完整 capture。

最终 source/metadata/plan 再核；有输入变化、写入失败、CPU/AS 不符合、HTTP/ZIP/CRC 门失败都不得标 passed。receipt 的 \`storage_before_this_receipt\` 明确不包含它自己的字节，终端 stdout 的 \`storage_after_receipt\` 才含最终 receipt；运行代理后续对所有实际文件独立统计，不能用自引用数字伪造完整总量。

只对已返回的字节、真实完成的 fsync、可观察的计数作保证；无总网络 wire 证明、无 arbitrary hard-kill 完整恢复、无恣意失败残件都能落满的保证。达到 cap 时保留已完成文件，后续拒绝，不删证据腾空间。

30 新名字与旧 50 名字无交集只支持名字范围差异，不证明自然总体 IID、真实条件律已标定或独立确认。它们仍构成预先定义、均匀加权的**有限基准**。保持已发表旧 21-cell law、128-support 限制、旧 4 请求、旧负质量和净值结果不变。

当前 image 任务继续是已知 frame3 重建，video 目标仍未来 frame4–7；copy 的优势有任务定义原因。本次原图获取不能称已测未知图像生成、全模态共同语义或自然总体 calibration。以后 future-image frame4 是新 task/model/profile，不能在本协议内暗换。

## 7. 许可与归属原文保留

此前已读 README 的 Credits 写 CC BY 4.0，Terms of Use 明确写 CC BY-NC 4.0 并要求逐项 SOURCES.md。补取的 SOURCES.md 不列这 30 个新名字；per-sequence attribution/license 保持 unknown，不写“全部图像 CC BY 4.0”，也不自行解决冲突。原文完整复制到私有 provenance，使用固定官方研究数据私有有界获取的既有授权；不跟随外链，不另加临时审批，不发布原图。

## 8. 执行与版本门

本版本给完整可执行脚本、固定 Range plan、source freeze 和精确 invocation；目前只有 AST/hash 和 central-directory 结构计算。源码写入器不导入任何候选模块、不执行获取或解压。ROOT 审 entry/合同/协议，独立 peer 审 HTTP/ZIP/存储边界后，runtime 才能以冻结 invocation 单次启动。

正常成功必须观察 31 次 HTTP open / 30 GET、30 完整 capture / 240 JPEG、31 个 response 的身份门、全部 CRC、固定输入前后相同和最终资源/容量门。任何实际值只在真正运行后生成；SOURCE_ONLY 字段是历史标签，不在复现时改写旧冻结源或伪造成功。

## 9. V2 最小修订和最终接受条件

V1 全部源码、计划和静态独审原件保留在原 `b07_testdev2017_acquisition_source_v1`。本版本使用新 `b07_testdev2017_acquisition_source_v2`、`SOURCE_FREEZE_V2.json`、`ACQUISITION_INVOCATION_V2.json` 与独立唯一 key `ndu-b07-testdev2017-jpeg-acquire-20261229-v2`；只准备源码，不因此发起网络。source-freeze 的 JSON 格式仍为原 v1 schema；文件版本与内容摘要更新。保留的 `WRITE_AND_FREEZE_V1.py` 是 V1 作者流程的原始历史源码，V2 获取入口不会调用它。

唯一 HTTP 行为修订是 R1：若 `response.read` 抛出带 partial 的 `IncompleteRead`，保存 partial 又失败，将保存异常加入现有 secondary 列表，并保留、重抛最初的 `IncompleteRead` 及其原 traceback。已返回 partial 字节仍先进入应用 body 计数，实际已写部分保留且不退计量。无新请求、重试、URL、Range、解压逻辑或预算变化；全部八份原元数据、RANGE_PLAN_V1.json、冻结 31 次请求及 240 成员范围逐字保留。

接受真实获取必须同时满足：H authoritative succeeded/exit0；最终 terminal passed 为 true 且 receipt 身份吻合；receipt passed 及全部成员门成立；独立枚举实际私有目录确认 bytes/files/directories 与终端记录一致且在原上限内。receipt 在最后保留完成前写入，不能单独作为成功依据。任何后续 stdout、fsync、保留或外层失败都保留失败，不因较早 receipt 为 true 而改称成功。
