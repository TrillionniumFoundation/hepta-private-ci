# B49 三个既有末点：完整模型身份独立复核

结论为 **PASS_IDENTITY_ONLY_NO_EVALUATION_ADMISSION**。三个 gzip 容器准确承载既有 baseline、direct 和 BP 的参数，非 network 上下文全部与原冻结模板一致；没有把本轮 B49 末点误标成历史 Q147 两臂。此审查仅闭合完整模型身份，不授权 Actor、价值 DP 或质量准入。

模型为 `joint-policy-v1 / renewal`，public_dimensions 为 43，head_dimensions 为 [85,48,4]。四个 F32 张量分别为 w1 [48,85]、b1 [48]、w2 [4,48]、b2 [4]，每模型 4,324 字。独立核验直接解析原 safetensors 头，并以整数位公式把每个 F32 字转换为其精确 F64 位模式，与三个现存 JSON 容器的数值位模式比较，共 12,972 字全部一致。没有运行作者程序、网络前向或重新构造模型文件。

baseline 的完整 canonical SHA 为 `4f12b9d122529035a9b25f568e0a18111eb4f66d32f158cef5b7525beff1fd74`，与原 INPUTS_FROZEN.zip 中 EXPOSED128_ARMS_PREPARED 的 matched_bp4_f32 项及历史输入 manifest 精确绑定。direct 与 BP 则绑定本轮 matched B49 保存末点；它们的 SHA 明确不同于该旧记录中 new_direct_f32/new_autograd_f32 两个 Q147 末点。

所有非 B 字节，包括 safetensors header、body、Q03 和其余 bias，逐字保持 baseline。三个容器的全部非 network 字段同时与原完整模板相等，canonical SHA 均为 `1a1feb47e0c83daf9bce1b451c3934702e7e87c84de5e351e15dcf3fb6cec5aa`。本审查没有读取世界或 law 的数值、重算 R4，亦没有重新评价此前已拒绝的保护质量。

运输身份修订合理且未改原件：原本地 binding 的 SHA 已被旧 alias 协议冻结；恰好一次历史 INPUTS_FROZEN.zip 路径文本替换后，得到声明的远端 binding SHA。首轮错误使用远端 SHA 导致模型解析前失败，其原 RESULT、源码与 CLAIM 均保留；第二轮使用独立 key。这里核验的是完整路径替换后的摘要关系，不冒称此次重新下载了远端原 binding。

作者 v1 CPU 0.082044501 秒、0 模型解析/转换；v2 CPU 0.485974015 秒，1 原模板 JSON 解析、3 safetensors 头、12,972 次 widening 和 3 容器保存。上述作者成本来自保全结果，本审查未独立测量作者父进程。

本独立脚本 CPU 0.235358248 秒，重新核 17 个普通文件及 4 个冻结 ZIP 成员；解析原模板和 3 个既有容器共 4 份完整模型 JSON、3 个 safetensors 头。准备阶段只读查看所用时间和 JSON 解析不包含在这一脚本计数中。新增 Actor、head、DP、solver、范数检查、候选及模型文件均为 0。脚本 CPU 不含解释器启动和最终回执 fsync。

结果文件 `execution_v1/INDEPENDENT_REVIEW.json`：3,156 B，SHA `c9b11e580563852532df6a3e675718deaec1aa942f084aa3d3d1a512ba7462b0`。源码、输入核验清单、CLAIM 与真实工具回执均在本目录。原 B49 两臂的质量拒绝保持；后续固定 177 世界的 Actor/DP 比较仍需要单独冻结与审查。
