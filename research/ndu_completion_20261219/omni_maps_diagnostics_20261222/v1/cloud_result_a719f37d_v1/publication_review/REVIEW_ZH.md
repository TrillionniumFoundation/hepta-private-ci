# a719 完整归档发布前隐私范围核对

核对对象为原 ndu_full_evidence.tar.xz（3,782,192 B，SHA256 b7117d23a90c39e7498bfbb37542f97857faa623bd6fea0c4f7bfbef54220cc7）内全部 321 件 / 25,847,174 B；没有增删或改写原归档。

1. 对解包的全部 321 件先核原完整字节身份；320 件为严格 UTF-8，逐件扫描敏感字段、常见 bearer/private-key/Git-token 模式、URL userinfo 和 email 样式。
2. 37 个候选均已逐条人工分类：24 个为公开 tokenizer vocab 的词→整数 ID（如 password/session），1 个为 sys.modules.email 的标准库路径；10 行为 pip 官方包 metadata 的作者/维护者公开邮箱，1 行为 CPython 原版权邮箱，1 行为文档中的 @functools.cache 误匹配。
3. 本次未发现用户账户邮箱、provider session/nonce、登录 cookie、API/access token、密码、带凭据 URL 或私钥。原 PUBLICATION_RECEIPT.actual_ls_remote 仅保留真实 job/ref/退出/输出摘要，没有 launch_nonce。
4. 唯一非 UTF-8 文件为已冻结 SenseVoice BPE 原件 377,341 B / aa87f86064c3730d799ddf7af3c04659151102cba548bce325cf06ba4da4e6a8，逐字等于 INPUT_BINDINGS 的既有官方资产。未解码 BPE，也不把它列为本次用户生成数据。
5. 环境记录是限定的 Python/OS/内存/rlimit 和四个变量的存在性、长度、SHA；未保存整个 os.environ。归档含正常研究源码、公开 wheel 元数据、运行 UUID、本机路径、maps 地址与包文件身份；这些是诊断信息，未据此声称隐私形式证明。
6. 在上述明确核对范围内，没有发现需要从这 321 个原件排除的凭据或会话资料。建议完整原 archive 可交 root 发布；这不包含归档外的 ACTUAL_BYTE_REVIEWS.private.json、ACTUAL_PROJECTION.private.json 或本次扫描私有回包。

## 真实动作

纯字节扫描 H 1a2a5616e6d-d253-16d16：actual exit 0，190 B stdout / 0 B stderr，双 EOF，complete/durable/terminal-confirmed。没有模型、云操作或科学重算。CANDIDATES.private.json 57,252 B / d13b300941c1977fd77cb4df59cc90a0b8bfd3f80da257b70c21a884ed5be67a 保存逐候选和全部原件身份；它属于私有审阅材料，无需入公开科学包。

## 范围限制

这是完整文件集上的有限模式检查及全部命中人工复核，不是对任意编码秘密的不可存在证明。公开第三方版权/维护者邮箱保留原文，不能误写成用户账户泄露。后续公开投影如加入新 H 回包，仍须单独剔除 nonce/session/账号字段。
