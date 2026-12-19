# Q3 的 124 份实际原件：完整只读收件与数据核验

本次只读取 desktop 的固定 originals_124.zip.xz，version 2050:56816897:5067224:1797705155949717828:1797705155949717828。78/78 个正常 binary_read 分块逐一核 path/version/size/offset/next/eof/长度/SHA；本轮 native 读取错误为零。没有启动、取消、重跑任何 H 进程、模型或归档器。

完整 XZ 为 5,067,224 B，SHA256 7bbe3158d7ef2ed9173c2d025a266be1a08fd312c6d6b8de736401661dcd4623；独立本地 Python 与 JavaScript 全字节计算一致。正常 Git create_blob 已实际返回 e8b3b606563e45d1c9df7b1927dc58323a26dc62。没有调用不支持的二进制 fetch_blob，也不宣称额外完整二进制读回。原 job 1a28f938cc4-774e-95e1 的原始 XZ receipt a718a7f0e271a650473f48821dbfc2189c3fd545 独立保留。

64 MiB LZMA 内存界内只解一个完整流，eof 为真、无尾随数据。解得原 STORED ZIP 28,672,408 B，SHA256 2a06e048ebf102e8e2687eff79dee5c80e7cab041aff2fa475ff2b02b4c9f4ac，computed Git f63d9daceada5e3a284a88139eefe687ab68aa54（这里不称它另已上传）。124 个唯一相对路径全部 CRC/长度/完整 SHA 核对，展开原字合计 28,652,308 B；未执行任何归档中的源码。

## 两层 manifest 与媒体原字

外层 ARTIFACT_MANIFEST.json 的 123 项加自身恰好覆盖全部 124 件；child 的 118 项加自身为 119 件，另 5 件为父级原件。所有记录的完整长度/SHA 与收到的原字一致，实际输出落在原 96 MiB cap 内。

新 candidate_train 和 retained_eval 各 8 棵树，合 16 个 payload bundle、1,216 个片段、14,545,621 B 真实媒体原字。每树 76 个 offset 连续无洞或尾字节，每段完整 SHA 与同一 tree payload 元数据一致，text/image/audio/video 各 19 段；73 个 leaf 的四模态 payload 索引顺序、同 packet 的 target SHA、video 与请求 mask 映射均核对。这里的验证是原字及声明字段一致性，不是再执行 codec、质量评分、actor 或严格区间核。

ZIP 还保存 24 份旧树记录：16 份 baseline_train/baseline_eval，加 8 份 seed_train。它们声明的旧 bundle 路径指向先前 Q1 原件，全部不在这份 Q3 ZIP 内。本次对这些项只接收并核对 tree 元数据，不冒称新收了它们的媒体；完整索引逐项列出 external_metadata_only。H2 后续选择的四 cohort 共 32 棵树与本归档全部 40 份 tree JSON 是不同计数口径。

## 检查点及实际回执边界

accepted checkpoint 是完整 ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2；seed 与 proposed 两份 3,308,492 B 原字完全相同，SHA 为 95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2。三份 layout 的完整 checkpoint SHA 各自正确，三份 policy 区域均为同一 460 B，SHA dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d。

原 parent receipt passed=true；child phase exit 0、complete/group_absent=true、timeout=false、automatic_retries=0；原 child stderr 446 B 和空 stdout 完整保留。原 decision 为 COMMIT，retained functional identity 为 6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664，包含 text-initial-memory 路由身份，不能仅凭相同 checkpoint SHA 把它等同于旧 current-h 路由。源码声明的同文/损坏 caption 条件及未建立总体质量或生产部署能力的边界不变。

独立 saved-data 核共有 6,960 项通过；完整传输检查另列。没有复算 exp/log、区间、模型或资源测量，也没有重新赋予 provenance/owner 权限。

## 原始读取与 reader 负记录

6 份 normal-read 分组逐一保留 78 个原工具返回结构及其原生 text 字符串。file_info、固定 handoff、原 XZ receipt 和错误账另存。两次我方 reader 负记录保留：首次 metadata 输出表达式 ReferenceError（首块已验证保存，未重读 H）；整体 base64 helper 的 RegExp 栈溢出（发生在 Git 请求之前），改为逐字符迭代解码后全 SHA/Git 再核。二者不修改任何科学源或原件，没有隐去原失败。

本地原 ZIP：/tmp/hepta_ndu_20261217/q3_encoder_memory_originals_124.received.zip
本地原件目录：/tmp/hepta_ndu_20261217/q3_encoder_memory_originals_124
