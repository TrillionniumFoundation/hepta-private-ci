# 两项输入校验修复的有限资格计划

状态：PLANNED_UNEXECUTED。完整候选源与最小差量已保存；本文件不授予服务安装或科学运行。原 main/526 次资格源和证据不改写。

## 源与导入范围

以 main 提交 79313c58a6dddcc25b03d75fa4f9ce24b2ecb639 为基线，在独立临时 package 内仅替换 clock model.py 与 native raw.py。compiler.py 和 layout.py 保持原字节/哈希；不导入 adapter/build/native 服务。候选 raw.py 的相对导入由该隔离 package 保留，不通过改写 import 换实现。精确源身份列于 protocol。

不得覆盖原模块文件。执行前后核对全部输入源；协议 SHA 由外部固定。具体 checker/监督器源码与主机绑定尚未冻结，因此此计划不是可执行科学协议。

## 必要有限案例：19 条

1. Gene 最大 word/slot 工件 roundtrip：slots=4096、channels=16，两个 label 各 128 个 NUL ASCII 字符，step=4294967294/4294967295。核真实 canonical 长度低于推导上界与 2 MiB cap，逐字节恢复同一工件。
2. Memory 最大合法行/word 工件 roundtrip：同一 Gene，4096 行、每行 16 个最小 i32，tick 从 2^63−1 连续倒序，64 字符十六进制 event。核外部 cursor 与 canonical identity，逐字节恢复同一状态。
3–4. Gene 与 Memory 各一条 cap+1 bytes 输入拒绝。用捕获哨兵确认 sha 和 json.loads 从未被调用；不能只观察最终 ValueError。

Parser 七条正例分别覆盖 reason 1–7，使用独立明确的完整字节 fixture：固定 header、规范 signed magnitude、帧树、质量/计数、根动作/rank。分支来自固定生成器真实控制流；不运行 native 或 Bellman reference 生成 fixture。reason6/7 必须含两条子帧；scratch 不是待验数学输出。

八条拒绝分别维护其他旧结构约束并改变必要字段：reason1 total>0；reason1 total=0 但 action/rank=1；reason2 depth>0；reason3 depth=0；reason3 prune=false；reason3 action=2；reason5 action=2；reason7 action=2 且保留展开子帧。

必须记录预期边界、实际异常及 fixture 身份，不能把旧 parser 原已拒绝的全坏 buffer 当成新 guard 证据。静态反例由原 parser 接受、候选拒绝验证具体差量，计入上述同一案例。

正例只覆盖这七种分支结构，不证明 Bellman 最优性、真实 native 输出或生产采用。Clock 会创建有限 Gene/Memory 对象，不能记为“零模型对象”；LLM loads/forward、HIA/native calls、Gram、训练均为零。

## 资源与终态

拟单次标准库运行：1 CPU、nice15、RLIMIT_CPU 10/12 秒、RLIMIT_AS 256 MiB、RLIMIT_FSIZE 2 MiB、NOFILE64、CORE0，外层总 wall 20 秒。父任务审阅完整 checker/监督器与最终源/协议身份后执行；不是重复旧 526 或 owner 15 项资格。

新输出 create-only，保存每条案例预先编号、输入 digest、实际结论和 entry CPU/wall、OS child/supervisor 分别计量。失败保留原输出和终态，不覆盖或换阈值后算作同次通过。19 条之外不扩展随机 benchmark。
