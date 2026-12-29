# 固定资源与完整原件

## 1. 有限矩阵

`metadata/FIXED_COUNTS.json` 从原eg_contract.counts与sw_contract.trial_counts的字面AST提取，再明确减去每endpoint不再重复的8个公共decode。公共输入只在origin decode一次。这是源码计数，不是实测。

两轮都执行trial时的上限：

| 项目 | 最大值 |
|---|---:|
| 完整新N2 / root初始化 | 4 / 8 |
| common actuator / paid candidate | 32 / 64 |
| physical ticks / readout-head pair | 1024 / 72 |
| hard bundles / hard reward | 72 / 72 |
| payload / codec serialize | 288 / 288 |
| codec decode（含公共8件）/visible | 584 / 576 |
| native HELLO/LINEARIZE/VJP/QUIT | 4 / 32 / 16 / 4 |
| native commands / callbacks | 56 / 220 |
| 完整五列current GC reverse | 2 |
| 新Linear / pool /共享八输出J VJP | 32 / 32 / 2 |
| 新foundation / FD /历史词资格 | 0 / 0 / 0 |
| exact J点积整数乘积 / block | 786432 / 192 |
| 原export body读取 | 12，分别在四个新seal之后 |

current每个18命令/71callbacks，trial每个10/39。正常条件停止按实际分支核精确计数；失败前缀只报告实际返回，不补齐期望。

## 2. 可执行硬上限

科学normal：work18000s，closing最多1800s，同一绝对D=min(entry+19800,work_end+1800)，外层normal20100s；self CPU soft/hard18000/19800，AS16GiB，一个允许CPU，线程数1。最多四个原native worker，每个保留CPU20/25、AS128MiB；额外native CPU hard总和最多100。外层memory_max16GiB是job限制，不能与每进程AS或实测RSS混称。

所有scope合计evidence≤24GiB、raw reservations≤23GiB、200000文件、32768captures、最多5scope。单scope仍受原16384entries、2MiB graph nodes、8parts、32MiB graph pool、16MiB单blob等更小门。失败尝试也消耗reservation，不恢复预算。

run side metadata≤256MiB、单件≤64MiB、最多512件；ZIP_STORED≤25GiB。启动statvfs可用空间≥64GiB。24GiB evidence+256MiB metadata+25GiB archive小于50GiB，留独立archive report等余量；不假定压缩率。来源在既存文件，新输出只进create-only namespace。

硬界代表拒绝超限，不是保证完成。没有作者Torch峰值、模型或新迭代时间测量。旧单点/单trial墙时含共享CPU、存储与调度因素，不能直接作算法时间预测。

## 3. 存活图与稠密数组分项

W为1572864B，F64 bar为3145728B。单模式H最多1024×512×4=2097152B，hidden最多1024×768×4=3145728B；八模式H≤16MiB、hidden≤24MiB、mask≤32KiB。这只是稠密数组小计，未包含Torch allocator/autograd、NumPy场、typed图及inventory，不是RSS界。

只让一个endpoint的八输出Torch图存活。current VJP后discard；trial不VJP。下一endpoint不接旧live handle。为真实active context消费契约保留五列GC reverse；不使用H的W梯度不等于没有支付这些下游reverse。

完整原H/mask按模式保留，不拼超大typed图。不同endpoint用不同Store，global budget严格覆盖合计。

## 4. seal前完整readback分页

tl_report_shape.py原字来自0610分页修订。iw_codec只将gh_codec一个readback返回保全位置接到publisher，所有18bundle/72payload/评分算术与次序不改。

每页64 reports，最多32768；先执行完整readback，不减内容。每次validate精确字段、顺序、类型、全标量和跨报告alias=0；非此域即失败，不能由旧样本零alias推新样本。每页原Encoder和完整compare，≤1MiB节点、≤64KiB描述；summary绑定原节点流hash、原头、页序与durable comparisons。所有页完成后才有最后逻辑ACK；页不计作科学调用。

每endpoint target前一遍readback、关闭再一遍，origin关闭一遍：最多9次全pass，另有每返回即时完整compare。这是实际I/O成本；不声称用了尚未接入的cache优化。

## 5. 截止与失败

work alarm先武装唯一hard deadline再抛异常。closing只保全，不继续新数值。到D直接_exit124，不通过ZipFile异常展开继续重写；截止后不承诺完整receipt/ZIP，仅保留已durable前缀。

正常closing在同一D完成源后核、PROCESS、全ZIP SHA/CRC/EOF、收据、stdout flush，最后_exit；不提前取消timer。外部kill、CPU hard、存储满或崩溃也只能保证既有前缀，不填成功或新key重跑。

## 6. 安装独立计费

安装只用stdlib完整复制、SHA/stat、AST/compile，不导入候选。work300/close60/absolute360/normal420，AS256MiB、CPU240/300。原733成员d7ab从已安装源逐字复制，新增字节以≤1MiB stdin packet提供。逐件前后metadata与最终全MF/AST；不广泛忽略sidecar，不删除源。CPU soft默认终止时仅有durable prefix。安装成功不算训练成功。
