# 92 文件最终源码与原始验证记录

本目录保存 f607f1d8464fac190aa1aae909edffc96a949dfd 上冻结的 92 文件候选、原 TEST/FIX/FMT、只读源码捕获、压缩传输原件及 Root 完整接合审查。普通 Git 引用保护这些完整原件，所有分块均能逐字重组；未重跑旧入口。

## 实际结果与范围

- 原 TEST：884 个不同测试通过、2 个跳过；日志结束处重复输出不重复计数。
- TEST 后执行 FIX，再执行 FMT，之后仅只读捕获。FIX 的 3 条 E0603 自动建议已回退并原样保留。
- 成功的 FIX 语义改动只有 2 个等价改写，共 +4/-5；42 个文件受 FIX/FMT 影响。
- 最终 92 源文件共 1,008,622 字节；Root 905 项源码接合、完整原 gate 请求和状态、stdout/stderr、首末元数据、Git blob、双向差分均核对。
- 完整 SOURCE_CAPTURE.json 为 3,952,475 字节，SHA-256 为 877fe04671bed256a517388cb0c61ea0e9ec90b4aa2261761b45471cf5f8fc60。
- 原捕获压缩运输为一次独立只读操作。gzip 为 450,537 字节，SHA-256 为 80efbb9ea38ee10e83e08e6bf330b05e7634db0e0ed89a3139f3348ecf5065c1。Root 独立解压并核对原始字节与严格 UTF-8。
- 完整 tracked manifest 在远端校验，22103 条记录；本轮没有将完整 manifest 下载到 Root。此处不据此声称逐文件语义全审计。
- 后继 bc62 + QP 的 98 文件组合需要自身正常验证；不能把此处 884 个通过移植为后继结果。

## 精确恢复

MANIFEST.json 中每个 original 的 chunks 是有序列表。逐件解析对应 .archive.json，只取 content 字符串，按 index 连接，不插入换行或其他字节。将连接结果编码为 UTF-8 后核对 original 的 bytes 与 sha256；原始大整数文本没有重序列化。

capture_transport_original 的完整原件含 SOURCE_CAPTURE.json.gz.base64.txt 及所有原始 H/status/read 记录。从其成员取出该 base64 正文，去除成员末尾换行、解码为 gzip，先核对压缩字节 pin，再解压并核对上述 3,952,475 字节的 pin。解压结果同时包含所有最终源码、pre-gate 与 Git base 原件、两套完整差分、13 个固定输入和同版本双读取元数据，不另存重复的未压缩大副本。

ROOT_TRANSPORT_DECODE.json 记录 Root 独立解压身份与边界；ROOT_SOURCE_FREEZE_98_REVIEW.json 记录后继组合的源码接合结果，明确其 0 新执行状态。

## 原先结果的保留

本归档记录已发生的局部工程验证。它没有新增模型训练、GPU 全模态实验或 HIA native 运行；原测试包含既有 HCSN native-vs-Torch 回归，其结果范围仍以原日志为准。GitHub cargo-deny 的当前失败原因仍未获得完整日志，不在此目录宣称关闭。
