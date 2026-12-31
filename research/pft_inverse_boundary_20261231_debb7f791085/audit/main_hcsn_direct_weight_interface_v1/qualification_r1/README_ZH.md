# 两项 HCSN 输入校验修复：单次实际资格

状态：一次实际运行 PASSED，19/19 项，38 条 STARTED/VALIDATED 事件。没有重复原 526 次 native 资格或 owner 15 项资格，没有 LLM 加载/前向、Gram 或 HIA/native 调用。

## 修复和来源

固定原 main 提交 79313c58a6dddcc25b03d75fa4f9ce24b2ecb639；独立审计及候选提交 9ca2eb201e7be5646dd28c498852ff718dd3eef6。只修改 clock 的 restore/restore_gene 输入长度门，以及 native raw parser 的 reason 必要条件。完整最小差量和两份候选源在上级目录，原 kernel 算术、ABI、原始 526 回执均不改写。

Clock cap=2 MiB 在哈希与 JSON 前判断。所有合法 canonical gene 的推导上界是 1,050,648 B，state 是 1,257,605 B；本次 slots=4096/channels=16 的最大行/word fixture 实际分别 1,028,364 B 与 1,257,604 B，均恢复为同一规范工件。状态 cursor 为精确整数 9223372036854775807。原 RESULT 与 ledger 按原始 UTF-8 字节发布，没有经过 JavaScript Number 的 JSON 重新序列化。

两个 2,097,153 B 超限案例都实际触发 ValueError，模块 SHA 哨兵调用 0、JSON loads 哨兵调用 0。记录 fixture identity 的外部哈希在入口测试后独立计算，不把这个记录成本隐去。

Parser 七种 reason 的规范结构正例均通过，八个维护其余旧结构约束的矛盾 reason 案例均由新增门拒绝。其中 106136 B 的同一反例 SHA256 b7f5382a6ae7f7e636e30a5ffb50d388758c76f5d159aacfad147b784f003749，被原解析器实际接受为 depth=3/reason=2；候选对相同 bytes 拒绝。此见证属于 19 项中的同一条，不另增案例，也不声称原 native 曾输出该矛盾缓冲区。

## 实际调用和对象

候选 Clock 恢复 API 共 4 次，候选 parser 15 次，原 parser 1 次。有限 Clock 对象实际为 Gene 2 个、Memory 2 个、Sample 8192 个（显式构造与恢复各 4096）；没有用“零模型对象”掩盖这些有限状态实例。固定 compiler 仅为 raw 的类型依赖被导入，没有调用 Bellman 编译或求解接口。

源码载入使用先读取并校验的原始 bytes 再 compile/exec，保留原相对包身份。只有 candidate model/raw、original raw、固定 compiler/layout 五模块，没有导入 adapter/build/native 服务。入口结果记录 loaded module 清单。

## 资源、成本与终态

主机先通过正常 H 只读观察固定为 Linux x86_64、Python 3.14.4；Python executable SHA256 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。私有协议 SHA256 8756c93d7772dea77994603f2f0206009ec5e0fadffd9a5fc071e014eee4eb89，5297 B。公开 protocol 是删去私有主机绑定的投影，不能拿它代替实际执行协议。

Worker 实测限制为 CPU 10/12 秒、AS 256 MiB、FSIZE 2 MiB、NOFILE64、CORE0、1 CPU、nice15；内部 wall15 秒，正常 H 外层 wall20 秒/MemoryMax512 MiB/CPUQuota100。沿用已审 PDEATHSIG、owned unreaped PID/starttime/session、WNOWAIT、清理进程组后唯一 reap、全源和协议 bookends。新输出 create-only。冻结阶段只做 7 份 Python 语法编译，未启动资格；之后执行唯一 actual_attempt1。

| 计量范围 | 实际值 |
|---|---:|
| Worker 入口 CPU，至结果写入前 | 0.175292397 s |
| Worker 入口 wall，至结果写入前 | 0.221275504 s |
| OS child user CPU | 0.170613 s |
| OS child system CPU | 0.036916 s |
| OS child CPU 合计 | 0.207529 s |
| Supervisor launch scope wall，至终态写入前 | 0.270095739 s |
| Worker max RSS | 46680 KiB |

这些是一次有限接口资格的不同计量范围，不能混为性能对照或新原生加速。启动前的主机观察、source freeze、归档成本不含在 Worker 入口值中。

内部 PROCESS_REAPED/exit0，无 timeout；source/protocol bookends 和结果/ledger 独立核对为 true。外层正常 H 明确 succeeded/exit0，output_complete=true、output_durable=true，stderr 为零。父任务另从 H 独立读取 RESULT、38 条 ledger 和 PROCESS_STATUS，并核对相同终态。没有只用内部自报 exit0 宣称完整完成。

## 完整身份与保全

- ACTUAL_RESULT.json：7050 B，77b629cadba6e3b36991f928f48f575f3c40b42c237848690b5480661d0a2de1。
- CASE_EVENTS.jsonl：6728 B，507c8399f739b0944230fec71bb21ae724d7825712e59076c2af9f665789ea64。
- PROCESS_STATUS.json：697 B，35681474d684be79c79710df81df523bd105feec60800fb5e689d508eea66052。
- 完整私有原档：22 成员、36592 B，11548aebcb3822ab10013ceeb20ad0bb249a08adbea378e7123e1173d48618cf；含实际协议、全部源、原始 RESULT/ledger/进程文件和外层 H 回执。归档时按逐文件身份读取一次并核对 ZIP 原字节，全包已固定版本取回 V8。Library 上传单独待执行器恢复，不能把 Git/V8 状态写成 Library 已保存。
- 冻结准备 ZIP：24863 B，ed256a873d2aedf83c9ae6754d60b9c74ddaf7e374cf13b602abafbb37371268，保留执行前零资格状态。

本次资格只关闭所列输入校验缺口。Parser 仍不是 Bellman 最优性证明；它不自行绑定外部 query/config，也不替代原算术资格。主源采用需先核当前文件仍匹配审阅基线，并用 CAS 保留其他并行更新；采用不需要重跑这 19 项。
