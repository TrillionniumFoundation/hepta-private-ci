# 外部固定三模型：字节装配与物理元数据接线
## 范围
本组只提供未来单次 byte assembly 与 metadata preparation 的源。没有执行候选、AST、import、模型、AD、下载或 H；没有 Git tree/commit/ref。
A–F 与 Q 的冻结 blobs 保持原字节。新的 assembler 从已有真实 robust v2 assembler 作字面修订；metadata 仅把完整文件数 135 改为 155 及同步错误名称。
新 source 根为 /home/qian-qi/.cache/ndu-usps-train-external-candidate-source-282018167c22-v1/assembly_review_v1。
新 owned runtime 根为 /home/qian-qi/.cache/ndu-usps-train-external-evaluation-runtime-282018167c22-v1，原 runtime/source/结果均只读。
## 完整来源与实际配置
装配前 153 件：125 件旧完整 freeze 原字节，8 件明确替换，20 件新增。metadata 自然采集新 RUNTIME_EXTRA 并写 SOURCE_FREEZE，最终 155 件。
地图模板仅 EVALUATION_INPUTS.actual.json 的 bytes/SHA 待 Root 在实际曝光 index 和 cohort 完整闭合后填写。模板本身不可执行。
assembler 在任何 frozen payload 写入前要求 actual_external_input_binding_complete=true 和该配置的正整数大小不超过 65536 B。
Root 必须先完整审阅实际配置、冻结实际地图并绑定其 SHA；该标志是 Root 字节绑定声明，不是模型科学通过。
child 和 parent 仍分别读取并交叉核配置中的原 archive、实际 index/cohort 的完整原结果、manifest 与真实 H；配置不能替代这些原件。
## 原接口保持
原 Book 仍为 5778 B / 656e704aa666710d5d0bca32b2fe8a92719f738d423d798911d85a451193a5e3。
原 32 MiB / 768 读调用、8 MiB 总写、4 MiB 装配最终两原件、45 s 工作 / 55 s 最终含 stdout 后门保持。
所有源逐件首次读取、末次重读和目标完整回读保持；原 helper/地图/entry/旧 freeze 首末读取保持。
原 metadata 的完整旧物理 runtime、upstream、自然安装元数据首末检查保持；不复制历史 RUNTIME_EXTRA 充作新采样。
metadata/prelaunch/science 必须用原物理 venv/bin/python；byte assembly 和新24资格使用各自标准库解释器合同，不能互换。
原 metadata 的完整155件 / 8 MiB、RUNTIME_EXTRA 1 MiB、SOURCE_FREEZE 65536 B 和 metadata 两原件 4 MiB 门保持。
## 缺失与失败
尚未运行装配、metadata、新24资格或外部模型；实际地图、SOURCE_PLAN、SOURCE_FREEZE、资格结果和 publication receipt 的未来摘要不得预填。
失败保留原 first_error、实际读写账和 cleanup；create-only 路径不自动覆盖、重试或清除。
成功装配仅证明字节物化；成功 metadata 仅证明相同已声明物理 epoch/来源，不证明统计未暴露、外部收益、HIA whole-lowering 或生产准入。
实际第一512固定队列不是7291全集，精确去重不证明语义/作者/私有历史独立。
