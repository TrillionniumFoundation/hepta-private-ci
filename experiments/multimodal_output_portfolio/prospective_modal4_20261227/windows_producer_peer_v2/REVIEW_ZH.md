# 七视频 prospective pipeline V2 独立源码审阅

## 结论与范围

对 `ndu_modal4_prospective_pipeline_v2` 的冻结 25 成员逐字完成静读，未发现这一输入生产闭包中的确定源码阻断。绑定的 SOURCE_MANIFEST 是 `afc89ebf1ae501a0c40b4511f447f6c080801fa7907629ef1c0c566e2a632003`。审阅覆盖 7 个新 Python、12 个继承成员及全部合同、执行计划和来源元数据；16 个 Python 仅由独立脚本作 AST 解析，没有导入或调用候选。

这个结论允许根继续考虑源码物化、发布与逐阶段的实际绑定。它不表示七视频已经选窗、下载或编码成功，也不替代当前 B2 的实际验收、检查点导出、跨主机运输，以及独立 GPU/N7 producer 的源码与实际返回准入。本审阅没有读取任何 B2 新结果、CSV、媒体、target、F32 或模型；没有远端 START、科学重放或 Git 写入。

## 1. 检查点与执行顺序

`run_prospective_windows.main` 先核整个源清单、既有 codec Python 的完整身份及精确 root binding/publication，然后创建本阶段 owned output。在 select 的两份 CSV 读取、head 的第一请求、window 的 Range/codec 调用之前，均调用 `pp_admission.admit_export`。这条准入需要真实四份 normal 原文与完整两流、已成功的 exporter receipt、整 ZIP 的 SHA/逐成员 SHA/CRC/EOF、每个展开成员、原 MODEL_FREEZE 与 checkpoint NPZ 全字节；不是仅依据一个成功字段。

跨主机情形显式分开 ROG `original_root` 与 desktop `staged_root`，运输 receipt 绑定两主机、两根、原 ZIP、receipt 和四 normal 描述符。原 frozen checkpoint 内的 ROG 路径不重写；consumer 按相对原 root 的成员名定位本地同字节副本。检查点仅作完整性读取，不在本 producer 中重建数值 owner。

10 个 normal 模板对应 select、head、window 00–06、collect。独立核了固定入口、`-I/-B`、host、cwd、source SHA、输出根、唯一 key、ordinal、内外预算、单线程环境，以及所有未填实际输入/授权占位。原模板仍拒绝缺失的实际 export/transport/source-publication 身份。

## 2. 窗口、PTS 与四模态原字

`pp_selection.select` 沿两个旧 CSV 的完整 bytes/SHA 与列顺序读取，先固定七视频，再按原 action 的开始时间与 narration_id 取最早合法项。文本长度、时长及边界规则在源码中固定，没有质量、logit 或收益选择；某视频无合法项会失败，不补另一视频。它明确是 operator 私有准备，并不声称本次整个项目零 target/annotation 访问。

时间用 Fraction，窗口为 `(a+b−1)/2` 到其后一秒。新 profile 只把公共 split `ar_train/ar_val` 明确映射为原 CSV 的 `train/validation`；原 `fresh_private_window.private_windows` 的旧 16 行选择器没有被调用。原 `range_window_once.extract_retained`、`epic_media_windows` 与 `neural_media_codecs` 保持字节一致，复用实际 PTS/覆盖区间、32×32 RGB、音频线性插值与 ties-even PCM16、四帧 AVI 以及原掩码。没有把 duration×fps 或 0..1 伪作源时标。

每窗 2 次容器打开、4 target pack/decode 后接 4 observed pack/decode。`CodecRecorder` 的 `codec_decode_request_01..08` / `codec_decode_return_01..08`、四组 `original_target_pack_return_*` / `original_observed_pack_return_*` 以及最终 `complete_extract_return` 的名称和结构均与新 readback 相符。最终返回保持 tuple，内层 observed/targets 保持原 list；JSON trace 比较显式经过 canonical 投影，没有把 tuple/list 差异悄悄消掉。

`CODEC_AFTER` 的新写入结构与 `verify_window` 消费一致：`native.all_bound_to_original_or_explicit_three`。环境检查仍核原完整 venv 库存、固定四个实际模块、实际映射文件和已单独准入的三份系统库，未套用 GPU 或完整 39 包 encoder 环境的身份。

## 3. 网络与失败保存

head 对七个预定 URL 各一次 HEAD；禁止 redirect/body read，要求精确 URL、200、单一强 ETag、长度和类型。window 使用原 bounded Range 模块：64 个不同 1 MiB 块、65 次新 GET、每块最多 4 次、全局 6 次重连、60 秒 socket，只有已分类瞬态错误可续取；HTTP/身份/本地保全失败不放宽。新视频从 `seed=None` 开始，旧 P25 的固定 block 5354 续接入口没有被调用。

请求意图、真实头、字节段、异常前缀、virtual read/seek 与完整 typed 返回均沿原路径保存。新 `pp_io.preserve` 的返回也作严格成功检查；失败返回不会被吞成 exit 0。实际后续准入同时要求 normal 成功、完整流、PROCESS、SOURCE_AFTER、receipt、整档与展开成员身份。`RESULT.complete` 先返回但最终关闭/归档失败时，后续准入仍拒绝。

窗口阶段 1500 秒 work / 1680 秒 normal、2 GiB、CPU 1200/1260 与每窗 256 MiB 是已声明上界，未测成功保证。超时、空间不足、固定源不满足 PTS/codec 或 HTTP 条件都可以产生真实保留失败；不允许据此删行、换视频或自动更换 key 重播。其他三阶段按原 180/360、180/360、600/780 秒合同保留。

## 4. 七行 collect 与下游隔离

`pp_readback.collect` 要求 select、head、七个 window 全部真实成功，同一 source/model freeze/selection/HEAD identity。它逐窗读取完整 typed capture 图、八次 codec 原请求与返回、全部八份原载荷，并把保存的最终返回与实际 observed/target 文件、公共私有承诺绑定。它是 operator readback，会读取已保全的私有内容，但不重开媒体/CSV 源、不调用 codec、encoder、评分或 native。

只有 28 个 observed 文件复制到 collect 的公共目录。`OBSERVED_MANIFEST` 的 private 项只是 descriptor 的 bytes/SHA 承诺；GPU 专用 manifest 不传 descriptor 路径或正文。`observation_source_identity` 明确为四份有序 payload 身份集合的 digest，不冒充后续 `Memory.packet.identity`。

这个冻结闭包实际产生 0 个 F32 pair。28 对 raw/unit F32 的实际 GPU processor/model/hook/pool 全返回、模型和环境、normal 与源准入由独立 profile 完成。N7 还必须独立完成七行×四臂全部输出封口、typed/硬字节读回后再释放 target；本 collect 报告没有授予评估 target 释放权限。当前 `source/vendor_encoder` 的参考文件不在活动 25 成员 MF 中，本审阅没有将其记作已闭合 encoder 实现。

## 5. 统计含义与来源限制

固定 P17 四视频各权重 1/8，P37 三视频各 1/6；两个 participant 各为 1/2。七视频是两个聚类单位，不能当七个独立参与者。历史完整 annotation CSV 已读、全项目更早目标使用及 foundation 预训练重叠未知均在新合同中保留。

该前瞻性限于：本轮 checkpoint、四臂、费用和选择规则先冻，然后才产生新窗口与评价结果。它不能支持“标签从未见过”或人群 IID 泛化。Range 只证明已收片段的 URL/强 ETag/206 一致性，完整媒体 SHA 与 publisher MD5 仍未验证。准备/运输/encoder/离线枚举的实际开销另列，不能把规范 tariff 宣称为硬件实测单路径成本。

## 6. 独立检查与更正记录

独立脚本保存了 244 项源码、继承、delivery、模板及 call-order 检查。首份原报告有一项审阅器自身的字典形状误判：把环境投影的 `{host,path,bytes,sha256}` 与原准入的 `{path,bytes,sha256}` 直接比较，前者有额外、正确的 `host='desktop'`。源码没有这个错误；实际 runner 消费的是精确三字段原描述符。

该首报告和脚本保留不改。另存的更正报告核三字段完全相同且额外 host 是 desktop；最终组合结论为原 243 项通过，加该项正确形状核验和 host 核验，共 245 条成立。没有修改候选或运行其函数。本次 source-only 结论不把这些检查数当科学资格数量。

完整精确成员、SHA、模板范围、审阅器初始形状错误和最终结论分别见 `READ_LIST.json`、`IDENTITY_AND_TEMPLATE_CHECKS.json`、`REVIEWER_METADATA_CORRECTION.json`、`FINAL_IDENTITY_REVIEW.json`。静读覆盖不等于未生成实际来源的验收通过；实际 payload、HEAD、codec 环境时点及 GPU/N7 仍需后续正常作业原件。
