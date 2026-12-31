# B04 官方 alignment 元数据只读核对 V1

## 范围和固定输入

这是一轮获准的元数据下载与只读关联分析，不是旧 M0 计划的恢复或执行。原 17 GET、旧 RUN/key 和不可读历史均不动；不请求音频、前视/侧视视频、模型或训练。

官方 Zenodo record 3736465 的实际浏览器页面给出 alignment ZIP 为 2.5 MB，MD5 为 `0cd68f258d1dbf15f05c3681f8715bab`。仅点击该已观察的具体链接。实际下载 2,532,345 B、SHA256 `2205fa509c74c9d5d74ece299af7da530d76f651e38391d2b364a7417b0d6309`，低于授权 16 MiB，MD5 相符。下载入 Library；本地原字节另保留只读输入。浏览器网络内部请求数、重定向和响应头未暴露，均不造计数。

第二输入是已审原 JSON ZIP：64,938 B、SHA256 `1de3299baaa6a13d8bcd458a688c94f2288a0ecca8b5a6817a055b393f5a98a6`。固定 train=s2,s3,s6,s7；dev=s4,s8；test=s5,s10。全部 800 条行均保留，不因对齐缺失、WRONG、文件数量或未来效果换样。

## 本次执行边界

审计器仅用 Python stdlib。预先绑定两个原 ZIP 和自身源 SHA；执行前后重新核验。ZIP 不解包到文件系统。先读完整 central directory，再以已知 speaker 前缀读取选中 JSON，逐体完整 read 因而执行 CRC 检查，并计算 SHA256。未选中说话人的 alignment body 不读取，不声称全 5,361 文件正文 CRC 已复核。

固定上限：ZIP 16 MiB；10,000 entries；alignment 解压总量 16 MiB；单 alignment 8 KiB；单 metadata 64 KiB；8 个 metadata body；至多 1,000 个 alignment body；每条至多 128 segment；数字 token 至多 40 字符；单输出 4 MiB、输出合计 16 MiB、内部 60 秒。实际目录观察为 5,362 entries/5,361 JSON、解压 7,574,471 B、最大单文件 1,836 B；这只是准入依据，不提前写成逐体通过。

数字按原 JSON token 转精确有理数，仅用于元数据时间网格、相邻间隙和范围统计；不是 NDU 求根、滤波器、科学参考或模型调用。保留 token 字面量，不以二进制 float 消除或引入微小间隙。每个文件还记录原 SHA/CRC/顶层 key/全部原 phone 标签。

## 唯一匹配规则和未知项

只以原行的 `(SPKR, COND, UTTERANCE)` 构造 `lombardgrid/alignment/{SPKR}_{COND}_{UTTERANCE}.json`，核实际存在、顶层 key 与 basename 相同。完整 `(SPKR,BLOCK,INDEX,SUBINDEX)`、原行序号、STATUS、TRANSCRIPTION 均保留。不会把 SESSION 替换 BLOCK，亦不会将 l/r 网页笔误套入原 p/l。

对 WRONG 行，若原 TRANSCRIPTION 恰为六字符，仅列其同条件 basename 是否另有文件，标为诊断、不作为 fallback、不改原 target、不合并到其他 take。`#`、`(zee)`、`-` 和标记与 prompt 相同的 WRONG 行原样保留。

同说话人同 prompt 的 p/l 是两次条件录音，不是一次共同时间轨迹。仅统计两次是否各有 alignment；不能因此宣布视频/音频实际同步。derived frame 不产生独立样本。确切字符串 split 关系沿原审计，不称自然总体 IID。

时间单位、offset 对应整段 session 或切片原点、200 ms margin 的进入方式、与容器 PTS/音频采样点的映射，本次没有媒体核验。原论文的采集和对齐流程只作来源说明，不能填补每个文件的实际参数。JSON 没有相应字段时保持 null。该核对不把 Kaldi 自动对齐当手工真值。

## 保留和后继门

输出 central inventory、所有选中 alignment 字段与身份、800 行匹配/缺失、各 split/状态的统计、前后源身份和实际读数回执。错误写 FAILURE 并保留原 traceback；不重试下载，不替换原件。正式 manifest 在执行之后绑定全部完成文件，审计器内部回执明确其列出的输出范围不含自身。

此前一次 schema 勘查已读 1 个 alignment body；本次正式审计预算单列，不能声称整段会话只读取 788 次。Library metadata 附加不改变 ZIP 内容身份。

后续如需自动配对或训练，必须先解决实际音视频 member 到 take 的关系、时钟原点、非完整记录策略和标签访问边界。完整联合返回与各必需模态 baseline 均需报告；旧 silence 更优及 NDU 未优于 mean 的负结果不变。本报告不授权媒体采集或训练。
