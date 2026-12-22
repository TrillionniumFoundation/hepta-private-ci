# REA 模型接口与 Hepta WSP 的边界

观察日：2026-12-22。固定上游：morluto/rea@109cf43c42eaeac8b0001d46fa15977253c31b40。此次只读公开源码和文档，未安装REA、执行模型、修改权重或访问不相关的逆向模块。

## 核对结果

MODEL_TOOL_CONTRACTS只包含inspect_model_artifact。其描述明确将操作限定在GGUF v2/v3、safetensors、PyTorch checkpoint和特定pickle协议的静态声明读取。形状、ID、偏移来自文件声明；格式歧义保持unknown。默认header模式只覆盖前缀，full模式才流式读取完整文件得到SHA256；两者都不解释权重数值、不运行推理、不加载Python pickle对象，不产生模型质量结论。

ModelArtifactService把输入交给声明读取provider，并在完成时检查报告中的选定路径、读取范围与hash模式的一致性。保留的证据可以分页，但分页读取历史观察不等于重新检查当前文件。这些接口适合为Agent提供确定的工件身份和可追溯观察。

因此，REA与Hepta拟建系统的共同点是Agent可调用的工具和证据管理。权重级因果诊断、参数规划、实际tensor修改、生产者重放、NDU质量决策和代际回滚属于Hepta需要另行实现及验收的功能。本轮已经执行的HeptaRuntime rea_inspect_model、rea_read_model、weight_artifact_patch及weight_artifact_restore不应描述成上游REA原生已有的模型编辑器。

## 源绑定

| 文件 | 固定Git blob | 读取范围 |
|---|---|---|
| docs/model-artifacts.md | 31626e9f07aef7b763b6b2289feb3e22b4e3b07d | 完整工具取得；本报告依据操作范围、身份、分页等已读段落 |
| src/contracts/model/modelToolContracts.ts | 6bc512957c0d6c8a0019588ba56e11efa3114ef4 | 全文 |
| src/application/model/ModelArtifactService.ts | 44ec1bb144d95a5820fd77825ca3eba8d97bee0c | 全文 |

[官方模型文档](https://github.com/morluto/rea/blob/109cf43c42eaeac8b0001d46fa15977253c31b40/docs/model-artifacts.md)；[工具合同](https://github.com/morluto/rea/blob/109cf43c42eaeac8b0001d46fa15977253c31b40/src/contracts/model/modelToolContracts.ts)；[服务实现](https://github.com/morluto/rea/blob/109cf43c42eaeac8b0001d46fa15977253c31b40/src/application/model/ModelArtifactService.ts)。

检索索引返回的是较早a9aecb46541d95215210ce8fdf5bc8b00dffb6c0路径；上述三个文件已经按实际main HEAD重新取得，三个blob均与索引相同。公开网页抓取固定文件出现内部错误，不作为缺失内容的证据；GitHub连接器成功返回的固定源码为本报告依据。
