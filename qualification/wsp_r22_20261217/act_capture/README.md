# 原四态 ACT 事实捕获（2026-12-17）

一次固定协议的 CPU 隔离捕获成功，补全了原四个已使用训练态缺失的 pooled token、ACT 输入、第一层前后激活、双通道 logits 和对应完整 ACT 权重。未训练、未优化、未选样、未计算模型质量或 NDU 收益；不是新 holdout。

## 结果与身份

- 正式 job：`1a28317964a-774e-10df`，`succeeded / exit 0`，输出 durable、complete，未触发超时。
- 实际开始/完成 forward 均为 **4**，单行 batch、CPU 2 threads、interop 1、FP32、eval/no_grad。
- 四行原 pre-LayerNorm marker features、parent hidden/probabilities 及原 snapshot4 的 post-LN/logits/probabilities 全部 **F32 字节一致**。任何一项不一致都会拒绝整个新 NPZ，而不是放宽容差。
- 实际耗时 **15.194861553842202 s**；峰 RSS **2,791,178,240 B**。硬上限4 GiB/300 s，模型加载前实时可用内存至少4 GiB。
- 完整新私有 `act_snapshot_4.npz`：**747,600 B**，SHA-256 `5e33dafd52c752865bfbee8c49cf90da2f6d3f9a9e907a959dfe8f1d03e53ce3`。
- 原始 RESULT：**9,781 B**，SHA-256 `4b6cfbbe6d53cb444875c9d0d09e22315a16d45446a9d62e5b542bbc6bb5ee68`。
- `torch_cuda_initialized=false`。stderr 的 rocSHMEM/libnuma 非致命告警完整保留，不把 ROCm 版 Torch 的告警误称为 GPU 推理。

源码 SHA `fa6513323e9d2101f2cad5952280b2a6ce9e73e25d3abcfc08aad4c4ea17bba8`，LOCK SHA `b5752b7e4639c5ab6fd120f83a8085d4ada1b5f3bdfd9ca3a7f94b753b2cc141`。实际 -c 字节和 source-closure receipt 在程序内再次校验。所有生产源文件、完整 pretrained 参数、configured-parent factors 在捕获后仍保持身份一致；只写独立 create-only 研究输出。

## 捕获内容

私有 NPZ 含27个数组。公共 ACTUAL_RESULT 只列 shape/dtype/数组字节 SHA，不发布输入或权重数值。

| 信息 | 形状 |
|---|---|
| pooled_h | 4×768 |
| ACT 输入，含 PRICE confidence 四项 | 4×772 |
| ACT 第一层 pre-GELU / GELU hidden | 各4×256 |
| ACT 双通道 logits | 4×2 |
| ACT 第一层完整 weight / bias | 256×772 / 256 |
| ACT 最后一层 frozen base weight / bias | 2×256 / 2 |
| 原 PRICE pre-LN / post-LN / parent hidden | 各4×7×768 |
| configured-parent 全部六个 A/B factor 张量 | 原 mask 与 shape |
| scorer.1 基座前四行及 scorer.3 基座 | 原 F32 张量 |

父 adapter 本身只有 scorer pairs；按原 ResidentDecisionCell 的确定性构造补齐 ACT pair，其 B 为零。ACT 的语义为 frozen-parent answer correctness，ACT=0、ESCALATE=1，不能称 Call/Put 或 BUY/SELL。

## 实际调用与来源门

使用原 loader / ResidentDecisionCell / encode_rows，未修改模块源码、未做 AST 替换。观察 hooks 只 clone/detach 并返回 None，保持原 forward。原 `common.py` 显示：encoder + qtype embedding + typed head 的 `h[:,0]` 与 PRICE softmax 派生的 top1、gap、normalized entropy、k/255 拼接，再经过 ACT Linear772→256 / GELU / Linear256→2。

原 job 的32行顺序与原 feature manifest 全序一致；固定捕获其前四行，token 数为381、843、837、842。源码闭包校验通过120个原 Python pins，原42 archive pages 内1,344 raw prefixes共895,595,489 B，加4,182,041 B直接 prefixes；实际调用原来源验证器并核验完整 base/tokenizer。轻量校验没有 import Torch。来源失败历史（一次 unknown 后正式 future-launch fence、一次错误路径守卫退出）保留于 SOURCE_CLOSURE_LINEAGE；它们没有被抹成成功，也不计成模型运行。

## 范围

新数据足以研究“PRICE 概率怎样影响真实 ACT 输入”，不能由 PRICE argmax 不变推出 ACT 不变。它也不证明所有允许 LoRA factor gauges 的 FP32 稳定性；effective norm 约束不独自控制未合并 A/B 中间值。后续只可把实数 merged-operator 定理、固定缓存的数值诊断与实际 FP32 执行证据分别叙述。

没有新的 C/F/B 对比、October/SCAN/T6读取或交易收益声明。私有新 NPZ 及原模型输入仅保留于私有恢复目录，公共 Git 只收本目录的代码、哈希、协议、审查和聚合回执。
