# f1/f3 缓冲字验证器完整源码独立审阅

## 结论与范围

本轮在限定范围内未发现确定实现阻断。结论是完整源码静审，不是资格或 SMT 已通过：本审未 import、AST、parser、SMT、编译、Native、H、模型或 Git 执行，也未修改作者文件。
完整候选根：/home/qian-qi/.cache/ndu-affine-buffer-word-checker-source-282018167c22-v1。
SOURCE_MANIFEST.json：3,556 B，SHA256 dc3eba8c61bd35a7903d15dbaf2966757b8994acc044d8d2d3e75b00b54a7b22；25 件共 116,947 B。
SOURCE_FREEZE.json：3,183 B，SHA256 c94adfdedfde14c8ded7deb723d5c18930b8e3605fce7da1623363f75146aac3；列 21 个 payload，共 108,244 B，9 个新 Python 文件。
本审另全文读取七件继承 Leaf 源、两个固定 Core/x64 源、完整 affine.hepta 和已存在的 selection，共 11 件 147,757 B。合计 36 件 264,704 B，首末完整文本、长度、SHA256、版本与 EOF 全部相同。
READ_IDENTITIES.json 列所有完整路径和首末身份。未重新取得 image、build、manifest、compile receipt、旧 RESULT 五件实际输入，也未读取全部 1,080 个 compiler 文件或 solver 二进制；它们由候选入口的固定来源门与后续实际执行负责，不能把本审范围扩大为这些实际门已通过。

## 固定来源与最终入口

1. 两个受审对象仅为固定 35,798 B image 内 f1 [8483,9406) 与 f3 [10329,11252)，各 923 B；完整原始 source/image/四件来源 metadata 的固定 pins 沿用既存 binder。完整 affine.hepta 的 f1/f3 与新 reference 的操作及参数槽相接。
2. f1 参数是 buffer descriptor 与 u64 offset；f3 再加 u64 word。descriptor 的 P/L 位于 +0/+8，offset 位于 +16，word 位于 +32，未误把 buffer 两字当两个独立 Core 参数。
3. 最终 QUALIFICATION_BINDINGS.json 提供七件继承源与真实 selection 的固定身份；历史 Batch A 的 partial SOURCE_BINDINGS.json 原字节保留并明确标为历史范围，没有把它冒称最终可执行合同。
4. run_buffer_words.py 先读取并核验原 19,058 B IO helper，再 compile 已核原字节，不调用旧 main；其唯一配置变更是新 RUN 和 STARTED。新九源、七件继承源、六输入、selection 与 compiler 文件首末核对分别保存。
5. SOURCE_FREEZE 的全部 21 项与本次全文读取相符；最终 manifest 的 24 项加自身共 25 件相符。发布分组 A/B/C/D/E 分别为 330/455/433/458/176 行，均小于 500 行。
6. 请求固定 /usr/bin/python3.14 -I -S -B、新 create-only qualification_run_v1 与独立 key；固定 d3e2c901 compiler 和现存 Z3 4.15.4 selection。没有安装、修改运行时、Native 选择、子进程 owner 或旧资格重放。

## u64、byte、循环和机器语义

reference 的 offset+k 是 64 位 bit-vector 加法；usize 为 64 位，不引入“无溢出 offset”假设。每次 byte 访问按该实际 wrap 后的 index 与 L 比较。Core 的受检 shift 单独产生 abort 分支；正常分支继续保存，未以 Python 整数加法替换机器 wrap。
f1 的八次 load 均 zero-extend u8，再按 8k 左移和按位或；f3 每次先写 word 的低八位，再逻辑右移八位。独立 word_specification 用另一段固定八步 byte 规范核顺序与可见前缀，没有把 producer 的 passed 当规格。
decoder 限于固定完整 body，检查每条指令边界和唯一回边：f1 895→226，f3 878→240。删除该指定回边后仍核其余完整图无环，不忽略未访问的非法 opcode 或目标边界。
真实 byte 指令分别为 f1 的 MOVZX EAX, byte [RAX] 与 f3 的 MOV byte [RAX], DL；读取零扩展、写入只取低八位。f1 的二操作数 IMUL 保留低 64 位，按 128 位有符号积核 carry，未把未定义 ZF 固定为假。AND/OR 与 CL 的六位 shift count 使用继承语义，count=0 保留旧 flags。
两个执行器都保留实际 backedge 次数及 header 的真实 k 值。第九次回边进入 cutoff_paths，第六义务必须证明双方 cutoff 与 index faults 不可达；不是截断后悄悄忽略。初始 k=0，正常八次后 k=8，未发生计数 wrap。
reference 和 machine 都记录 abort 与 return。Core pending 分支复制环境和路径；machine fork 复制寄存器、栈及缓存，外部 Array 表达式不被共享可变容器覆盖。旧机器内存按 byte 存储，重叠栈写使字缓存失效。

## caller 内存、alias 与 abort 前缀

两端使用同一初始 caller byte Array 及同一 result_base；正常返回按小端写八个 result 字节，f3 返回零。f3 在失败 byte 之前的 Store 链作为 abort memory 保留，abort 不写 result、不回滚已完成前缀。
主命题仍是带明确 caller 条件的结论。20 个假设要求非空 buffer、参数表、result、代码与 4 KiB 栈为存活、非 wrapping、物理分离的区域；空 buffer 可有任意 P，首次访问即 abort。
因此“共享同一 Array”不等于已证明 buffer/result 重叠 alias。当前主合同明确排除物理重叠；这一边界与 PROTOCOL/ASSUMPTIONS 相符，没有把 overlap 安全外推给 f0。
正常 return 核 return word、整个 caller Array、SysV callee-saved 寄存器与栈恢复；abort 的已写 Array 前缀仍进入对照。私有 stack 可以变化，其状态被投影，未声称 scratch 恢复。
difference 保留 abort 差、正常路径返回字差和完整 Array 差。没有复用 F7 的 scalar-only 约简，也没有用独立 byte 规格代替机器完整 Array 比较。
原始映射权限、代码不可变、对象寿命、独占、真实 ISA/solver 可靠性仍是前提；本包不解决 f0 的借用、copy_range、32×128 循环、原子发布或全 affine lowering_refinement。

## 主义务、有限负例与证据消费

每个函数均执行原五义务，再加 cutoff/index 与独立八 byte 规格，共十四个主查询。固定顺序为：caller 可满足、机器访问安全、ABI、双模型 coverage、完整 observable 对照、双方 cutoff/index、Core 对独立规格。
主查询预期是两 SAT、十二 UNSAT。coverage 与 cutoff 都要本次实际返回 UNSAT；旧 leaf/F7/F8 的部分或完整结果均不代替本次目标。
query_once 先逐个比较 solver.assertions 与原假设/目标 AST，保存当前 solver.sexpr，之后只调用该 solver.check。没有隐藏 parser 或额外 check；serialize、实际 check、unknown 原因及已写字节分别记录。
receipt 完整消费十四个脚本与十四份独立结果，并和报告行、来源身份、solver 首末身份、顺序、目标与限额对应；局部或未知证据不能升格 complete。此 custody 检查本身不证明求解器答案可靠。
十项资格是 B01 固定两 body、B02 十四义务、B03 原件消费、B04 image 副本一字节拒绝、B05 缺前提拒绝、B06 全 affine 冒称拒绝，以及四次实际 SAT 负例。
四 SAT 分别是反向 byte 读取、abort 错误回滚、复制 Core 的循环上限 8 改 7、abort 改 result 字节。负例只修改隔离 Python 模型/副本，固定实际 image 与十四主目标不变；负例固定输入不进入主域。
B04–B06 仅接受指定 SafeCoreRejected 及指定消息片段；全局 deadline、未预期异常和任何非预期 solver 答案不能当作负例通过。B07–B10 均要 returned SAT。
完整成功须十 cases 全部通过，十八次 check 全部返回，六 SAT/十二 UNSAT/零 UNKNOWN。完整输出为 28 个主脚本/结果、8 个负例脚本/结果与 3 metadata，精确 39 件。

## 资源、首错与终态

正常请求 H 180 s / 512 MiB / CPU100；主模型与十四查询合用 60 s，四负例合用 20 s；原 IO helper 的 160 s cooperative deadline 在最终 stdout flush 后再次检查。
每脚本及独立结果最多 1 MiB；主 QueryFiles 共 18 MiB，四负例因实际四次请求最多 8 MiB，三 metadata 各 2 MiB；最终完整 inventory 为最多 64 件/32 MiB，成功集合必须准确等于 39 件。
Book.read 的 256 MiB 是应用层完整读取预约帽：读前按 size+1 预约，返回字节逐次记账，明确 EOF；普通文件、单硬链接、无 symlink、首末 stat 与 SHA 均核。close 失败不覆盖已保存的 primary。
checker/solver identity 由旧 helper 另读：两次 checker 各最多 5 MiB，加三次 solver binding/library 各最多 4+128 MiB，总保守 425,721,856 B；bootstrap 另 19,059 B。该上界与 Book 分列，源码没有伪称这些 helper 实际字节已逐次计量，也不是全部操作系统隐式 IO 的硬统计。
最多六次 Core、六次 machine 与两次独立 byte 规格，新增 Core op≤1,536、machine step≤24,576；只属预声明上限，实际结果必须按保存计数核，不由本静审填零或假定完成。
bootstrap/主证明/负例异常保留首错；proof 保存、源首末核和关闭错误进入 cleanup。预 metadata deadline 失败可保留有界失败 RESULT，返回非零；更新 inventory 或 stdout 后 deadline 的更晚失败也由实际 H 非零保留。
最终验收必须同时消费实际 H0、完整/持久/终态确认、双 EOF 与精确全输出集合。晚期失败时已有 RESULT.passed 可能仍为 true，PROTOCOL 已明确它不单独授权通过；本审不把 source-only 的成功分支当执行事实。

## 交付身份与后续边界

本轮 36 件首末完整读回均相同；未读取 .hepta 控制侧件，未新增运行、删除、恢复或修改原件。
没有新增需要源码修订的确定问题。Root 可据本报告完成其独立审阅并决定唯一实际资格；本报告不替代该执行，不预判查询大小、solver 时间或答案。
此前已运行 affine 来源及其它函数结果均保持原范围。后续若本次资格成功，只能称固定 f1/f3 的上述条件化模型证明与有限负例完成，whole-affine/public admission 仍为 false。
