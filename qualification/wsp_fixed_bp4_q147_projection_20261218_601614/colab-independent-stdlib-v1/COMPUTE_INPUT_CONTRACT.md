# 当前标准 compute 输入契约：只读结论

本说明来自 `rog` 上当前已安装的标准入口与实际代码读取。没有上传新任务输入、修改平台上限、读取凭证或启动新的云计算。窄 Q147 核验已经完成；下述信息供下一项任务规划。

## Colab 独立输入 artifact

**当前标准 Colab 路由没有可用的独立输入 artifact 上传参数。** `hepta_compute_base.py` 的 `validate_provider_intent` 明确拒绝 Colab 的 dataset/kernel/model/competition 引用以及 private input manifest，错误码为 `COLAB_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED`。相同代码另行强制 source ≤262,144 B、wall timeout ≤600 s。

`plan --artifact NAME` 是任务输出声明。Colab submit 接收 `--code-file`，将声明的 artifact 名称传入执行；collect 从已完成 job 的输出 manifest fetch 文件。这个参数不能解释为独立上传 H/NPZ 输入。本次 Q147 的 `artifacts=[]`，仅收集标准 stdout/stderr；八份输入完整嵌入 source，总长 251,476 B。

base router 的通用 `MAX_SOURCE=2 MiB` 也不取消 Colab 专属的 262,144 B 检查。不能用该通用常量作为放大 Colab source 上限的依据。

## Kaggle 可用契约与实际限制

普通 Kaggle 路由实现了 `--private-input-manifest`：完整声明的 schema 是 `hepta-private-input-manifest-v1`，绑定 owning_task、private 属性、license、total_bytes 和每个文件的 name/path/bytes/SHA。代码限制 1–32 个文件、总量不超过 64 MiB，并在提交前快照、上传私有 dataset、验证挂载字节；输出中保存输入 attestation。这是一个真实代码契约，但本次未调用该上传流程，也未实测下一任务是否可获得普通 Kaggle 资源。

当前 adoption wrapper 对已完成目标的特殊 route 另有准入：如 `extended_inputs_requested(intent)` 为真，则设置 `ADOPTION_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED` blocker。因此不能把普通 Kaggle 的 manifest 功能自动视为当前 signed completed-target adoption 路径可用。资源 ready、路由类型与输入准入必须同时满足。

## 对下一项 1,387 状态闭包的直接含义

如果完整输入与代码无损封装后的实际 source 超过 262,144 B，当前已验证的 Colab 标准路径不能承载它。下一步需要平台正式支持并完成审阅的独立输入通道，或具备输入准入和可用资源的普通 Kaggle 路径。这里没有尝试外部 URL 拉取、隐式预置输入、拆多请求或改上限，也没有改变下一项模型研究的数值精度和问题范围。

## 证据

- 当前入口：`/home/qian-qi/.local/bin/hepta-compute`。
- 标准 release：`/home/qian-qi/.hepta-kaggle-adoption-releases/v13-colab-collection-decoupled-7201/`。
- base 源码在本次 CLI 契约读取中 SHA 为 `bd9096289d9e1a8612488f96fb0c91c984e504fef07c0a77d5e7c3050c5ee5e9`。
- adoption 源码 SHA 为 `b4251002dccb3721c02baed34bf8308fe78b8bb88e8fb594ca2ea0ca619d86e3`；收集后的 file_info 再次确认该 SHA。
- `INPUT_CONTRACT_VIEW.json` 保存 manifest、provider gate、submit 与 collect 相关源码；`INPUT_CONTRACT_DETAIL_0.json` 保存 Colab 的上限与输入拒绝；`INPUT_CONTRACT_DETAIL_1.json` 保存 adoption route 的额外拒绝条件。
- 附带保留了只读 PTY 启动 unknown/读取失败，以及 base file_info 的 SSH 255 回执；随后 `h_view` 完整返回上述相关源码。它们是控制通道现象，未被当作平台功能或计算任务的业务结果。
