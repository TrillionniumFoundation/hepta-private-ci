# v2 整数二分热循环的静态等价证明

## 范围

仅比较固定 v1 与本 v2 的 inverse_interval 和独立 schema 名称。原 v1 source 为 288 行、16855 B、SHA256 61d94c4e77b84eee47bdd20b7b4d43241d750bd4ce5b542daa377689243b46b8、Git 6f9eb6b500a16b524012d35b7fb46f528d7d352a。v1 实际 UNKNOWN_RESOURCE_PREFIX 原件保持不动。新源码未执行、AST 解析、import、compile 或性能测量；此证明不宣称新运行必然能在同一墙钟内完成。

## 逐句映射

| v1 语句/变量 | v2 对应 | 等价理由 |
|---|---|---|
| A,B=(72,64) 或 (32N+8,32N) | 原字保留 | 两个 law 未变 |
| left=[0,0]、right=[Q,Q] | left0=left1=0、right0=right1=Q | 同一两个 [0,Q] 整数初括号 |
| targets=[lower,upper] | rhs0=B·lower·Q²，rhs1=B·upper·Q² | lower、upper、A、B、Q 在该 inverse 内不变 |
| lhs=A·m·Q²+m³ | K=A·Q²；lhs=m·(K+m²) | 整数环的结合律与分配律；Python 任意精度整数，无新增舍入或 overflow 模式 |
| j=0 的中点、比较、分支 | left0/right0 与 rhs0 | 仍先处理 lower 目标 |
| j=1 的中点、比较、分支 | left1/right1 与 rhs1 | 随后处理 upper 目标；不读取或改动第一个括号 |
| 每轮 count(paired)、count(mid,2) | 入口检查剩余容量64/128；每轮 COUNTS+=1/2 | 固定菜单下容量归纳如下；没有提前把64轮计为完成 |
| 每根最终 left/right 及 lhs/high | 固定两个三元组逐一检查 | 原判据仍为 left≤真实根<right，right−left=1 |
| lo=left[0]、hi=right[1] | lo=left0、hi=right1 | 返回同一向外传播区间 |

两个分支使用的 middle 在各自中点计算后才比较；第二个 middle 不需要保留第一个值，因此局部变量复用不改变状态。以轮数为归纳参数，初括号相同、判据相同，故每轮后四个括号端点全部相同。恰走 64 轮后最终两个端点根括号、外包围返回值及最终比较结果也相同。主递推的每个 N 步由此归纳相同；reference() 与 trajectories() 全字不改。

## 容量前置与显式计数

在本固定菜单中，开始时 paired=mid=0；完整 inverse 结束后两者为 64k 与128k。interval_inverse_calls 本身仍用原 count 守卫且最多4092次，因此第 k+1 次 inverse 入口检查 64k+64≤261888、128k+128≤523776。前置成功后，第 r≤64 轮的精确值分别为64k+r、128k+2r，逐轮不超过原 CAPS。

每轮先加1/2再作两条比较，与 v1 在比较前 count 的顺序一致。没有把整个 inverse 的操作数在入口加64/128，也没有在工作墙钟中断前虚报随后 inverse 已完成。原 work() 仍在每个 inverse 入口、使用同一 START 和进程累计 CPU；未移出或重置资源守卫。

此容量等价是对冻结菜单从原初状态运行的证明。若外部任意改写 COUNTS 使其只剩不足64/128容量，v2 会比逐轮失败更早拒绝；本包不接纳这种外部可变计数器调用，也不声称对该非法状态的失败前缀逐字相同。函数不向外暴露可变 counters API。

每个完整 inverse 原来在64轮内调用128次 count→need，现改为一次合并 need；其余守卫不变。因此正常完整菜单的 checks 可少127×4092=519684，但 4092 steps、8184 endpoint roots、261888 paired rounds、523776 midpoint comparisons、16368 endpoint bracket comparisons 均不变。checks 从未被定义为数值比较总数。

## 未变边界

Q64 网格、strict high 判据、N=2..1024 全菜单、全部 N 步、零下界解释、Q96 reference 的96轮双判据、65-term Taylor 加原尾界、误差63705/(2097152N)、后像核验、八件产物、exclusive-create、manifest、所有 budget/rlimit/affinity/nice 实现都未改。唯一顶层标识变化是 SCHEMA v1→v2。

预算文件与 v1 全字相同，未选择新 CPU，未延长 work 或 sealing 界限，未重发原请求。没有从原 wall/CPU 比值推断调度、硬件或实现层面的历史根因。是否完成须由 ROOT 审后一次真实新版本运行及原始结果决定。
