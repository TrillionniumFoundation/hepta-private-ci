# 两处终止捷径的完整 C_K 已补全

唯一执行 exit0。原 iid17、iid60 的根 WAIT 都确实属于完整 C_K。本次复用原 BP4-first+最小动作编号规则，补原 ROOT_TERMINAL 捷径未计算的 Boolean 后缀。

| 世界 | 原捷径根动作 | 新根动作 | 两law闭包状态数 | 相对BP4的改动 |
|---|---:|---:|---:|---|
| iid17 | SUBMIT0=4 | WAIT=1 | 9 | s250: WAIT1→SUBMIT1=5 |
| iid60 | SUBMIT1=5 | WAIT=1 | 9 | s138: READ2→WAIT1 |

iid17 闭包：[0,4,17,43,101,205,250,251,369]。iid60 闭包：[0,4,18,62,138,282,581,582,583]。两law全图正支持相同，分别求得的根闭包也相同。各复用root的一行H，共16行尚缺真实H；本次没有执行捕获。

实际2次Boolean DP、1010状态更新、1378动作测试、686后继测试；4张原law图校验2276边。保存分数的1010次fixed-terminal argmax是读取/分类，不是新head。构造两条完整抽象policy，共1010个uint8词，闭包外保存BP4。

执行CPU0.639920632秒，wall1.238690471秒，RSS26724KiB。新Actor/head/H/native/solver/backward/valueDP/world/entropy/weight均0。

所选动作都有保存的非负单步包络优势，闭包完整，故可由有限DAG归纳继承两个固定law各自的根包络下界。没有计算新根数值，没有切换law混合回报、全状态或共享Q可行性结论。

旧99正支持确实包含两个被改根标签：iid17 row3980 λ=5454147311591369/95108980806186176；iid60 row5117 λ=7555833471408349/380435923224744704。旧terminal≥WAIT比较不能原样充当新WAIT标签的约束，因此旧证书不可直接重用；这不排除新的不可行证书。完整只读身份检查单独保存。

原2272数据及证明不修改；新的2288数据、16H捕获和权重求解尚未发生。冻结准备文件中的“尚未执行”是当时原历史记录，不为打包覆写。

关键SHA：protocol f01018717630835fece2f45700279d7510f5e31bb631130967b7945f535cda5b；RESULT 6560332d81f4fbc5d5e2bdb441c6ee91a2ef111fc1dc52768358f0f3e5948440；policy freeze d1612ca90fe14fbe5fa4307063a440de5b6e1585d0f73d428835514ad0e5b0ea；receipt e0e743dfe61d4e4c513c74746a472368dc4aa52dabab2583919c92bcd516ab6e。
