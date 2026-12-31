# 有限资源与保全范围

本文件是 source-only 上界，不是执行记录或容量充足实测。

## 数学/模型工作
固定 N=8，数据矩阵28×28；固定6阶段、36次Linear、6,000,008 dense MAC。创建2个同 checkpoint 的HCSN模型对象和1个MLP；hcsn_types只加载1次。模型参数对象合204019个float32，原字合816076 B；保存before/after共1632152 B。这里只算参数，不把此数当Torch进程完整内存定理。每个模型实例 eval，inference_mode，0 backward/optimizer。

17个保存F32张量：8×28×28图/输入、两个8×14×28、五个2×2×8×32状态、三个8×128 latent；总严格小于256KiB。逐层cache未要求返回，不额外保存旧全部训练张量。checkpoint private ZIP内历史reconstructions仅完整读SHA；不deserialise它们、也不当新结果。

加载旧privateZIP4935850 B、公有ZIP48668 B。展开private全7成员和subset的11成员各≤16MiB硬帽，原实际展开已知；每次只保留固定有限对象。AS是实际rlimit，超过即失败，不用估计覆盖所有Torch动态分配。源展开≤2MiB/64文件。

## 磁盘
producer writer 单件8MiB、总16MiB、128names；reader单件2MiB、总8MiB、64names。所有文件写前名称和长度原子tuple reservation，异常不退款。archive分别24MiB/12MiB；普通ZIP固定STORED、非ZIP64、N≤128、UTF8名≤128 B，格式上界为总正文+N(30+46+256)+22，远小于所留余量。source内路径可能深于输出3层，使用已冻结source MF逐名核；不拿输出路径帽约束原source树。

ZIP sink每write预留high-water和累计请求bytes；原ZIP头重写计入请求累计，累计≤archivecap+2MiB；close也不能放宽。最终report/receipt仍计raw writer。成功、异常close同一帽。原archives读时保留token和整档SHA；两role输出不覆盖。root应至少确认新任务可用128MiB，含两role raw+archive、source和控制件；没有声明硬目录quota。

## 时钟和角色
producer/reader各120work+30close/absolute150，CPU90/120；provider外层180。root两角色依次执行，reader只有在root看完真实producer原件并填三flags后执行。单process角色无子模型worker，硬signal只关闭本process；不声称能捕获SIGKILL。stdio由H完整收取。reader正式输入要求normal/start/status/logs四原件各≤1MiB，超出拒绝、不得截断后冒充全流。source自带reader不重跑模型。

## 云
CLOUD_RESERVATION.json只表明byte容量可适配：两个private片+public原件合4984518 B，source/plan仍须实际相加≤8MiB。AS16GiB平台上限能包含注册AS3GiB单role，但cgroup/aggregate未声明。当前本地whole ZIP和private原件>4MiB，故该ROG入口不具备CPU600直接资格。云外层需bounded logical seek/parts、两role机械绑定和依赖实测；当前actual=null。

