# Uniformization 运输容量 V1

科学输出：原128件上限、单件2MiB、合计32MiB；字面正常66件，失败最多67个声明名。固定资格原纸面正常上界28,708,872 B，失败28,774,408 B，运行时仍测实际原件，不用纸面上界冒充观测。

actual 树：科学+CHILD_GATE+两科学日志+RUN_RECEIPT+inclusive manifest+可能失败记录；上限160件、40MiB，正常71件。每实际原文件最多2MiB，控制记录另外≤512KiB。静态科学/运输/前置/RUN原件总≤786432B，连PACKET预留1MiB和public source预留256KiB，总≤2MiB。

worker原件加归档：actual40MiB+静态2MiB+原件重复ZIP+delivery≤512KiB+public source256KiB+host文本128KiB，最终含所有这些不超过88MiB。不能将32MiB单artifact解释成聚合内存或整树磁盘限额。所有原件和重复ZIP都计量，不删除原件降低计数。

平台用户产物固定两个ZIP（每件32MiB）和delivery。按实际原件42MiB上界与ZIP成员开销，固定分为两个31MiB body组；空组仍22字节合法ZIP。用户返回集合含delivery以实际字节计，再加最多16MiB平台stdout/stderr预留，final collect上限60MiB。平台日志在collect后必须独立测量，host128KiB与平台16MiB分别记录，不能只引用预留作实际测量。

parent统计中的160/40/88/60MiB为运输门，不扩科学128/32MiB。directory扫描最多512项、归档最多256原文件。错误/partial、manifest自身、源码、控制文件和空ZIP全部计入。无任何媒体/权重/外部数据输入，零新科学资格调用由本SOURCE_ONLY组包产生。
