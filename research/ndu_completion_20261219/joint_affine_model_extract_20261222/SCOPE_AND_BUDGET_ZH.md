# 固定十 part → 唯一 fit11 affine 成员恢复

本包只恢复原字节。它不解析模型 JSON、不导入 joint 模型、不训练、不中途改参数，也不生成 NumPy/Rust golden。实际运行由 Root 单次派发。

## 原始来源与既有实现

原正常 ref 为 `8977e83d89fc0b2e7e74c2ed6f025adb096f5dfc`。Git 目录实际返回十个固定 part 及其 download_url；三个原索引已全文读取，内容和彼此 SHA 连接一致。

- `JOINT_TRAINING_PARTS.json`：blob `ed6ee2ac4268104aab3b86fb9d83d1c00de427dd`。
- `JOINT_TRAINING_ARCHIVE.json`：blob `d7ab03cebc57c4b5d3bfcda4efd45454e91c39c9`。
- `JOINT_MODEL_FREEZE.json`：blob `a79808b7954ea1ffc6c93d5706679413c51b167a`。

已有恢复代码为 ref `8f38e21f94aad4998029ab62bdd93347d897daac` 下
`research/wsp_allowed_information_robust_endpoint_20261221_0b80/recover_training_evidence.py`，
blob `3923a0c84f3a679b4c3e962e766768435a2479cc`，4,870 B，
SHA256 `edc6a70e61e2c7d6a141b874cdb3a9411d05115bca425921e50c2881cd150aab`。
该代码实际合同是 Git-blob 校验、顺序拼接、整归档 SHA、全部普通成员 SHA；它保留 fit53 calibration/renewal 成员，不保留本次 fit11 affine。新入口复用这条原始字节验证关系，并限制目的路径、资源和失败行为。它没有调用或复跑旧校准分析。

原 freeze 的 `admissions["11"].models.affine_markov.model.path` 是
`/workspace/scratch/9d953b0104b2/joint-formal_attempt2/fit_11/model_affine_markov/model.json`。
这是历史执行器位置，不能推定属于 ROG。本任务未访问该宿主路径。固定 Git 目录及两次精确路径/SHA 搜索中没有取得独立模型 blob；这不是全仓不存在证明。十 part 的真实 HTTP 可达性亦尚未执行验证，认证/网络失败必须原样留下。

## 唯一数据操作

十 part 按原表顺序各最多一次 GET，状态必须 200、最终 URL 原样、内容编码 identity；已给 Content-Length 时须等于原字节数。拒绝所有重定向，HTTPError 保留 fp 并由 finally 关闭。空 ProxyHandler，不读取凭据、令牌或个人 Git 配置。无重试、无替代 ref/来源。

每个 part 验证原 Git blob SHA1（功能性身份校验）；顺序拼接为
14,316,376 B / SHA256 `87173e7699117f9870393832f428b9f3e0046efe7f92035be7b37f5348ad9124`。
仅整归档校验通过后才解压。原清单 3,550 普通成员、33,750,980 B 全部逐项 SHA 校验，
目录仅允许由原文件路径导出的 461 个前缀。重复/未知/非普通成员、长度和 SHA 不同均拒绝。
gzip 流读到 EOF，校验 CRC/ISIZE；tar 不执行 extractall，不写其他成员。

唯一写出的模型为 `fit_11/model_affine_markov/model.json`，
413,193 B / SHA256 `18945a192089b98a85570fe0e1337458d73ebc1754684bc3e9b1ea09fd7c245d`。
目的路径正是已冻结 affine producer 的 inputs 路径；仅在所有成员及压缩流核验完成后 create-only 写入并完整同 fd 读回。原 exporter、模型与 fixture 源均不修改。

## 源与文件边界

Root 原生创建固定 `model_extract_source_v1` 的六件 758203 B：五 payload 加 SOURCE_MANIFEST。
三个历史 JSON 按原 blob 原字节放入；没有新增模型依赖。AUTH 位于固定父根，必须由 Root 填 approved 并通过 argv 给其完整 SHA。

入口完整读取五 payload、SOURCE_MANIFEST、AUTH 和固定 Python，前后校验 SHA 与稳定元数据。既有 `model_extract_run_v1` 或 `inputs` 任一存在即在 GET 前拒绝。此明确前置避免覆盖或混合既有模型输入。目录/文件以固定名称 create-only，普通父目录及 O_NOFOLLOW 检查保留。它不是 OS 级隔离，也不把两次 stat 说成可抗同 UID 并发 namespace 修改的原子协议。

正常输出为原 tar.gz、RESULT、MANIFEST 和唯一模型；可选 FINALIZATION_FAILED。部分归档、目录、模型与错误文件均不自动清理，不自动重放。first_error 与 source-after/close/finalization 次错分列。晚期回读/关闭失败即退出非零；已写 RESULT 的 passed 字段不能覆盖 H 非零或 FINALIZATION_FAILED。资源耗尽或过早失败可能使最终记录写入/回读无法完成，原 stdout/H 与实际残留继续保留，不能预填 durable。

## 上限与可审计费用

- H 300 s；工作 240 s、收尾 280 s；128 MiB、CPU 100。耗时尚无本次测量。
- GET 至多 10；每次 open/socket timeout 至多 20 s，另有同进程绝对 alarm 与外 H。
- 网络 body 调用 1,024、请求预算 32 MiB、实际返回最多 14,316,386 B（含 EOF 哨兵）。
  正常完整短尾 read 模式为 229 次 body read，14,316,396 B 请求预约与 14,316,376 B 返回。
  这些是应用 body 口径，不是 TLS/header 总 wire 字节。
- 本程序显式业务文件 opens 64、read calls 8,192、请求字节 64 MiB。正常为 20 个文件 opens；
  一次晚期失败最多第 21 个。目录 fsync 独立最多 16，正常 8。
- 解压路径对压缩文件另限 512 read / 16 MiB 请求，仍计入全局本地账。
  解码流另限 32,768 read / 64 MiB 请求与返回；tar 成员数最多 4,096、名字最多 256 UTF8 B。
- 写调用最多 1,024、实际写总量 16 MiB。单 RESULT 256 KiB、MANIFEST 与晚期失败各 64 KiB。
  即使保留一条多余的 part 哨兵，归档/模型/两报告/晚期失败最大合计 15122795 B。
- 源首末（AUTH 按满 16 KiB）、整归档读回、解压压缩读、最坏部分归档再读、
  模型和所有报告读回的保守请求和为 62922999 B，小于 67,108,864 B。
  正常普通文件无短读时适用该静态分项界；异常短读仍受逐次全局 64 MiB 与 calls 门，不能无限额外预约。

上述文件计量覆盖代码显式调用的业务/source/AUTH/解释器文件，不包含 Python 启动、stdlib 装载或 TLS 默认 CA 的隐式文件读取；本包不宣称完整运行库闭包或系统调用级 IO 隔离。固定解释器 SHA 与 H 的时间/内存上限保持独立。

所有显式 I/O 计费都在真实读前检查请求额度；真实返回与写入单列。归档网络写与读取、解压读是不同成本，不抵消。SHA/CRC/Tar 校验不是模型/训练计算。

## 接续与未闭合项

只有实际 H 0、完整 RESULT/MANIFEST、原档及唯一模型 SHA、源首末和关闭/最终化无错，经 Root 收验后，后续 affine NumPy14 请求才能消费该模型。本包不填任何成功槽，不改变已冻结 producer/Rust 测试包，也不把本次恢复等同于模型数值或 Rust 一致性通过。
