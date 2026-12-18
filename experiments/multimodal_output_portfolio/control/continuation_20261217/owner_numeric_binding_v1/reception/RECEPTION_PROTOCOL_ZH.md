# 原 Rust owner point 的独立数值绑定

状态：源码候选，未 AST、import、执行 receiver/reference、编译或运行 Rust。
只接 ROOT 这一次实际工程产物；禁止先构造假 fixture 运行或重跑旧八组区间门。

## 1. 冻结范围

实际测试源 commit 为 2bc2d45fb1d138c76a51160e2e8d8b911242f66b，tree 为 47eaea665f2917afa2353f642ddc8a6366f343d9。
receiver 固定这两个身份，以及八个新增/叠加 Rust 原件、旧 joint_world_model a4b7e67d 和 joint_entropic c674248f。
原始工程 receipt 的 SHA256 待真实运行产生后由 ROOT 从正常原件接收固定；不能由六行自行声明可信运行。
receiver 要求实际 test completed/exit0、group absent、无 timeout、源未改、64项不跳过且无失败，以及五个新测试名字各一次。
fix/fmt 的原 gate_passed 仅原样报告。数值接收成功不掩盖工程格式门失败，也不声称测试了后处理后的字节。

六条记录来自同一次 just test 的 stdout/stderr，marker 为 HEPTA_OWNER_NUMERIC_V1。
独立重新提取原 JSON 字节、行号、绝对字节偏移、原行与提取片段身份，并与原 locations/jsonl 逐项相等。
既不只信原 jsonl，也不重新序列化原记录来冒充原始字节。

## 2. 数值对象

固定五 episode 是 read 的 (-1,+1,+1) 与 abstain 的 (0,0)，均由原真实签名 ledger fixture 冻结。
每个 action 依次在 eta 位字 3f50000000000000、3fe6666666666666、4030000000000000 下观察，共六个唯一键。
其中第二个 eta 是实际 F64 0.7，不是精确 7/10；终端 continuation 精确为正零。
read 的精确参照目标为 -log((exp(eta)+2exp(-eta))/3)/eta，abstain 精确为0。
本接收器不调用 libm 重新计算该表达式，也不重新计算任何 Rust point。

count/N 是参照概率。read 的最大余数 Q32 字为 (1431655765,2863311531)，只是待核的来源字段，不用于参考CE。
fixture 条件是原 unit-observed terminal value；没有额外费用、动态 continuation、STOP、自然 IID 或政策改进含义。

## 3. 独立摘要重建

所有十六进制要求小写规范字，JSON重复键、浮点数token、非有限位字、未知字段和不符fixture成员均拒绝。
StableId 框架是 u32 大端字节长度；profile 中的 ID 长度是 u64；pair 集合的数量是 u64。三者分别按原源重建。
固定 profile 动作先排序为 abstain/read；原 reward-units、run-snapshot 与 objective 字节逐一进入重算。

| 对象 | 独立输入与检查 |
|---|---|
| 原配对 | episode/decision/outcome ID对应、五对规范排序、十个不同非零event摘要、选中action精确子集 |
| joint atom | next-state与原signed Q32共同键、每个sample恰一次、原reward/action关联、count与source长度 |
| Q32字段 | 从count重做最大余数投影，tie按规范atom顺序；合计2^32 |
| estimate | state/action、全部规范atom/source的逐字框架 |
| model | 两个action的完整estimate按排序入同一model；同action跨eta原来源完全相等 |
| contract/target | 原owner四digest、两个ID、真实eta位字、唯一boundary及正零continuation |
| owner binding | 完整五pair摘要、artifact/producer/generation/minimum/freeze/fit/eta |
| point output | 原model/target/contract/eta/value/weights/sum位字，未计算替代点值 |
| owner output | binding、point输出、选中pair摘要及evaluated_at |
| observation | 固定prefix、owner output及原数值JSON SHA256 |

数值JSON由独立字段构造后要求与input_json_hex解出的原字节相同，再核input_sha。
这些可核的内容关系不替代签名、snapshot权威或原运行来源；dataset/event摘要仍是来自实际Rust门的外部身份依据。
Python没有ledger owner、签名密钥或授权重验证能力；即使全部摘要相同，也不能孤立接受外部人工造的六行作为实际测量。

## 4. 严格参考与判据

empirical_entropic_interval.py 完全复用 e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40，SHA256 bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a。
新 framing 模块与原参考均在各自 SHA 核对后 compile 同一份已读 bytes；未来执行只由 ROOT 的有界门发起。
先闭合全部六记录与全model，再对原六数值输入调用 enclose 恰六次；旧 verifier 不加载、不重跑。
预计9个原子、整数count总和15；exp40产生120个非零Taylor项、8次平方，log96至多1152项。实际work保留原参考返回值。
该次数只描述本固定数据的数学工作，不是CPU指令或总时间承诺。

严格报告包含经验CE区间、Rust原point减真值区间、绝对误差下上界与inside_reference_interval。
区间目标极窄，普通F64点在区间外仍可有严格且很小的误差上界；inside不是接收成功条件。
tilted weight原字全部保留并进入摘要；精确位字和减原sum仅作诊断，tilted_weight_numeric_error_bound仍None。
生产numerical_error_bound/population_error_bound及DENY_ALL保持原值；candidate_accepted恒false。

## 5. 资源、失败与唯一运行计划

读文件要求绝对规范路径、普通文件、最终组件O_NOFOLLOW、同次读前后stat及末尾原字hash相同。
目录由ROOT稳定持有；这不是针对恶意并发换父目录的操作系统隔离证明。
源每件128KiB、receipt1MiB、JUnit8MiB、stdout/stderr各16MiB、六行384KiB、locations64KiB上限；只读取上述16件与三个本地Python原件。
JSON整数token先限20字符，记录只接受精确六case/五pair/至多两atom；XML拒绝DOCTYPE/ENTITY。
reference仍独立执行它原有的有限数值域、4096bit Fraction与区间宽度失败门。
本地建议原有1CPU、CPU5/6秒、wall10秒、AS128MiB、文件256KiB门；这是待ROOT实施的外层限制，不由reader自称已设置。
输出verification.json每次≤112KiB，原子发布时至多两份≤224KiB，另留少量stdout/stderr；所有失败原件均保留。
创建全新输出目录后，普通异常保存完整已完成前缀与错误；每次区间开始/完成分别计数。
输出过大、OS强杀、I/O错误可能只留下上一次完整报告或preparing，外层exit/receipt必须一并保留，不能据旧passed字段单独判新进程成功。

唯一实际命令模板：

    python3 -I -B verify_owner_numeric.py --artifact-root <原工程产物绝对目录> --receipt-sha256 <原receipt实取SHA256> --output <全新绝对输出目录>

参数不接受外部point、替代target、额外eta、重采样或容差；实际输出后再做原件身份核验，不能自动重试或调宽域。
