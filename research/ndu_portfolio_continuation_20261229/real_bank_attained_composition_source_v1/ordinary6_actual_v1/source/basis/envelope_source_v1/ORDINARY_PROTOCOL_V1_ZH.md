# 终值包络 ordinary8 协议 V1

状态 SOURCE_ONLY；本文件不是执行收据。AST/import/fixture/h1/graph/test/model/provider/ref 均为 0。
入口为 MODULE_UNITTEST test_terminal_envelope.TerminalEnvelopeTests，精确十个有序 roots 见 ORDINARY_BINDING_V1.json。
不增加 main guard、runner、oracle、mock、模型或旧套件重跑。普通测试共八方法，按编号顺序共享一个正预算 Work。

## 固定数据与一次成功链

完整保留父 synthetic_inputs.py；新 envelope_inputs.py 只构造明确标记 SYNTHETIC_ORDINARY 的保存字节。
图像两分量仍是 0 和 1、共同 target=1/2；语音是 -1 和 +1/2、共同 target=0，旧归一化仍除以 4。
第二分量语音逐字改为 F32 +1/2，并将原质量行 loss 严格改为 1/16；由旧准入重新读回，不伪造模型执行。
共同 slot=35、progress=(0,2,2,0)、tail_mode=True；因此当前续行恰有一个真实 WAIT。
这些是有限算术夹具，不是现存真实双输出银行、共同四模态语义或 owner 授权。

setUpClass 只准备一次原 family、一次原 shared N32 table，再调用一次 solve_joint。
表构建恰为原 33 个 h1；两次扫描分别产生 EnvelopeEvidence 和原 PointEvidence，各含完整 2478 节点、
7844 service 和 2415 TAIL；每扫描 45813 个真实区间查询含当前 WAIT，合计 91626。
全部已返回 h1/interval/counter 原件沿父实现保留；两个扫描均不得新增 h1。
成功后原 point_attempts=2、cover_events=0、Journal=27 件；未为负案例创建第三扫描。

## 八方法覆盖

1. 四 mask 的精确 k 为 Q/2、Q/2、(Q+1)/3、(3Q+1)/7；所选共同权重使用完整 Q=2^127。
2. 原 33 h1 累计、两个独立名义结果、同 Work、不同 off-path 终值、完整两图政策。
3. 实际 slot35 WAIT、同一完整路径/终值、两个向上取整修正、P256 单位及联合 gap。
4. 两图所有变动 signed words/政策/子版本、全部查询和索引、原 0..36 的 P/S 表逐项读回比较。
5. 七个有界私有整数案例：flat、左右截断、相邻格点 tie、单点区间、负二次项拒绝、平坦非零线性项拒绝。
   它们共一个新 Meter，真实调用 _quadratic 七次、五返回两拒绝；原异常保为 primary/secondary 和完整有限记录。
6. 三次公开前置拒绝：同 Journal 重做、错版本、错 session；每次原 102400 保留收费，不改变 Journal/point 次数。
7. 单独零预算 Work：0 成功单位、98304 attempted 单位，不进入任一图。
8. 最后在已返回的真实对象上直接调用 bind_path，令原 Work 在 path_slot 预留后截止；
   一个实际 WAIT 行已局部返回但外层不得返回，原 exception、局部行、同 Work 与旧 Journal 均保留。
   这不是公开 solve_joint 最终返回门的额外故障执行，也不撤销此前已经交付的旧 JointEvidence。

## 费用、时限与原件

正常两扫描完整源账 87699697；三拒绝 307200、scalar entry 98304+7*2048、
late entry 98304+256，总正 Work 上界 88218097 < 原 100000000。预算不清零、不退还。
所有新生产操作复用父闭集 kind；逻辑预留不是 CPU 时间、物理资源费或 owner 动作费用。
测试断言/原字比较/输出是另计的实际 host 工作，受外层实际时限和内存约束，不称零成本。
原 Work 300 秒绝对截止和一线程不变；普通外层仍 20 秒科学/5 秒清理/45 秒总、AS512MiB、单 CPU。
source-only 不保证在原外层期限内成功；失败不得更改门迎合结果或自动重跑。

stdout 完整保留 h1 aggregate≤262144 B、grid≤65536 B、selector≤65536 B；
setup≤32768 B、七 scalar 原记录≤32768 B、final≤49152 B，六个有界标签/换行合计≤512 B。
正常结构上界 508416 B < 原单流524288 B；emit 对每件和累计设同一硬门，不截断原件。
构表中断时打印已存在的完整 h1 raw 及当前 Problem/Solution/counter/error 前缀；
未知失败文本若越界，保留失败/进程内 pending，不能宣称完整交付，也不增加输出帽。
完整两个图 Journal 仅在该进程内逐字比对；full_graph_journal_delivered=false，不称完整科学归档。
除原两个 numeric 元数据截断拒绝外，不添数值参考或蒙特卡洛。已接受的数学证明承担连续域界。

## 接受与实际范围

新生产六件 595 行保持 ROOT 42d515362a1be2dc42cb68945a418ef4c8e88c01 审阅原字。
父 shared241 全文保留，父八方法不递归执行；新源码/测试身份与全闭包由随后 Runtime 显式绑定。
完整 source/input/ZIP 容量须另做精确静态准备，不能沿旧输入帽静默物化更大集合。
只有 Runtime 可在 ROOT 接受后对本固定八方法作一次匹配执行和 Git ref 发布。
通过范围仍是声明图、保存字节、原参数和这组普通性质；真实银行、owner 整条准入、自然校准、
未来条件律覆盖、在线预付费和全神经参数训练均不由这些 ordinary 结果证明。
