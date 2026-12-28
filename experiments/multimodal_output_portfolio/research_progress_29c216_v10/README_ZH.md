# V10：两臂 hard-output 实际结果与执行环境恢复

本提交保存一次已完成的同起点 Joint / Direct 实验，更新原44项主阻断账本，并恢复中断时已取得的 HIA 原服务返回。原V9为 `6e7f19da3b565b3c1f49ee3b86a7e0e6e7215da2`，没有重新训练来恢复结果。

## 已完成的实际实验

作业 `1a2b9edeecc-49c7-1bbb` 正常退出0，完整 stdout740B、stderr0，约617.615秒。两个独立臂均从相同58数组 BEFORE 开始，原目标、law、费用、下界定义与预声明一步1/16保持相同；Direct使用固定mask15，三个控制块冻结。

| 指标 | BEFORE | AFTER |
| --- | ---: | ---: |
| Joint lower NDU | 0.6723243624628412 | 0.6780078190150132 |
| Joint hard recursive NDU | 0.7401673022938778 | 0.7523479796667402 |
| Joint hard external CE | 0.8021760374608686 | 0.8098351156902157 |
| Direct lower static15 | 0.7361543844615598 | 0.7369651979474998 |
| Direct hard static15 CE | 0.8158459994477358 | 0.8171344010044232 |

Joint本臂真实输出效用改善，但相同external CE仍比独立Direct低 **0.007299285314207538**。Joint更新后若改用固定static15，其保存值比Direct高0.000012661930113178066；这只是另一项预保存诊断，不能替换动态策略的主比较。两条数据是已暴露开发输入，未成为泛化证据。没有自动采用权重。

## 本次验收范围

两臂各自的producer/完整reader/归档步骤均实际成功。根完整传回并逐字核对了控制原ZIP的223个成员、186个源payload、原run identity、完整normal两流以及两个RESULT与对照。控制ZIP的gzip在本提交中，可逐字还原2,639,403B原ZIP，SHA256 `f4426396c69cba022613ba689aa7e9369a313da849288eeae190c411abb518e1`。

完整科学ZIP仍保留在ROG：Joint328,893,097B，Direct134,623,594B，路径与SHA在原RECEIPT中。新的独立完整科学归档验收正在准备，**本提交不预填该验收PASS**。将大档保留在同一受权计算主机上进行完整独立读取，不缩减科学记录或重跑模型。

成功路径原计数为4732个Recorder请求/返回、640个真实hard payload、40个lower provider与200个inner返回；Joint有32次LINEARIZE、8次VJP及HELLO/QUIT，共42命令/返回。后续独立reader须从原件检查这些数量与接线，不能只认可作者摘要。

## 执行环境恢复

连接恢复后原本地工作文件系统不在。已从GitHub精确恢复V9，从ROG原CONTROL档恢复完整冻结源；187个源文件含manifest重新绑定原MF `aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe`。Git使用环境预设信任CA恢复TLS验证，没有关闭证书校验。

HIA已执行批次沿原job/request恢复。保存缓存的initial和last response保持原字；重新序列化的request明确标为semantic recovery，不冒称原始文件字节。无法从缓存取回的中间poll没有伪造。未发布文稿的重新写入使用新recovery revision。

## 持续推进的主问题

真正的多步控制须消费parent400/current raw，并保留完整forward/adjoint、逐层费用、Stop与state-dependent ψ链。固定payoff上的继续控制已被严格Stop-gap排除，增加优化轮数不能修复该建模问题。剩余HIA批次及全4512调用/3760组成边验收、可见critic误差、新冻结任务、encoder/骨干训练和完整生产集成继续保持开放。没有创建周期续研任务，没有以实验运行时长声称20小时连续研究。
