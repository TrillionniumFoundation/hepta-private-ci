# 机械组合与下一阶段请求

本目录当前只构造本地候选文件、base64 源码字节 capsule 和请求 JSON；不执行 capsule、metadata helper、科学 import/数组/模型。整个科学范围仍为 A–F 的同一 222 路径。

科学根拟为 `/home/qian-qi/.cache/ndu-selected-qplus-path-282018167c22-v1/frozen_v1`；原九模型/两数据/三保存 batch 均原位只读，无第二份大模型。外部 transport 根为 `/home/qian-qi/.cache/ndu-selected-qplus-path-282018167c22-transport-v1`，不与已关闭旧任务重叠。

最终 assembly_v2 中各源逐字来自 A–E 与 F v2。原 F v1/assembly_v1 完整保留且未执行；v2 只新增 child cache 在 Popen 前的 absent 门。Stage A 的 SOURCE_BINDINGS 保存当时来源/尚待 runtime 绑定的历史；正式执行以新增 INPUT_BINDINGS、实际生成的 RUNTIME_EXTRA、SOURCE_FREEZE 为门，不能把历史 `later_binding_required` 改写成原已运行。

byte_stage.py 仅允许该新 ROOT，先完整核 capsule/source-plan 的 SHA、成员名/大小/SHA、Python AST，再 create-only 写普通文件；未用 H 文件接口直接写封闭 scientific root，避免工具控制 sidecar 改变精确目录集合。两 transport 输入首末相同、目标全部成员逐字回读。失败保留部分目标，不能另换 key、清空目录或覆盖以隐藏第一次结果。

SOURCE_PLAN 位于 transport，包含完整成员、固定位置、A 的 PLAN literal 与 E/F 的同一 LIMITS。该计划不是 SOURCE_FREEZE；后者仅可由获准的 metadata-only prepare 在真实 ROG 运行时/输入核对后唯一生成。

顺序：根审阅/发布源码→批准 BYTE_STAGE_REQUEST→实际 metadata-only METADATA_REQUEST→回收实际两终态/双流及 freeze→根发布完整 root/sourcefreeze、真实 content/blob/ref receipt→填原 SCIENCE_REQUEST.template 并核最终字节→唯一科学 child/outer/H→完整保存与独立结果审阅。当前 publication/freeze/receipt 均留空模板，未写假值，也未提交任何请求。

H 启动 metadata/outer 前还须实际只读确认对应 cache 路径与新输出路径 absent，保留原工具回包。标准库自身也可能读取 pyc，不能把脚本 main 内的查空说成此前启动来源证明；child 的同类前置检查由 F v2 在实际 Popen 前执行。任何非 absent/unknown 状态都不提交替代键。

byte stage 最长90s外工具/60s内部返回；metadata120s外工具；两者512MiB/100% CPU/nice10，仅字节与标准库。科学固定360s、2GiB/200%CPU/nice10，完整模型路径范围/资源不得因运行负项而临时放宽。H 的实际资源施加/返回能力以其原始回执为准。

Library/Git 和最终运行由 root 接续；源文件可先按每组小于500新逻辑行发布，机械 legacy_gate/eval_evidence/RUNTIME/Owner/ref 文件单独标识。source capsule 是私有传输重复件，无需重复公开到 Git。无新训练、未知 HIA 查询、GPU 分配或全叶模型执行。
