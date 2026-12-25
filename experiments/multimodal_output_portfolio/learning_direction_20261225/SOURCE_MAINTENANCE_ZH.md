# 科学冻结之后的源代码维护修订

本修订解决当前仓库的拼写检查及历史源加载入口，不是新一轮训练或确认。原实验源码、协议、结果和来源 SHA 继续以已发布的固定 Git 提交与原始实验归档为准。本次没有重新生成数据、执行优化、改变选择或更新确认结果。

## 1. 一个局部变量的等价重命名

当前 `shared_learning_study.py` 将 `main` 中保存静态候选评估结果的局部变量改名为 `static_results`。拼写检查报告三行，但该绑定实际有 **四个 AST Name：一个赋值和三个引用**，原行为324、328、329、332。四处必须同时改名。

`verify_maintenance_revision.py` 用 Python `symtable` 确认该绑定只在 `main` 局部，既非 global 也非 nonlocal；新名字在原整个 AST 中不存在。将原 AST 的这四个 Name 改名后，与维护版本完整 AST（去行列位置信息）逐项相同。此检查覆盖表达式、调用、常量、成本、预算、优化循环、数据划分、输出键及控制流，没有运行它们来替代结构证明。

原 study SHA-256 为 `5dae3a68023fff85e89dcf29b6f629cd2316776c9e19402311e48a98526abe0a`；维护 study SHA-256 为 `ad42ec34141c87328f787b238f0efc1558b2bd69c02eb0c7b608d686466f1854`。新 SHA 不冒充旧科学来源，旧结果中的源 SHA 不变。

## 2. 历史确认入口严格按原收据加载

当前 `confirm_policy_class.py` 增加可选参数 `--historical-study-source`。入口先验证原 `results.json` 和 `protocol.json` 的固定 SHA，再从原结果的 `freeze.sources` 取得三个科学源 SHA。必须全部匹配之后，才执行原源字节；不使用可能过期的 Python bytecode cache。实际顺序是 risk kernel、restricted actor、study。

历史 study 保持其原相邻目录结构：

```text
<root>/learning_direction_20261225/shared_learning_study.py
<root>/recursive_training_20261224/restricted_actor.py
<root>/recursive_training_20261224/risk_kernel.py
```

这只是需要的相对文件路径，不是自动下载或执行指令。三个文件均可从固定提交 `96e005e7de52783d4201b8336f14f85e9775bb4f` 或保留原始源码的归档取得。该提交的三个 Git blob 已独立重新读取，与原科学字节一致。

| 原科学文件 | SHA-256 |
|---|---|
| shared_learning_study.py | `5dae3a68023fff85e89dcf29b6f629cd2316776c9e19402311e48a98526abe0a` |
| restricted_actor.py | `6d43e7679ba8315323437151c36f817f92471461f9177b63091038d9e0ead83c` |
| risk_kernel.py | `ca8bf68bbe87941f6e93cfeb463a2f6a8dbfbaf389bd0baf36e35c65c8113d39` |

省略新参数时仍检查当前同名 study 是否具有**原 SHA**。维护后的默认 study 因身份不同会被拒绝；入口不会静默接受新 SHA。来源不符、原依赖不符或已有未验证同名模块时，在科学模块执行前拒绝。成功加载后恢复调用前的 `sys.path`，并把实际历史源路径和 SHA 记录到新输出的 `frozen_inputs.json`。

例如在一个保留上述固定提交文件结构的独立目录中取原 study 后，可使用：

```bash
python experiments/multimodal_output_portfolio/learning_direction_20261225/confirm_policy_class.py check \
  --historical-study-source /tmp/hepta-historical/experiments/multimodal_output_portfolio/learning_direction_20261225/shared_learning_study.py \
  --weights-dir /path/to/original/results/shared_learning \
  --output-dir /tmp/hepta-new-replay-check
```

这是历史回放用法示例，本维护没有执行该数值 check 或 confirm。若使用维护入口的 `confirm` 模式，还必须提供绑定**维护入口源码与原协议**的新、已验证 publication receipt；旧 receipt 不能为新入口背书。也可直接从原固定提交使用原入口和原 receipt。没有删除或减弱原 publication、原权重、数据划分或模型身份检查。

## 3. 本次实际维护检查

维护检查只读取原收据和源码；在加载资格期间将 `numpy.random.default_rng` 替换为抛错函数，阻止进入任何数据生成。它检查默认新源被拒绝、修改历史源被拒绝、修改 primitive 被拒绝、未验证同名缓存被拒绝、原三模块成功加载、已验证缓存身份稳定、旧 publication receipt 对新入口被拒绝，以及 CLI 显式参数可见。

原确认的17个计算/记录/选择/发布验证函数 AST 原样保留；仅 `load_inputs` 与 `main` 接入已验证的历史源，另增一个 loader。原协议文件没有改动，原结果 SHA `f0ffe4d29fdaeae75978267e87eab0375812ff8e05a4f1474f56f435c17fbede` 没有改动。

没有修改 `.codespellrc`、`.codespellignore` 或 CI 工作流，没有添加拼写例外。维护检查和精确源码范围的拼写复查分别留收据；本文件不把局部检查称为全仓 CI 通过。
