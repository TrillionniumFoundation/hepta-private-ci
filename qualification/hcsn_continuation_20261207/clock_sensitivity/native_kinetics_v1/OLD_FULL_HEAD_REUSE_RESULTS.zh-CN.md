# 旧 full-head 条件身份审计：8 个身份链成立，尚未记缓存命中

原请求 `ca1a-native-kinetics-original-readout-reuse-inspection-v1-20261208`
在 ROG 的唯一 job `1a2571d4151-e37d-1dc13` 终态 succeeded / 0，stdout 3832 字节、stderr 0，
原返回完整且 durable。请求摘要 `2995552a155191c686745b489928e847fdc8c8522ba865e3867a7a5c8efecda0`。
源码 commit `8e0f2901da050dee1f8f6242c6f82049a2852441`。所有原请求/启动/状态/读取全文保留于 `reuse_inspection_v1`。

## 已读原件与真实边界

只读原 structural 完整包、原 TRAIN、原 BASIS_HEADS 及其原 seal。stdlib zip/NPY-header 读取
固定 50 个数组的 dtype/shape/完整 raw SHA；没有 import NumPy、解码 FP64 数值、调用 teacher、
重新拟合或 forward。50 项包含 2 个旧 target、16 个 full-state feature 和 8 组头/尺度/旧预测。
旧 target 原 bytes 已读取并计算 SHA，不能说零标签 I/O。

原 8 个 H/linear base context 的 264 数组描述全部等于原 12-context 冷包对应子集，
原 metadata 全部相同，只增加 structural 坐标描述；78 份原 source pins、完整 runtime 以及
TRAIN INPUT_SEAL 的原 base ANCHOR/MANIFEST 均一致。完整 cold 包中的 4 个 tanh 身份已经在
上一独立只读阶段核实，仍保留三后端共同切点。

8 个历史 full provisional 头均为 994×226 增广设计，rank 226，原 λ=1e−4、mesh=10。
这与后续 26 维压缩头不同。完整原谱在旧 RESULTS，条件数约 796–1217；增广满秩不等于
未正则化设计满秩，也不证明泛化。每配置 256 个物理行、两 mesh 共 512 行不是独立样本数。

**actual_cache_hits=0**。执行期仍必须逐完整已封数组 decode/hash、重新计算同一 TRAIN RMS
并逐 bit 比较、以保存的 W/scale 重现原预测，确认同输出顺序、ridge、mesh 及旧 kernel 数据。
任一身份不符必须 HOLD，不能一边称缓存命中一边隐性重拟。新 sham 头使用旧 TRAIN 尺度；
κ 候选不得再拟头或更新尺度。旧 8 次原始拟合和所有上游成本保持在历史账内。

## 只读费用与完整原件

远端原文件读取 32,477,956 字节；50 个 NPY 成员 7,632,000 字节，其中 raw hash
7,625,600 字节，旧 target raw 16,384 字节。整个只读调用 wall 0.4034227571 s /
CPU 0.1013397290 s；本地 metadata 恢复另计 wall 0.0149283110 s / CPU 0.0149230430 s，
本地条件审计另计 wall 0.0226329250 s / CPU 0.0139115680 s。它们不是新增模型实验。

远端 metadata 包 23,816 字节，SHA `6ba83a0e205315f923809eca9ff9f10244f08686cf4ef9462b45c0b661263992`；
本地 15 成员、166,805 字节已逐原 INDEX byte/SHA 核对。NPZ 大原件留在 ROG，
没有宣称本地已完整下载。原 observability UNKNOWN 目录在此次读取前后仍不存在，
该旧执行及其成本仍 UNKNOWN，没有重发或抹零。
