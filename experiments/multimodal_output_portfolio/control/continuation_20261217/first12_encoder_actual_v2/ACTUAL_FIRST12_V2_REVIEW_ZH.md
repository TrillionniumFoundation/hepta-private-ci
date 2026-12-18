# first12 V2 实际收件与数值范围复核

## 结论与实际身份

正常 H 已报告 job `1a28af3f5d1-774e-6582` 为 succeeded、exit 0、terminal publication confirmed；无自动重试、取消或超时。
同一次原件的 result、receipt、stdout 一致记录 **12 次前向完成，encoder_numerical_gate_passed=true**。
这12次由 text/image/audio/video 各 base、control、repeat 一次组成。生成、语义质量、portfolio policy 三项 accepted 原字段均为 false。
本复核只收取既有原件、逐字散列及 ZIP/JSON/F32 字节检查；没有重新运行 worker、冻结 receiver、模型、解码器、训练或随机过程。

实际 worker Git：`35303f378a57f62000c62908d72c9149f73e9104`，22872 B，SHA256 `3cc8bb3bfdd576e132996b9c21b2eb336628259cfeb3c8796178dceffe5aea6d`。
正常 process request：`5c4e0ffe06524c2ded6d9d98a4845190e8448c9a`；原 bound：`0a0f500644199f17d3ee6ebe8246e1d4eebd180e`。
ROOT 给出的本次 request digest 为 `4179a79b4aa49dc756ba3e58d586f2e09ab054571fbd18822741c1369ca60006`。本审正常只读该指定 job，未重新 start/retry。
bound 原字段仍为启动前 reviewed_not_yet_started；实际终态由另存 H 原文证明，未覆写旧 bound。

## 全部原件与来源检查

完整 encoder_bundle.zip：211272 B，SHA256 `dd872a5759bff4989e279e5ed537f09f3323d175596ce77f19b34bbd90ed9e3a`，Git `29ecf6db2b8c8c01e9f05fc378d555dab30cadc0`。
ZIP 共14个唯一普通成员、209940 B 解压总量；13项 artifact_manifest 加 manifest 自身。全部成员 CRC、大小、SHA256、Git blob 身份均已核。
完整原 forwards.jsonl 为26282 B，Git `12670fedbe5de0c70215654201f09d1d4b77808a`；向量原件 vectors.f32le 为73728 B，Git `f09058b564657e70f97597be93cbf33ed36e0fdf`。
每条记录对应连续6144 B，即两个768维 F32 向量；12个 offset/length/SHA 均与原二进制吻合。没有经 JSON 浮点重写该二进制。
每模态 base/repeat 的全部6144 B **逐字相等**；每模态 control 的媒体身份与模型输入记录均不同。保留原 tower_calls 和所有 tensor words/形状字段。
正常 H stdout 72 B、stderr 2166 B，完整串接到 EOF；终态 log_synced=true、log_truncated=false、output_complete/output_durable=true。stderr 为加载进度与两条 PyAV 弃用警告。
原 progress 的 numerical_gate=false 是最终比较前的进度快照；result 与 receipt 的最终值为 true，二者均原样保留。

本审完整回读运行后 worker、model API、runtime lock 三小原件，分别与35303、666e568、2e57ba5原身份一致。
结果中的15模型资产 before/after 身份逐项相同，并与 bound 的已完整接收 assembly 对象表逐项匹配。
这项独立比对覆盖原身份记录，不冒称本审重新读取了1.5 GB模型权重；实际 worker 原件记载其自身前后散列。
模型 revision 为 `f9972ac22e696a105c482202646979e33e4b5a1e`，参数744371488；原 loading_info 四列表全空。
实际 backend 为 CPU、Torch2.14.1+cpu、intra/inter threads各1、GPU operations=0、training_performed=false。

## 12条原始前向耗时

下列数值逐条来自原 forwards.jsonl。完整记录及未舍入数值另存 FORWARD_TIMING_EVIDENCE.json；本表不代表独立重测。

| index | 模态 | case | elapsed_seconds | hidden_shape |
|---:|---|---|---:|---|
| 0 | text | base | 0.24536514934152365 | 1×10×768 |
| 1 | image | base | 4.2497940650209785 | 1×68×768 |
| 2 | audio | base | 0.8050774806179106 | 1×29×768 |
| 3 | video | base | 19.666576005052775 | 1×266×768 |
| 4 | text | control | 0.2957012802362442 | 1×10×768 |
| 5 | image | control | 4.090212267823517 | 1×68×768 |
| 6 | audio | control | 0.7709304806776345 | 1×29×768 |
| 7 | video | control | 19.71155265532434 | 1×266×768 |
| 8 | video | repeat | 19.55250679096207 | 1×266×768 |
| 9 | audio | repeat | 0.720221342984587 | 1×29×768 |
| 10 | image | repeat | 4.068734060041606 | 1×68×768 |
| 11 | text | repeat | 0.16874143574386835 | 1×10×768 |

12个局部计时区间相加为74.34541301382706 s。
原 result 总 elapsed 为117.24950439995155 s，原 receipt 出版前 elapsed 为117.26629535295069 s；原 self CPU 为111.485997 s。
总 elapsed 减去12个区间为42.90409138612449 s，仅为其他阶段合计差值，包含环境/资产检查、processor/model加载及其他工作；**没有单独模型加载计时字段**，不能把该差值命名为 load time。
原 Linux maxrss 为5148684288 B。它是本进程 lifetime high-water 观测，不是本次某个 forward 独占分配、增量内存或全主机峰值。
正常请求为600 s / 12884901888 B MemoryMax / CPU100 / nice5；本收件未另采 cgroup 历史峰值或证明物理核预约。worker 的 RLIMIT 未擅改。

64次自然 E 的预算仍需独立准入。这里视频每次约19.55–19.71 s且 hidden length 266，图片约4.07–4.25 s且 length68；音频/文字更短。
自然媒体、实际processor输入长度、视频时间点、IO及完整64记录不同，不能把117秒乘64/12作为完成保证；当前证据也没有提供其最坏时间上界。

## 数值统计与不可外推范围

原 worker 报告 text/image/audio/video repeat_max_abs 全0，与本审的完整向量字节相等一致。
control L2 依次为0.1061425507068634、0.12834088504314423、0.41200315952301025、0.03282025828957558。
这些 L2/cosine 是保留的原 worker 统计，本审没有重新作浮点范数或相似度计算；原门没有额外 control-L2 最小阈值。
这里的合成媒体及数值可执行性不证明跨模态语义对齐、输入充分统计量、自然64 bank、decoder生成、梯度训练、控制收益或全局NDU最优。
既有first12 V1失败及其未知原始CPU/RSS/丢失primary traceback继续保留；本次成功不改写其失败事实。

## 接收过程与持久化

四段H binary_read使用同一完整version，连续覆盖0..211272，单段65536 B上限。ZIP尾段第一次SSH读失败、model API第一次SSH读失败的原响应均保留；同version后续读取成功。
这两次仅重复原件读取，没有重启科学进程。所有u64/version原字段留在完整 tool content.text 原文中，未通过JS Number重建。
原件读取器 `5fe70119ef17b13d07be82f8fd91f175b31922ba` 是纯data脚本；其实际一次执行 exit0，工具wall0.013294049 s；没有运行冻结receiver03240。
RECEPTION.json：`60fb2f37f86fff047385abcab21c9f2e99d575cf`；H原文包：`17d486970a16015ebfb959324f08b6e5fe876d04`。
逐文件Git身份与完整交付清单见同包 DELIVERY.json。所有此处新建仅为blob，未改tree/commit/ref。
