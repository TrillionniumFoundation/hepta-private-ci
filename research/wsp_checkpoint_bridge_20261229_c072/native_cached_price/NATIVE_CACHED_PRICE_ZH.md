# 实际 PyTorch CPU 缓存 PRICE 验证

## 结论与范围

本轮补齐了既有 NumPy/F64-erf 试验与真实 PyTorch 算子之间的有限执行验证。两条原始基线与预先指定的四个候选均完成实际 CPU 重放，结果 JSON 为 `PASS_DECLARED_CPU_CACHE_VALIDATION`；四个候选全部通过原 parent 权重预算、保护条件和逆恢复身份校验。全部仍为 **1/32 命中**，没有出现新的分类修复。

“完整”只指 **已缓存的冻结 LayerNorm 输出之后的 PRICE 路径**：scorer.1 → exact GELU → scorer.3 → marker mask。未执行 encoder、LayerNorm 本身、ACT、交易轨迹或 NDU；缓存内没有补出 ACT 所需的 pooled 表示。这不是原 GPU 逐位重现，也不是所有可能 F32 参数编辑的可达性证明。

32 行均属于历史 TRAIN、measurement、calibration 和 selection 已暴露材料，没有新样本或独立 holdout。概率指标是未经生产校准的 raw PRICE，不能推导未见能力、真实交易收益或 NDU 改进。

## 预声明与输入身份

`PROTOCOL.declared.public.json` 在执行前固定 parent、child，以及原 24 臂中的四个文件：直接解 / normalized-SGD 平方目标 seed 0，各自保护开与关。没有重新拟合或根据结果挑 seed。脚本校验每个候选的原始 SHA，与原 24 臂结果中的唯一记录逐一匹配，并验证只有 child 的 `model.scorer.3.A` 字节可变化。

实际使用既有 PyTorch 2.13.0+rocm7.14.0，CPU 单线程、float32。从已 pin 的部署 `model.py` 只抽取 `RowLoRALinear` 类 AST 执行，避免导入 tokenizer / encoder / trainer；该类保持真实双分支 `F.linear` 和 `index_add` 运算。另只读核验已安装 `laya/common.py` 的固定 Git blob 及 scorer 顺序、GELU 和 mask 源码。使用原始每行 `[1,7,768]` 形状逐行运行，没有将 LoRA 分支偷换成合并权重前向。

冻结容差：h3 绝对误差 ≤ 5e−5，logit ≤ 2e−5，parent/child 的 32 个 argmax 必须全匹配；与旧结果的 CE/Brier 绝对差 ≤ 5e−5。有保护候选在相同四条按时间排序的已见行上，中心化 logit 漂移必须 ≤ 2e−6。容差是此次验证规则，不是全域浮点舍入误差证明。

## 质量结果

CE 与 multiclass Brier 使用实际 CPU float32 logits，再由 Torch float64 softmax / loss 计算。

| 配置 | Raw CE | Raw Brier | 命中 |
|---|---:|---:|---:|
| parent | 2.352705808323 | 0.983678772306 | 1/32 |
| child | 2.350429229212 | 0.982978880512 | 1/32 |
| 无保护，直接解 | 2.339325303287 | 0.979593781620 | 1/32 |
| 无保护，NSGD 平方 seed 0 | 2.339326301906 | 0.979594798082 | 1/32 |
| 有保护，直接解 | 2.350407110468 | 0.982967955944 | 1/32 |
| 有保护，NSGD 平方 seed 0 | 2.350408275146 | 0.982968958313 | 1/32 |

parent 与 child 的 h3 最大绝对差均为 2.67028808594e-05，logit 最大绝对差均为 7.39097595215e-06，各自 32/32 argmax 与原始捕获一致。四候选相对于旧 NumPy 结果的 CE/Brier 最大绝对差为 2.26683419147e-07。实际 Torch 算子保留了先前“概率略有改善、命中未修复”的结论，不能只拿较差的训练臂来宣称直接编辑优胜。

## 参数预算、保护和逆恢复

每层相对 L2 上限仍为 **0.005**，全局仍为 **0.0025**，都相对于原历史 parent，不重新以 child 为预算中心。按原捕获的 parent 合并 F32 权重和同一 parent 的 Torch CPU 重建权重分别检查，两个参考均通过。scorer.1 与 ACT 的固定权重消耗计入全局，并各自重新校验层界；ACT 这里只计算范数，没有前向评估。

| 候选 | head 相对 L2（原捕获 parent） | global 相对 L2 | 四行中心化 logit 最大漂移 |
|---|---:|---:|---:|
| 无保护，直接解 | 0.004999994567 | 0.000333385211 | 0.0216594083 |
| 无保护，NSGD 平方 seed 0 | 0.004999993029 | 0.000333385200 | 0.0216566154 |
| 有保护，直接解 | 0.004999995986 | 0.000333385220 | 3.06538174e-07 |
| 有保护，NSGD 平方 seed 0 | 0.004999994562 | 0.000333385211 | 1.70298985e-07 |

无保护候选的漂移只是诊断数值，不受保护门要求。有保护两项均小于预声明 2e−6；不声称绝对 logits 或 ACT 行为被保护。

四候选的 h3 与 CPU child 逐位相同。对每个实例，将原始 child A3 参数直接 copy 回内存后重新运行完整缓存 PRICE，h3 与 logits 均逐位恢复；同时以原始字节替换 A3 区段重建出的完整 adapter SHA 精确等于 child SHA。恢复没有使用浮点加减抵消。所有旧候选文件、原 adapter 和已发布材料均保持不变。

## 执行回执与成本

预检实际 cgroup 峰值 793,128,960 B。正式 job `1a2c4d9fd56-49c7-1c558` 的 authoritative 终态为 succeeded / exit 0 / durable，结果 JSON 的数值门也全部通过。正式 cgroup 峰值 867,074,048 B、进程 RSS 峰值 716,869,632 B，均在 1 GiB 限额内；OOM / OOM kill 为 0，cuda_initialized=false。

共执行 320 次逐行缓存 PRICE 前向（6 配置加 4 次恢复，各 32 行），另做 192 次原 h3 的 head-only 对照。含导入总 wall 1.909388 s、CPU 1.244676 s，重放/校验阶段 wall 0.201787 s。这是验证成本，不是新增训练或与旧优化器的计算匹配比较。

仅从完整 base 文件读取有界头部与 1,024 B 的 ACT 范数张量，没有加载 644 MB encoder 文件。stderr 保留既有 ROCm build 导入时的 rocSHMEM/libnuma 警告；实际任务运行于 CPU，没有初始化 GPU，也没有改服务。

## 可复核文件

- `native_cached_price.py`：原执行源码，SHA `63e959349ea243f4816dd03e7ccb27945f55b97aa191531a25a5d3af7d06381b`。
- `PROTOCOL.declared.public.json`：执行前协议，SHA `eec65634fc6bc990adc9665b59657fea9e3503e44328688d43bc13d9b7b3d758`。
- `RESULT.public.json`：原始公开结果，SHA `a14301db83cce150c6323f3914e4ce878fd3f4670e5b1ed54cd6fb77205bed66`，含全部输入摘要、六配置指标、四候选门及失败列表（均为空）。
- `EXECUTION.public.json`：authoritative job 终态、资源限额和原 stderr。
- `PREFLIGHT.public.json` / `PREFLIGHT_EXECUTION.public.json`：实际 Torch 环境与内存预检回执。

上述摘要不公开原始私有特征、模型权重或行情。此轮验证不会把旧 116 臂的数学域、保护范围或泛化边界扩张为部署许可。
