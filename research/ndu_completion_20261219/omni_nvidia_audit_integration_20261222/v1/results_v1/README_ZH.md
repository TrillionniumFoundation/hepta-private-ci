# NVIDIA provenance DNS / HTTP 准入联接：18 个实际有限案例

本目录保留 unit_run_v1 的 9 个原始文件，均逐字复制；另有本说明与原工具终态/双流投影，没有重跑资格。
源码发布：7ebe9fdf797f1a330d60469e4de07f9b406a42a3。
科学候选 import_policy.py：9466 B / SHA256 2b84ff2d694873b7e2870d8a9b070d9034836d0e323a9921f7de0e1e4c406d6c。
source freeze：0ea4b296de9669b217dcad72c95f2c63230d7808d3361511fb7196edb04dea56。

实际 H1a2a4a83552-d253-15bd6：succeeded / exit 0，非 timeout，完整、持久且 terminal confirmed；stdout 30 B、stderr 0 B、双 EOF。
全部 18 / 18 通过：4 个准入、14 个预期拒绝；保留旧 policy 复现首错及所有拒绝记录，不只展示成功分支。
使用原 InferencePolicy.audit 与 OfficialWheels._open 联接、fake opener、显式 DNS audit fixture，以及已固定官方 wheel 字节。
原始 CASES.jsonl 保留每例 phase、policy、预期/实际异常、audit violations、HTTP attempts 和保存结果。

实际 12 次 fixture opener、13 个合成 DNS audit 事件、3 次完整 wheel/RECORD 验证、459901 B fixture body。
上述字节是本地 fixture 读数，不是云端网络下载；资格实际真实网络操作尝试为 0、framework imports 为 0、模型调用为 0。
资格自身 elapsed wall 为 0.229975588 秒，CPU 为 0.084152879 秒，MaxRSS 为 46080 KiB；源码/解释器首末身份一致。
三个 RECORD 及配套 JSON 来自三个获准 provenance phase 的实际保存输出；MANIFEST.json 继续验证原 8 个 payload，另计其自身成为 9 原件。

此结果只验证有限准入联接；不证明现场 NVIDIA 安装文件已匹配、不证明 provider 全闭包、ABI、checkpoint 或真实推理通过。
实际云端 provider 16250f94-107c-4c1a-84ff-52b5fe5ca7b8 的 failed / exit 1 与原 null 模型计数不变。
ACTUAL_TOOL_PROJECTION.json 省略 private launch nonce，保留原权威状态字段与完整 stdout/stderr 文本；没有补造未来成功记录。
