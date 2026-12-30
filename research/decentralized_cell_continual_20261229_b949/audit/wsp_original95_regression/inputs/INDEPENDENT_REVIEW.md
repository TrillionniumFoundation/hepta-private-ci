# 前瞻记录准入与缓存身份的独立审查

审查日期：2026-12-29（用户时区 America/New_York）。本审查由独立子代理执行，未修改 `prospective.py`、`qualify_prospective.py` 或数学正文。所有反例均为合成调用方记录；**实际行情行数为 0**。

## 结论与范围

原实现遗漏了两个模型各自真正开始前向、结束前向、封存预测的时刻。因而“决策发生在标签之前”的一组元数据，可以同时装入“模型在标签已经可见后才生成预测”的摘要并被准入。重放已确认这一缺陷，不只是静态推测。

首轮修复已阻止该反例，并补齐缓存 stage、推理配置及可选预期 feature bytes 的一致性。合法新输入与合法缓存仍然通过。首轮复验的 95 个合成控制有 91 个符合预期；余下 4 个是行内模型时间类型别名、指数溢出 JSON 及无效重复记录抢占造成的保守误拒。随后主代理修复这几项，独立审查只重放对应反例与原有合法控制，共 9 项全部通过。全部已报告缺陷已在这个记录校验范围内闭合，最终源码绑定见下一节。这里的通过数衡量有限测试范围内的记录校验行为，不是前瞻市场评测、统计独立性或收益证据。

## 最终复验：已报告问题全部闭合

最终源码 `prospective.py` SHA-256：`31da38f816ee1808c18af1f631a6bd1a42d29e85cbf8af28d22c82dcac8cc3ec`。对应资格脚本 SHA-256：`cb139cbc5156fff71aa0f878ad7e3caf5ed48a043651769c6272492c2cb253a9`。

`review_evidence/final_targeted_review.py` 针对该精确源码执行 9 个控制，9/9 通过：正常行；float 拟合时间；bool 拟合时间；父、子各自在标签可见之后前向；无效首行后同输入的合法行；JSON 指数溢出；正常缓存；未提供可选 requested feature digest 的正常缓存。最终 JSON 回执为 `review_evidence/final_targeted_results.json`。这不是重新执行完整 95 项后的“95/95”，而是保留原 95 项结果后，对具体剩余风险执行有针对性的验证。

行内模型先严格检查类型再 canonical 比较；JSON 的 parse_float 拒绝非有限结果；只有已通过行消耗去重键。前向时序的原反例仍拒绝，正常记录仍通过。未发现本次已提出问题中的未修复项。审查没有无限扩展输入模糊测试，也不声称形式化证明所有 Python 输入均正确处理。

数学正文三处边界均已补齐；最终数学文件 SHA-256：`32caac4d7e9721ee66f8546256b865d60146fea36c0d61a158315d5c7e88c1a7`。核心方程无需更改。

## 固定审查对象与证据链

| 对象 | SHA-256 |
|---|---|
| 原始 `prospective.py`，8624 字节 | `d1ada6ec1aab1e51e9d69dae2f124ee94dc6dc78640f9ba7a331aabd23c485a9` |
| 最初读到的 `qualify_prospective.py` | `0985c9a57da923953855060dba4156d7361519c0b3583e12f8d6d8847277e13d` |
| 首轮修复 `prospective.py`，9655 字节 | `8fb0440bd1905897bf645e04c710e792931dc884e9d9358c0f0ef424bbd873a9` |
| 首轮修复资格脚本 | `880067de98ff34275a306000be5a0dffb4eb8f0e9b565b1ed4d4021e375fd944` |
| 独立测试 `independent_prospective_review.py` | `0cd0accb652e3a746896b861ab18611d8273a68a3d091e3790c50733626dd2b6` |
| 本次数学审读的 `MATHEMATICS_ZH.md` | `4794b458d1a6a160219ea43a1d398ad108e3852b64f63aa1daf390c1644a7732` |

主代理在首次独立运行前已经修改源文件。为避免把不同版本混为一谈，审查保存了中间回执，并从第一次修复版本删除其新增的 9 行时间检查，恢复出了与**修改前已经记录的 SHA-256 完全相同**的原始 8624 字节。原始快照保存为 `review_evidence/prospective_original.py.txt`，只供显式选择的历史重放，不被正常模块导入。每次独立运行先读取一次源码，再编译该不可变字节串；结果记下实际源码 SHA，避免运行期间文件变化混淆版本。

原版与首轮修复分别使用同一独立测试代码、同样 95 个控制。测试是调用接口与记录约束的行为核验；没有复制资格脚本的 fixture，也没有用实际模型成绩选择反例。

| 回执 | 实际源码 | 结果 |
|---|---|---|
| `review_evidence/original_adversarial_results.json` | 原版 `d1ada6ec…` | 44/95 符合预期；51 个不符项包含同一漏洞的缺失、类型、先后关系变体 |
| `review_evidence/repaired_adversarial_results.json` | 首轮修复 `8fb0440b…` | 91/95 符合预期 |
| `review_evidence/interim_probe_incomplete_fixture.json` | 中间版 `3db973ac…` | 初版 fixture 未补新必填字段，不能作为合法基线或其他问题的独立证明；留存仅说明审查过程修正 |

历史回执 SHA 分别为 `f7e20ccd5136954272ab8ea6b2a00ce65b047b23705b0857bf1487b67eced91f`、`681b3b1ba127ab9019a304be61aafd814e022210384dfc2d3f4bb4b427b10026`。不要把中间 fixture 的失败混入最终计数。

## 发现 1：预测发生时刻遗漏，可接收标签之后生成的输出（首轮已修复）

最小反例保持原有时间链完全合法：输入可见 1151，决策 1155，目标结束 1455，标签可见 1460，评估 1470。把任一模型的真正前向开始、结束、预测封存分别设为 1461、1462、1463，并把预测摘要设置为“复制已知标签”的任意合法摘要。

原版不读这些字段，仍接受该行。首轮修复对 parent 与 candidate 都要求严格整数且满足：

\[
t_{input\ available}\le t_{forward\ begin}\le t_{forward\ end}
\le t_{prediction\ committed}\le t_{decision}.
\]

结合原有正预测期限与标签成熟约束，得到预测封存先于标签可见。独立复验也覆盖每个字段缺失、bool、float、字符串、负数、超出 int64、前向倒序、前向早于输入、封存晚于决策；首轮修复全部拒绝，正常记录接受。

这是对**调用方声明**的逻辑约束。即使全部通过，调用方仍可以伪造时间或摘要；当前模块没有外部可信时钟、不可篡改事件日志或模型执行证明。不能把这项修复写成已经证明真实的先预测后观察。

## 发现 2：缓存 stage 与配置没有绑定（首轮已修复）

原版允许 captured 声明来自 `act_head.2_input`，调用者却以 `scorer.1_input` 发起复用；因 stage 决定需要检查哪些上游权重，错误声明可使必要依赖没有被检查。原版也忽略显式 requested feature bytes 的不一致，以及推理配置变化。

首轮修复强制 captured/requested stage 等于函数参数，引入 `inference_config_sha256`，并在 requested 提供 feature digest 时要求其为合法摘要且与 captured 相同。上述不一致均被独立拒绝；requested 未提供预期 feature digest 仍可按其明确的可选语义通过。

PRICE 最后读出变化后的关键行为也正确：同样的 scorer.3 输入特征可复用，而 ACT 输入必须失效。`detach` 并不切断这条数值依赖。配置摘要的具体生成、是否完整覆盖 dropout、batch、dtype、随机状态等，仍由外部 capture 实现负责。

## 发现 3：行内模型拟合时间通过 Python 数值相等伪装类型（首轮发现，第二轮已修复）

计划里的 `all_fits_completed_ms` 经过了严格 `type(v) is int` 检查，但行里的模型对象只通过普通字典相等与计划比较。因此行内 `900.0` 与计划 `900` 相等；行内 `True` 与计划 `1` 也相等。独立反例两者均被首轮修复接受。

这一反例没有让不同模型权重摘要通过，也没有单独造成未来标签泄漏，但违背严格的模型身份和时间类型契约。最小修复是在比较前验证行内模型为 dict，逐项验证模型摘要与 `all_fits_completed_ms` 类型，然后比较 canonical JSON 身份，或在受控字段上执行带类型的相等检查。应同时保留合法整数记录的正控。

## 发现 4：JSON 指数溢出绕过非有限值解析检查（首轮发现，第二轮已修复）

`parse_constant` 可以拦截 NaN/Infinity 字面量，但 `{"v":1e999}` 经标准 JSON float 解析后得到 `inf`，不经过该 hook。独立运行确认首轮版本返回 `inf`。

这没有绕过严格时间字段的整数检查；计划 canonical 化也会拒绝非有限值。问题是 `load_json` 的统一拒绝契约并不完整，某些不参与 canonical 化的额外字段可能携带非有限值。建议添加 finite `parse_float`，或对所有解析结果做递归非有限数检查。该处理属于输入一致性，不是市场数据质量证明。

## 发现 5：无效行提前占用重复键（第二轮改为仅已通过行去重，非泄漏）

首条记录预测摘要缺失，第二条相同 input hash 的完整合法记录；代码在检查首条其余字段前就把 input hash 放入 seen，于是两条都被拒绝。交换顺序会接受合法行。

这是保守误拒及输入顺序依赖，不会放入重复样本。测试的预期是“只对已准入行去重”，因此记录了失败；如果产品政策刻意规定“同一输入只处理首次原始提交，失败后不得补正”，当前行为可以保留，但需要明确该政策及恢复方式，不能声称它已经执行了通过行去重。最小改法是待行完整通过后再加入 accepted-input 集合，并另存所有出现过的 input 作为审计信息。

## 数学正文复核

固定特征共享读出的单约束 Cauchy–Schwarz 必要界、加入保留投影后的界、真零空间岭回归的 primal/dual 解、无正则精确可达条件、两个 LoRA 低秩矩阵之差的秩上界，均正确。它们不能推出未固定的 encoder 或 scorer.1 编辑仍满足同一个特征界，正文已说明这一点。

CVaR 变分形式的符号与方向正确：对父策略最优阈值固定后，提高该固定终端效用的期望，足以保证均值减 CVaR 减调用成本目标不退化。增广有限 MDP 的性能差恒等式也正确；需要父子使用同一初始分布、同一环境律，以及相关期望有限。它不等于一般递归 NDU 的全局最优证明，正文已明确限制。

建议补齐三个边界，已发送给主代理：

1. 明确 X、N 可积，以及父子同初始律和同环境律。
2. 球约束 SVD 段明确无额外 ridge 的平方目标、正半径与最小范数无约束解；若同时有 ridge λ，系数分母是 σ²+λ+μ；半径为 0 直接零编辑。
3. First-Passage 明确 p± 使用 τ≤T，存活使用 τ>T，消除恰在期限命中的含糊。

## 复现命令

在本目录运行：

```bash
python independent_prospective_review.py --source review_evidence/prospective_original.py.txt --output review_evidence/original_adversarial_results.json
python independent_prospective_review.py --output review_evidence/rerun_current_adversarial_results.json
python review_evidence/final_targeted_review.py
```

历史快照 `review_evidence/interim_probe_incomplete_fixture.py.txt` 对应初次、不完整 fixture 的审查过程，不能用于当前通过数。正式复验入口是 `independent_prospective_review.py`。

## 不在本审查中证明的事项

程序拒绝了声明为历史、训练已暴露、未来输入、冻结后变更模型等记录，但这不证明调用方把所有真实暴露和拟合行为都完整记下。摘要本身也不认证文件、来源或计算过程。区间不重叠不等于行情独立；核验元数据不等于运行真实 checkpoint；这份审查不授权晋级、实盘交易或对外宣称收益提升。模块继续返回 `independent_samples_proved=false`、`market_return_evaluation_permitted=false`、`promotion_permitted=false` 是正确的范围约束。
