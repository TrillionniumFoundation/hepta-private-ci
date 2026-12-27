# 自适应质量读出：固定 pure8 执行闭包

本包把已审的 `readout_pure_cases.py` 原字放入一个可执行的小资格闭包。原十模块候选不改；实际数值只导入其中 learned_mass_readout、readout_fraction_reference、readout_pure_cases 三件，以及同源的 natural400_readout/common。其余七件未来整树、目标和 native 适配仅在来源清单中绑定，本轮不导入或运行。

## 固定科学范围

八例、20 次顶层尝试、16 次正常返回、4 次预期拒绝、22 个原检查。ATOL 与 RTOL 都是预先固定的 2^-38。独立参考只对本次保存的 F64 输入词做 Fraction 运算；没有新增 FD、旧 N2、目标、基础模型、head、physical rollout、native C0 或训练。本轮不能认证全图反传、NDU 收益、新收费或自然质量。

原始输入与返回由候选本身的 keep 回调产生：40 个请求/返回/异常、8 个断言前案例报告、1 个总返回，共 49 个 typed snapshot。顶层 20 次不冒充所有内部算术函数的调用数；例如 learned.forward 内保留原 legacy.forward，learned.pullback 内保留原 legacy.pullback。

## 完整 typed 原字

记录器五件从实际通过的 pure10 V2 完整继承。本轮不重跑 pure10，实际执行前只读核原 normal 终态与两流、来源、十报告、完整两层归档和关闭门。原 pure10 V1 六例后失败与 V2 十例的累计成本保持其原定义。

新消费者只允许四个 exact dataclass 类型及固定字段顺序：learned.Owner、learned.Tape、legacy.StateWords、legacy.Tape。还允许 None、str、bool、Python int、有限 F64 float、exact Fraction、tuple/list/string-key dict、有限小 F64 ndarray。整数和 Fraction 分子/正分母均限 4096 位；Fraction 沿用原互素、正分母以及数值零的分母必须为 1 的规范形式。本次 actual mass-L1 整数覆盖须达到 1075 位，绝不转 F64 或无标签字符串。汇报投影对大整数用 integer_decimal，对 Fraction 用原两字段标签。

普通返回先交原 Store.capture，然后才做本 profile 的结构检查与原词 fingerprint。每次独立 array snapshot 都读实际 F64 words；同帧同对象别名仍是原对象引用。非法 R08 tape 请求也必须完整保全，所以 typed reader 不调用 constructor、validate 或任何数值函数。

最终一次 read_captures 全文件扫描并逐项读取 49 个图的全部数组原字。独立来源 walk 与通用 reader 结果分别归一化，比较 dtype/shape/F64 原词 SHA、所有标量和 Fraction、tuple/list、字段顺序及对象别名。每条返回保留期待/实际图身份与统计；不是只查 49 个名字或标量摘要。

## 持久化与失败

采用已声明的 pure_research_group_commit_v4：每组至多 32 帧/8 MiB，超 8 MiB 单帧独占且仍受原 64 MiB 单帧界。中间纯函数允许有界 pending；每个案例完整报告及最后总返回都在候选断言前 flush/readback。之后 close 完整前缀，最终 typed reader 必须看到 matching GROUP_CLOSE。报告返回、帧 recorded 与 durable 三者分开计数；正常路径 49/49/49 收敛，0 event。

已返回原值前没有新的期限检查。新调用在 before_compute 与请求捕获完成后检查期限，保存后的拒绝不丢旧返回。request callback 完成但缺 return/exception 的尾调用记 UNKNOWN；请求 callback 自身拒绝不冒充数值调用已经开始。任何捕获/关闭/目录同步/typed readback 失败都会保留实际前缀并使整体失败，不重试或降低门。

GROUP_CLOSE 存在不等于实际作业成功。最终成功还要求来源前后核同、PROCESS 无错误、child exit0、两层完整 SHA/CRC/EOF 归档、实际 normal exit0 与完整 durable stdout/stderr。外层验证器核 49 条图身份、八报告、20/16/4 与完整 ACK 关闭；normal 终态由操作方取得原件后共同验收。

## 冻结资源

180 秒合作工作、240 秒 child、300 秒 normal；normal 单 CPU/1 GiB、nice15，child AS512 MiB/CPU60 秒；四线程环境变量均为1。总 raw cap64 MiB，science ZIP128 MiB，outer ZIP256 MiB，启动前剩余磁盘至少512 MiB。案例只用 n=1 或2、最大单数组3136词；profile 消费 guard 保守限8192词、深度64、单图50000对象/100000值。完整图实际大小和时间仍是硬运行门，不以静态估算声称已经通过。

原环境沿实际 desktop Python3.12.3/NumPy2.4.6 与完整安装文件/本机 ELF 身份锁，av 仅为原环境身份验证而导入，0 codec 调用。无安装、网络、媒体或账号访问；原环境/资格验证的只读 I/O 与原件保全照实计入总工作时间。
