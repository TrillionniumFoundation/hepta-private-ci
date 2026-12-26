# 冻结策略准入与分类采样边界修复

本补丁以研究提交 `887c7e8139cacac1f154e58485311b3a47608164` 为基线。只修复读取及执行边界，不重新训练、不重新选择，不修改任何旧实验结果或原始输出。

## 一、Python策略读取与原生导出的准入一致

旧 `infer_qvi_policy.load_policy` 忽略 `maximum_steps`、`action_names`、`ridge` 和 backward child-policy identity chain，并用 `int()` 读取预算。因此错误的动作列声明、已经改变的后续critic和非整数预算可被Python推理接受；已有原生导出与Rust decode会拒绝其中若干情况。

修复后读取器要求：全部且仅有声明字段；标量元数据；整数预算71与最大步数64；明确的四阶段及动作顺序；原F64风险参数、范围和三种ridge；完整F64参数；从终端到根的实际child identity链。哈希与NPZ解析读取同一份字节。原生exporter复用同一准入函数，再输出原有HCSNC001布局。

`verify_policy_input_contract.py` 检查29项非法NPZ，包括预算截断、错误最大步数/风险参数/ridge、动作反序、失配模型、改变child参数、非有限参数、零/负scale、错误shape/dtype、遗漏及多余字段。两条入口均拒绝。三种合法ridge的参数与identity均保留；用固定原始源的独立Python子进程导出，同一输入的原生envelope SHA256与补丁后完全相同。

## 二、采样边界与零概率支持

离散逆CDF的规则为选择首个满足 `u < cumulative_probability` 的token。旧Python使用 `u > cumulative` 计数，在 `u=0` 或恰好等于CDF时可能选择前一项，甚至零概率项。固定示例的旧输出为 `[0,1,3,4]`，正确输出为 `[1,3,4,4]`。

原生HCSNO001已使用严格小于，但其末尾无条件返回token9。当F64累计概率比1少一个ulp、u落入这个舍入尾隙、末token概率为零时，会返回零概率token。

Python与Rust现共同要求10项有限非负、每项不超过1的概率；顺序累计总和距1不超过 `16*f64::EPSILON`；u有限且属于 `[0,1)`。不重归一概率。CDF区间左闭右开；仅终端舍入尾隙回到最后一个正概率token。非法Rust概率复用现有 `NumericalFailure`，非法u仍为 `RandomVariate`；没有改变公开方法签名、错误枚举或二进制格式。

Python `verify_categorical_sampling.py` 已通过3841个独立标量实现对照、2048个精确有理dyadic案例、17类非法输入以及4个实际PNG/TXT/atoms写读案例，覆盖u=0、精确CDF、前/中/后零概率和末尾1ulp间隙。测试明确使用合成数组和测试替身，没有评估训练模型。

原生相同边界及非法概率用例位于既有独立 `hcsn_qvi_output_model_tests.rs`。其实际crate门禁须单独保留执行回执，不能以Python对照替代；待执行命令为 `just test --locked -p codex-hepta-neuron`，再依仓库规则运行scoped fix和fmt，之后不重跑测试冒充相同源码字节。

## 三、历史与新执行来源

保留旧training、selection、confirmation、资格回执与source manifests。历史复现应从其原固定Git提交或原归档读取源；本补丁不能冒用那些旧来源身份。

新 `confirm_qvi_study` 实际使用检查后的sampler，并在新输出回执中记录其源SHA。任何新的科学confirmation都应先建立包含全部变更源的新冻结协议；本次回归没有打开已有benchmark确认数据。新增修复清单单列基线、变更身份及本轮测试证据，不覆盖旧manifest。

## 实际 Rust 验证

隔离工作树的 `just test --locked -p codex-hepta-neuron` 实际执行 352 个测试，352 通过、0 skipped；随后 scoped `just fix --locked -p codex-hepta-neuron`、`just fmt` 与 `git diff --check` 均退出 0。按仓库 AGENTS 要求，fix/fmt 后未重复测试。最终仅两个预期 Rust 文件发生变化。测试基线 887c7e8 至发布父提交 93e7935 的比较无 codex-rs 变更。最终源 hash 与完整命令见 results/input_contract_repair_v1/RUST_GATE_RECEIPT.json。
