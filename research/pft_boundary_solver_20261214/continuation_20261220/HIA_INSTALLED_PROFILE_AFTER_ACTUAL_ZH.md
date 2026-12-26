# 四κ实际实验后的HIA安装契约核对

## 当前工具路径

连接的HIAAgentService契约为hepta.hia.agent-native.v1，catalog SHA256=61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8。其standalone目录为hepta.hia.program.v8，直接Linux x86-64后端公开integer/bool scalar输入、最多一个scalar/unit结果；opcode列表没有浮点指令。这条当前工具路径未执行本轮四κ浮点求解器。

此前源码审计已识别v9、有界F64/AD和专用数值内核；本次安装状态不否定那些源码或其各自记录的执行。源码、安装版本、native profile和本任务运行证据需要逐项对应。

## 已读取的原件

compact manifest、完整manifest、backend profile及target profile全部读回。core-language artifact读取前32768字节，该页完整包含标量指令表及相关浮点排除段落；其余nominal/task部分仍有next_cursor，不声明全文读完。

后端profile为hepta.hia.program.direct-linux-x86_64.v1，target为x86_64-unknown-linux-gnu / SysV AMD64 LP64 scalar entries。backend SHA256=929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe，worker SHA256=7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642。max_exports=128，max_stack_frame_bytes=65536，target内存范围64MiB至4GiB。这些发现值并非本任务资源预留。

## PFT / Neuron接入要求

本PFT路径需要完整词表logsumexp、F64 Gram/投影与线性代数、函数KL导数/HVP、严格候选验收，以及F32写回和完整状态恢复。固定四κ实验实际使用已绑定的Python/NumPy/SciPy/Torch环境，HIA执行计数为0。

HIA适合承载固定语义的数值内核、参数分片执行、可记录成本的候选验证与回滚。完成接入需把Core语法、浮点及数学操作、数组ABI、verifier、直接后端和目标运行器配成同一套，再用同一输入与原验收门取得native结果。当前三台设备概率floor和四κ质量结果各有独立证据，不等于这套原生接入已完成。

本次仅作只读契约核验，候选创建、编译、native评估、adopt和rollback计数均0，生产slot未变。接入工作应保留此安装版本差异及独立配置的实际验证结果。
