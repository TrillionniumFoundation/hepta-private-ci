# v4：真实输出头适配器四臂实验

本目录训练冻结 Qwen3-0.6B 上的 rank-4 输出头适配器，不涉及 encoder 或全模态训练。源和协议存在不代表实验已经运行，也不构成全局 NDU 最优性结论。

## 已观察的执行状态

第一阶段原请求完成了 Colab T4 分配和绑定，提交时返回 `DISPATCH_LEDGER_INVALID`，状态为 `RECONCILIATION_REQUIRED`。没有收回合格训练轨迹或 checkpoint，实际执行与成本保留 unknown；这不是可评分的模型负结果。正式 provider observer 随后返回 `FIXED_RUNTIME_NOT_FOUND`，其安装源码含义为原 endpoint 匹配数不等于一，不能解释成已释放或从未执行。

两个启动未确认的 collector 已建立禁止原身份再次启动的 fence，但历史效果与当前 quiescence 未确认。因此没有换 key 重发模型或回收操作。第二阶段尚未物化或申请资源，384 次评估未启动。完整派生回执、原始 60 字节 provider stdout、逐文件身份与限制见 [RECOVERY_REPORT_ZH.md](runtime_train/recovery_20261220/RECOVERY_REPORT_ZH.md) 和 [RECOVERY_STATUS.json](runtime_train/recovery_20261220/RECOVERY_STATUS.json)，首次外部保留于 `406f0fc5`。

以下是训练前冻结的协议，预定次数与工程估计不作为完成观测。训练源和方案保持 `918a6b0d` 的原身份，评分源保持 `be70ed42` 的原身份。

## 两阶段协议

阶段一先做 8 步共享 conditional-NLL warmup；随后从同一 warm 参数分别继续 16 步 NLL、自归一化 NDU、无偏 M 梯度目标。三分支均新建相同 Adam，不继承 warm 动量，共 56 更新。两个 NDU 每步按相同的固定 schedule 访问 4 个均匀有放回 train context，各采两条独立轨迹，总共 256 条新 on-policy 训练轨迹。全部八条固定之前参数不变。另有 32 条 canonical teacher-forced 路径的冻结 backbone 特征只计算一次，缓存复用不计为新的 backbone 前向。

阶段二加载全部四份原 checkpoint：warm_frozen、conditional_nll、ndu_self_normalized、ndu_unbiased_m，对相同 96 个既有输入各生成一次，共 384 次。该 cohort 先前已被评分，本轮只作 development 比较。两阶段各自有 600 秒上限、独立分配和 setup 成本；预计各约 300–500 秒仅是工程估计，超时和未知成本原样保留，不缩臂、不挑 checkpoint、不隐式重跑。

## 实际策略与梯度

仅 lm_head.A/B 可训练，float32，rank4。A 用固定 CPU RNG 初始化为 N(0,.02²)，B 精确零；冻结 Qwen/base head 为 float16。Adam lr=.01、betas=(.9,.999)、eps=1e-8、无 weight decay，gradient clip norm=1。

训练与推理均 T=1，完整合法 FSA token 支撑，无 top-k/top-p。float64 log-softmax 包含所有合法候选；数值零概率会触发失败。实际接口是 pinned Transformers 4.51.3 [Qwen3Model](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/models/qwen3/modeling_qwen3.py) 增量 cache 前向，不使用 generate 配置继承。

抽样只读取 detached logits，但保留相同 logits 的 adapter 小图。八条路径固定后，从这些图计算包含所有 normalizer 与最终 EOS 的完整 logq，不对离散抽样选择求导，不用另一次 backbone 重放替代实际采样 logits。

令 n=8、rho=2、W_i=exp(-rho R_i)，R 仅为缺字准确率，系数均 detach：

- SN loss = sum[(W_i/sum W−1/8)/rho] logq_i，有限批比率估计有偏；独立 context 组数为 4，不能算成 8。
- M loss = sum[(W_i−mean W)/7] logq_i，无额外 /8、/rho 或随机分母。LOO baseline 给出原始无偏 grad E exp(-rho R) 估计；M 与 entropic CE 全局最优点相同，但梯度尺度和优化轨迹不同。

无偏性属于裁剪前 score 梯度，不属于 clipped Adam 更新。记录裁剪前后范数、clip 触发、参数变化、零梯度与 Adam 步数。全批常奖给精确零系数，不强迫更新；已有分支动量可能使后续零梯度步仍移动，二者分别记录。

NLL 是 canonical tokenizer 路径加 EOS151645 的完整负 logq 的 context 均值，不按 token 数归一化。多条 token 路径可能对应同 bytes，因此不称 byte-marginal exact NLL。

## 数据、绑定与冻结

训练只接收原 train 的 32 个 targets，源 SHA256 为 62e22283e57d30deadb896faefe2cfd47c086ddf36c9b08bacc941e38effea35。calibration/sealed targets 不入 actor。评估模板 TRAIN_LABELS 为空。

完整 tokenizer admission 每阶段重做。公共准备后、训练分支前后、评估每 32 输出及结束时检查完整 live binding；每输出仍做 FSA replay、真实普通 decode 与 terminal skip-special decode，逐 bytes 相等。源不修改 tokenizer 定义，只减少重复全量 backend 序列化。

EVENTS.jsonl 在每次 dispatch 前持久化意图，并逐 token 保留 raw IDs。全部输出、更新、checkpoint、身份、成本与失败保留。教师特征、采样前向、adapter backward、IO/归档的包含关系分列，子集不重复加总。极小随机 Qwen preflight 路径单独记账，不计入 public checkpoint 的 256/384 次。

训练前固定 train_task.py、eval_task.template.py、PLAN、数据与模块身份。阶段一完成后，四原 checkpoint 与 manifest 先公开到 runtime_train/originals/；materialize_evaluation.py 绑定其不可变 commit、bytes、SHA，生成最终 eval_task.py，再次外部固定才可运行，评估原件进入 runtime_eval/originals/。最终 eval 源物化发生在训练之后，不能冒称其事前存在。

本地检查包含 4组×2路径的 4096 点联合枚举、LOO 系数、常奖、梯度尺度与独立 safetensors parser。真实 Torch 与小随机 Qwen cache/score gate 在云端大权重前执行，以实际回执为准。现有 Torch 必须精确为 2.14.1+cu130 / CUDA13.0；不安装大包来绕过版本门。
