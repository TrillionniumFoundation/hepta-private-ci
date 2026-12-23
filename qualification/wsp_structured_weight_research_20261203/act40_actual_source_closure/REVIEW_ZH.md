# ACT40：原实际运行的编码、父标签、NDU 收据与捕获入口审计

## 结论与审查范围

对实际 release `08082d837b9c3d27ed2dc8dd1c87250536880120abec26a9861f983e7c08e223` 的源码链，原 ACT 目标已经闭合：**预测冻结父模型原始 PRICE 答案的正确性，正确为 ACT 0，错误为 ESCALATE 1。** 历史闭合源的标签、独立 ACT 训练阶段、最终 future closeout 都遵守这一契约。它们没有把当前候选经过 PRICE 校准器后的答案正确性作为 ACT 标签。

原 40 行的编码合同也已在源码层闭合。恢复四个先前读取失败的实际文件，并取得另六个被它们引用且已在实际 job 固定的依赖文件；全部完整字节核对原 job SHA。上游 `laya.common` 的 Git blob 与实际 `integrity.CODE_BLOBS` 一致。这里没有导入这些模块、加载模型、重新编码、计算 logits、重新生成标签、训练或捕获隐藏值。原捕获提案、原失败读取记录及所有既有科学结果均不改。

**现有入口尚不能当作已获准的历史 ACT40 捕获入口。** 读到的正式 launch target 为 `train`、`predict`、`owner-predict`。前者会执行原训练；第二个绑定真实、未过期的 future slot；第三个是已登记且被选中的模型对新鲜输入提供只读建议。它们均没有历史 ACT40 激活导出合同。外部 `historical_training.resident_resource_guard` 的实际 wrapper/模块定位尚需明确；本次不把已读入口的局部结论扩大为整个系统绝无其他合法研究入口。

## 1. 身份闭环

实际 job 文件 SHA `6aa613e66402422a3a3e8061d5d4b64543579e4823518dd39cccd2d39131b5a5`，完整 33,745 字节，含 122 个 runtime pins。当前候选 ID 为 `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`；冻结父模型 ID 为 `76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6`。完整 base manifest 的规范化 SHA 为 `24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7`，与候选一致。

恢复四源：`dataset.py`、`resident_evaluate.py`、`resident_owner_consume.py`、`resident_owner_predict.py`。本次正常 pocket4 只读增加 `native.py`、`resident_owner.py`、`resident_price_input.py`、`resident_parent_calibration.py`、`tokenizer.py`、`integrity.py`。各源的完整字节数、SHA、远端路径、原 job pin 和审查函数记录在 `SOURCE_INDEX.json`。原始读取收据另保留，不用源码存在或哈希相符来冒充运行资格。

已绑定 `laya.common` 为 49,542 字节，SHA `09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f`；重建 Git blob 为 `45b5e2a43d437cb50e4ac41320c4c18181749cda`，等于 actual `integrity.CODE_BLOBS['common.py']`。这闭合本次引用的编码和前向公式身份；没有宣称对整个 Torch/ROCm 或 tokenizer 二进制重新资格认证。

## 2. 原编码合同

`dataset.encode_rows` 只从每行取 `state` 与 `question`。状态字段集合必须恰为 `instrument, anchor_ms, reference_mid, horizon_sec, columns, quotes, quantity`，并重建这一原始插入顺序。上游使用 `json.dumps(..., ensure_ascii=False)`，不会自动按键排序，因此直接对已排序的规范 JSON 字典编码会改变输入文本，不能作为原编码的等价实现。

原 question 是 300 或 900 秒后的 MID 回报所属七个区间；ACT40 来自原 horizon 300 秒的已闭合观察。区间切点为 −10、−3、−1、1、3、10 bps，使用 `bisect_right`，所以切点归入右侧区间。问题文本显式要求价格结果预测；`quantity` 明写 underlying MID return，非执行利润。

`build_sequence` 使用 `[CLS] question [SEP] [MASK] option... [SEP] state [SEP]`，最大长度 1024，head budget 256。七个 option 按原 criterion 插入顺序排列；mask 文本先清洗，单 option 最多 48 token。dataset 最后强制七个 marker、七个不同 option token span、状态不截断；任一失败即中止。源码执行这个检查不代表本轮已经对 40 行重新运行了 tokenizer。

`collate_items` 按传入的固定 pair 顺序展平，在每个 pair 内按最长 token 序列长度右侧 padding，产生 `input_ids/attention_mask/marker_pos/marker_mask/qtype`。dataset 仅返回这五项；不传 `label`、原 `parent_correct`、未来 outcome 或 metadata。没有启用 `parallel_layout` 参数，因此这里不能偷换为上游另一个 parallel-option 模式。原 ACT 配对顺序与 pair 内 padding、梯度模式、dtype/device 仍是将来数值复现必须固定的前件。

实际 GPU tokenizer 路径固定为 local-only、`trust_remote_code=False`、fast tokenizer；仅当 Transformers 5.20.2 / tokenizers 0.23.1 及专门配置前件满足时，使用保留原 AutoTokenizer 配置解析的 owned-backend 优化，否则回退原加载路径。将来需要核对实际 profile 和所有 snapshot 字节；本次只审代码，没有执行这一选择分支。

## 3. 标签从原预测到最终 closeout 的链

| 层 | 实际源码行为 | 不能混同的量 |
|---|---|---|
| 原 prediction | `_prediction_outputs` 用父 tensors 对父自己的输入算 logits，再 softmax 得 `parent_probs`；同 RAW 分支可复用冻结 scorer 输入，但重新计算父 scorer | 不是当前候选的 logits；不是校准后的父概率 |
| 当前 PRICE | 候选前向返回 raw logits；之后 `price_calibration.apply` 改 `candidate_probs`，并另存 `candidate_raw_probs` | 后处理不会回写 ACT 已用的置信特征 |
| 可选父校准比较 | `parent_calibration.prediction_fields` 新增 `calibrated_parent_probs`；`measure` 新增 `calibrated_parent_brier` | 不覆盖原 `parent_probs` 或 ACT target |
| 已闭合训练源 | `collect_parent_closed_train` 核原 prediction/outcome/plan/截止时间与文件 SHA，以 `max(range(7), key=parent_probs[k]) == target_class` 存 `parent_correct` | 首索引 tie；不是当前校准答案正确性 |
| ACT-only 训练 | `auxiliary_action_loss = 0.1 * CE(action_logits / T, (~parent_correct).long())`，每 pair 一正一负 | 是固定父正确性分类代理目标，非 NDU 或交易回报 |
| 最终 future closeout | `resident_evaluate.measure` 再从原 `parent_probs` 首索引 argmax 构造 ACT target；v2 使用 `action_observation` 校验温度输出和 Brier | 即使 PRICE primary 比较使用 calibrated parent，ACT 标签仍未更换 |

原闭合源只允许原 prediction 在 outcome 前发布、父 ID 相符、未来 outcome 在固定训练截止前实际可得；未完成试验不进入训练。40 行/20 pair 的选择、标签和完整原文件 pins 已由此前独立元数据审计核实；本次复用该既有结果，不重新选择样本。

此前“当前固定 PRICE 校准器只未排除类 2/3，因此 14 个旧 ACT 正例与当前校准答案正确性目标不兼容”的结果仍为条件目标比较。这次下游源码闭合说明：**该条件冲突不是原 `parent_correct` 计算错误的证据。** 若产品意图是让 ACT 判断自己现在发布的校准答案是否可靠，那是需要另行明确的新目标/接口契约，不能默默重标原40行来声称修复了原目标。

## 4. ACT 输入与目标的真实耦合

`DecisionModel.forward` 先算当前 raw PRICE logits，对其 `detach()` 后 softmax，提取 top1、top1−top2、归一 entropy、k/255，拼接 pooled 768 维，进入 772→256→2 ACT 头。原七个有效 marker 下 k=7。当前 PRICE 校准器在整个模型前向结束后才应用，故 ACT 不直接读取校准后的概率。

在原 v5/v8 closed-action 阶段，PRICE 先完成更新，随后才开始 ACT-only optimizer。每个原 pair 的第一次普通前向，在全局 grad-enabled、`cell.train(True)`（其内部仍把基础模型设为 eval）、仅 ACT adapter 可训练的条件下缓存 ACT head 的输入。后续 epoch 复用该 pair 的 RAM 输入，继续计算变化中的 ACT 头。它不是旧父 ACT logits 缓存；返回 receipt 中也没有持久化当前 input772/H256/H64。

因此，对原 ACT 目标做同数据对比时，应保留父标签，并捕获实际当前 PRICE 条件下的冻结表示。若另研究当前校准答案正确性，需要独立协议、目标说明与相应输出证据。不能把二者差异归因于只改了优化器或权重编辑技术。

## 5. NDU 具体在哪一层，记录的是什么

`resident_train.run_job` 在 PRICE 与 ACT 两个训练阶段结束、冻结检查完成后调用 `native.predictive_utility(brier, rows, dataset_digest, objective_digest)`。这里的 `brier` 是原 32 个 PRICE 训练行的当前 raw PRICE Brier，既不是40行 ACT CE，也不是成交收益。

`native.py` 对第 i 行构造 `instant = -loss / len(rows)`；相邻 anchor 时间间隔给出 `discount = exp(-dt/3600000)`，末行 dt=0；每个 event 绑定真实 outcome receipt digest。完整请求发给已 pin 的 `hepta-trader-neuron-native` 的 `op='utility'`。原 candidate 保存的实际 receipt 指向 `codex_hepta_ndu::evaluate_recursive_utility`，value 为 −0.24927276745438576，含 33 个 `values_q32` 和独立 receipt digest。

随后 `ResidentNative.propose` 将该 receipt digest 放入 `modulator_digest`，连同梯度摘要、参数坐标、dataset 与 measurement 提案给原生 plasticity。源要求 `RequiresIndependentAcceptance` 且 `selection_performed=False`。在本已读训练代码里，NDU 调用之后没有反向更新；它不进入 ACT CE、不改80步 ACT 轨迹、不产生自主模型采纳或交易权限。

因此可以准确说：此实际训练路径已有原生 NDU/Plasticity 收据链，但 ACT 的优化目标仍是父正确性代理分类。不能把收据的存在写成端到端 ACT 经济 NDU 最优化已完成；也不能将 cce6 图上的 Bellman 目标直接代入这一实际 Laya 回报层。原记录明确 `pnl_reward_used=False`、`broker_orders_sent=0`。

## 6. 历史捕获入口与权限边界

`resident_launch` 仅接受三种 target。`train` 会运行真正的 `run_job`，不满足本次“0 optimizer”的捕获需求；`predict` 绑定既有未来 plan/slot/真实输入与发布期限，不允许伪造历史 slot；`owner-predict` 必须有真实 owner task、原 config/payload pins、父控制器 PID、两个继承锁和无效应权限声明。

`resident_owner` 的只读产品路线是 `CANONICAL_LAYA_PRICE_READONLY_V1`：先验证既有 enrollment、CURRENT/selection、完整已资格模型 payload，运行已准入 worker，完成后再核 CURRENT/撤销状态与输出到期时间。`resident_owner_consume` 由实际 bounded systemd unit、共享 `owner-advisory` lease、原请求去重和持久 receipt 控制；正常文件读取并不授予这些执行权限。

原 actual job 中 `canonical_owner_registration=None`、`canonical_owner_endpoint=None`、`canonical_owner_state='NOT_ENROLLED_NOT_IMPERSONATED'`。这是原 job 的确切历史状态；没有重新查询当前登记，故不据此断言今天所有 owner 都不可用。读到的 owner worker 只接新鲜的市场输入并输出 PRICE/ACT 建议，不接受历史40行或返回其隐藏激活。

下一执行前尚需独立确定历史捕获的已有正式 owner，或按现有工程流程审定一个明确的新研究角色、完整固定源码、资源准入与成本/清理合同。外部 `historical_training.resident_resource_guard` 由 `resident_owner_consume` 导入，但其实际 wrapper 和模块 pin 不在这份 actual job 的 runtime_sha256 中；本次未猜测其路径或把 `owner-advisory` 当通用 GPU 授权。原 trainer 8GiB/PSI 条件与过去拒绝保持，不降低门槛、不占用别的云任务、不启服务。

## 7. 本轮完成和未完成

已完成的是四个缺失源的恢复后全文审查、六个必要依赖的原 pin 字节读取、编码/目标/closeout/NDU caller 链的源码说明，以及现有执行入口边界的核对。所有原件、来源、审查范围和本报告另存独立补充；原捕获 PLAN 不修改。

未完成的是 ACT40 实际激活捕获、任何 backend 同词重放、当前在线 owner/资源准入、同目标直接解与梯度对比、当前候选独立未来验收。此报告也没有证明整个原生 NDU 二进制的数学实现；只绑定了已记录 caller request 语义、已 pin 二进制与原 receipt 的具体函数名称。

新增模型加载、前向、RN 重放、DP、训练、权重修改、随机种子、捕获、native 调用、服务变更均为 0。只有静态源码阅读、元数据/哈希检查和文档归档；没有把未知远端读取 CPU 记成零成本。
