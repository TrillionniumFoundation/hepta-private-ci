# HIA evaluate 精确参数准入与子进程输出：原故障和修订边界
## 1. 实际原结果
原 x230 operation 为 `1a2a63af607-d253-17fdb`。H 控制 exit 0、1776/0 B 双流双 EOF、持久完整；worker 是 completed / incorrect，planned_workload_complete=false、report_complete=true、termination_confirmed=true、adopted=false。这不是预期的 admission / E_HIA_ARGUMENTS，旧负例保持不通过。
原 measurement 1921 B / SHA256 `d162cc68e94e82af85b3c452032d4f621f11040060f265b8f179c413ca96f07c` 已由根完整读取：baseline reference started=true、faulted、returncode=1、report=null；native 两端 normal=null、traps=[]、total_native_ns="0"、observations=[]。
子 stderr 只留 SHA256 `448228b28eb0e13f89457865a7659465ad1e53250a146162bfc8899fb8c59dd9`。本次允许读取的原件没有该正文；不能用推断的 traceback 填回历史，或将 incorrect 改成参数拒绝通过。
## 2. 实际安装源码链
原 job request.json 明确给出 package cwd `/home/qian/hepta-hia-release-2598f430-6d5c/hepta`；worker 自用另一个已保存 venv 解释器。实际 argv 来自原请求，不是补造。原 request/stdin/exit 的身份见 SOURCE_BINDINGS；含 nonce 的原件不复制进公开交付。
已全读 installed service、runner、worker、store、contract、opcodes、program/runtime。service 93978 B / 30c7a8ef… 与 runner 10231 B / c04c6418… 的末次 file_info 等于首读；这不是整个 worker 聚合哈希的重新计算。
installed _hia_evaluate 只校验 workload JSON schema，再启动 run_reference_batch；没有按两个 native metadata 的 signature 验证精确机器参数。JSON integer schema 会接受 0.0 等 integral float，但 scalar_value_valid 要求 exact int/bool 并查范围。
源内 execute_program 在 machine.invoke 之前对不合法 scalar 抛 HIAProgramRejected(E_HIA_INPUT)；_vm_observation 仅捕获 trap/budget 两类。此链解释了为什么可能先 reference fault；它不是原 stderr 正文已经恢复的证据。
installed invoke_lease 已有精确 scalar admission；因此普通 evaluate 与 invoke 的前置合同存在差异。没有证据证明本负例越过 Native 执行边界。
installed runner 用 communicate 收流，只回 SHA，原 TemporaryDirectory 离开后删除；原代码没有将 child stdout/stderr 正文提交 AgentStore。不能把没有找到正文扩大成所有外部系统均不可能保留。
## 3. 固定 Git 已有修复，必须复用
固定 [Hepta 17a779bd service](https://github.com/TrillionniumFoundation/Hepta/blob/17a779bd834e64f50acdef296e2813e9d23daea1/hepta/hia_agent_service.py) 已在第一条 reference 之前调用 baseline validate_cases，且此前要求两端 signatures 相等。这个已存在的基础修复不重新实现另一套类型系统。
同版本 [buffers](https://github.com/TrillionniumFoundation/Hepta/blob/17a779bd834e64f50acdef296e2813e9d23daea1/hepta/hia_agent_buffers.py) 的 validate_cases/validate_arguments 保留 exact scalar 范围、arity、借用 buffer 与预算门；invoke_lease 先 canonical clone 再调用同一 validate_arguments。
本候选只再显式调用 candidate validate_cases，让两端各自的实际 signature 入参都经过原 validator；先完成两调用才建立日志 journal / 启动 reference。原 ABI equality、context、verification、budget、adoption 门保留。
该固定 Git 的普通 runner 仍只有 stdout/stderr hashes；scalar-call-loaded-execution 的专门原始输出不是普通 evaluate 的全流保存。新修订仅补普通 reference/native 的日志消费，不授权其他执行 mode。
## 4. 可执行升级范围
候选基底是完整固定 17a779bd 树，并非向旧 2598 安装目录复制单个 buffers.py。旧安装没有该模块，固定树还含 byte ABI、snapshot、执行 owner 等依赖；不得逐个偷换已装入模块。
根可在新的隔离 checkout 逐字应用两个 patch 与新 helper，先绑定完整 fixed revision、候选 SHA 与实际 Python>=3.11，再执行未运行的 31-method 回归候选。当前 agent 没有安装、运行测试、HIA/VM/Native、lease/adopt 或写 Git。
任何 live 升级必须由正常管理员部署，重新计算整套 implementation / catalog / backend/profile 身份并重新建立兼容 context/receipt；旧请求、旧 artifact 权限与 UNKNOWN 不跨版本重放。本交付没有授权或执行 live 切换。
## 5. 文件和验证范围
两份 unified patch 在 JS 字节/文本层重建旧、新内容后比较相等；完整候选 runner/helper/测试已 H full readback，259640 B service 用同 version 的 4 块 binary read 完整读回相等。没有 import、AST 执行、unittest、Core、Native 或 HIA 调用。
source_v1 中 runner/service 的完整副本只供审读/比对；Git 可按固定父树的小 patch 修改原路径，不将 原有三千余行 service 作为新增实现发布。SOURCE_BINDINGS 与 SOURCE_MANIFEST 给出具体映射。
