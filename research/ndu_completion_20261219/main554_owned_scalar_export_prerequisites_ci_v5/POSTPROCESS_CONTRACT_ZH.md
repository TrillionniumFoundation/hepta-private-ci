# V3 后继：正常 FIX/FMT 作用域（SOURCE_ONLY）

原 e668 V3 未发布/未运行；此源修订不复用 V2 run53271964125。V2 TEST 返回0、FIX返回0，之后旧合同的 AFTER_FIX 拒绝两个额外 hepta-learning-artifacts Rust 文件。该失败不回写为成功。本 V3 FIX 的正常包是 codex-hepta-agentd，因此绝不把 V2 两个路径列成它的白名单。

## 允许的变化与不可变条件

1. 完整 checkout 固定 main554，保持原十个精确 postimage 的真实暂存差分；两新增文件仍须 Git 树缺席、真实目录下叶缺席、O_EXCL 创建。原 validation_io.py 不改。
2. 在修改和 TEST 前，用固定 commit 的 ls-tree 声明 hepta-agentd 下完整 tracked regular .rs 对象集合（路径、mode、OID、大小）。只有进入原 FIX 后，额外集合才能出现；不接受跨包、删文件、额外新增、rename、symlink、index 修改或 executable mode 改变。
3. STAGED、BEFORE_TEST、AFTER_TEST、BEFORE_FIX 仍限原十路径。FIX 只能改变 agentd 的原目标和上述固定对象。初始 artifacts 三路径虽然仍被采样、保全，但 FIX 不得改变它们。
4. 每次 BEFORE 与上次已接受 AFTER 的 source_state 全相等；每次 AFTER 用实际 before 逐路径比较。FMT 仅能改变 BEFORE_FMT 的真实 dirty 路径。原 formatter 的 skip_children=true；build config 不变，因此没有隐式目录扩张。已有文件可恢复到 baseline 而从 diff HEAD 消失，但仍完整读取；两个新增目标不能消失。
5. HEAD、原锁/构建输入、cached binary diff 恒定。完整 index 原字按 SHA 去重保存；不把 Git 合法的 index stat-cache 刷新误称为逻辑暂存修改。

## 完整前后像与首错

新额外文件的 before 以固定 Git blob 原字保存，时间明确为“FIX 后读取的 baseline Git 对象”，不是“FIX 前已读物理文件”。单次 cat-file --batch 的完整 stdout 是二进制容器；每个对象都校验 header、长度、Git blob OID 与 SHA256，并记录偏移，最后必须恰好 EOF。每成功对象立即更新 prefix，不丢已验证前缀。实际 after 是当前路径 exact_read 的完整原字，保存独立文件、9字段身份与 pin。

批量输入不是 PIPE。输入完整 create-only 保存、fsync/close、全字读回后，以 O_RDONLY|O_NOFOLLOW 的普通文件 fd 从 offset0 交给 Popen。父 FD 只 close 一次；spawn、close、readback 错误保留原 first/cleanup，原子进程 kill/reap/双 EOF 规则不变。输入 after 同样核原字与9字段；删除不静默跳过。child 的实际读取量不伪装成独立观测，只以完整固定协议回复证明全部请求有对应返回。

正常命令失败后只作原 FAILURE_AFTER 读取，绝不进入下一正常阶段。若留证失败则原 Evidence.failed latch 阻断下一命令；不能为了取齐额外原字重放批量或正常工具。批量已尝试但后续又有额外路径时明确拒绝并保留差分/已读前缀。

## 原资源不增

原128命令、32MiB双流、64MiB总留证、2MiB final reserve、2400s工作、8GiB per-process AS、16GiB盘门及 normal nextest retries=1 全不变。额外读取另收紧为 catalog<=4096、额外文件<=128、单件<=1MiB、每轮额外完整字节<=8MiB、stdin<=64KiB。完整数据如果超出任何原共享上限，保允许前缀并失败，不提高上限保证通过。

原正常路径78命令；新增1 catalog +最多1 cat-file batch，所以正常<=80；一次 FAILURE_AFTER 最多原7查询加一份仅在此前未尝试的 batch，总<=87。128帽不变。原两个清理 wait/drain 各受5s界，不声称两者合计5s。

## 结论范围

TEST 成功只覆盖 tested_source_state。FIX/FMT 后像完整保存并且通过各自作用域合同，但没有自动被重新测试。成功字段表示三个正常命令及其各自证据合同完成，绝不把后像冒称为 TEST 源码，也不把旧 V2 结果改写。当前所有控制源码、workflow 和 marker 都 SOURCE_ONLY；只有 root 完整审阅并正常 stage/CAS/独立 marker 后才可一次实际执行。
