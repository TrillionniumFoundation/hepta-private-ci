# R349 E+ 完整保存数据独立复核

## 结论与范围

最终 checker V5 完成 14,718 / 14,718 检查；报告 complete=true，首错为空。原 H rog/1a2c5942701-49c7-1ddf7 返回0，full/durable/双EOF；无timeout、自动retry或child。完整 REPORT 1,024,884 B / 476c397628e546c66562320010823a20fd44a3e029c3c57ac5729151b2259210 已按16个固定version页全量取回；OWNER 11,699 B / 557b6fd4f36c105ac02ce9a71ee8300fac08bbef89b578b1c1f9e152eb0fe126 也完整读回。两件首末file_info一致。

这是对原科学归档的独立保存数据审计。没有重新采样、模型forward/backward、NDU逆函数、平方根/isqrt、科学候选import、provider分配或普通ref写入。只执行哈希/结构/原始索引计数/精确有理数比较/已保存平方根见证的整数平方核验。原P160逆和超越函数未重算，其范围依赖已审原字源码及完整保存entry/return接合。不能把这个checker当新的科学实验、训练收益或统计覆盖率估计。

## 完整性与身份

原 archive 是1,897,166 B / b5c273728e18be9c387f205d836871be9d868eedaa6d7418da4313fa1a917e98。Gzip完整EOF；tar 9,861,120 B，119成员，118 index记录逐件byte pin接合，尾部7,168零字节。所有成员内容和为9,765,771 B，两种“展开”口径明确区分。私有输入payload64件、bootstrap64件、科学source20件和36个独立input加原archive均接合；全部44个科学输出与科学RESULT前43件输出快照一致。原读取记录包含118个同FD读取和2个外部archive前后登记，不伪造后者不存在的opened字段。

最终审计owner原Python /usr/bin/python3.14，实际3.14.4，镜像7,477,160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。-I/-S/-B实际有效，七checker模块全部AST parse/compile-only后运行。七source、原archive及Python完整九字段metadata/hash首末相同，owner后核首错及later均空。owner与checker总读23,685,718 B，原128MiB总帽以内。没有声称完整Python传递依赖闭包。

## 事件、样本和固定政策

复核108个原raw u8文件、158,976个joint indices，所有长度/值域/直方图和144条两frozen critic矩记录逐字接合。训练freeze早于calibration，policy冻结早于真律打开；candidate仍是原max-lower，baseline仍是train已冻结的同一action，全部政策逐原件接合，没有新增选优或拟合。

新E+必须明确区别于旧E0：288旧scalar事件加24固定root指标，624个双侧指数项；有理上界624/20449=48/1573<1/32。每批条件iid与critic先冻结是假设，不由两个seed证明；跨批独立非所需。全部四批对六共同root概率区间交集，保持同一law。新增指标不是旧E0已经包含的结论；没有把真律概率用于缩带。旧terminal hull只是原字复用其E0有效包围。

## 全菜单接合

完整复核32新根endpoint entry/return、128条ROOT_AUDIT、48策略状态值、24配对状态、52传播和104个保存sqrt整数见证。每个sqrt仅核相邻整数上下平方不等式，没有调用新sqrt/isqrt。每条传播独立重建旧weighted/extreme、V3 normalized、V4 rectangle交集和全部dominance布尔值，保留有符号inverse斜率。same-action根仍传播不同child策略差，不置零；different-action保各自law/费用/clock。全部旧C9、C10、V4及新local/direct/paired交集完整重建，无空交、无删边界。

原科学Work=250,697，maxbits957，已保存原elapsed=1.118904689秒。原32次inverse/point-root/exact-backup，56×32=1792点根步骤均全接合。审计自身elapsed=0.192747344秒，仅此保存数据检查。

## 八根结果

以下小数仅显示，完整报告保存所有精确分子分母；接纳判断用精确有理数。所有八条新区间都完整包含原保存的真律gap包围（报告status='proved'的限定含义），并不是重算真律。

| seed | n | root | 新下端（显示） | 新上端（显示） | 符号 |
|---:|---:|---|---:|---:|---|
| 39001 | 64 | root.0 | 0.009009491959 | 0.045096092536 | 正 |
| 39001 | 64 | root.1 | 0.013027832965 | 0.050198031192 | 正 |
| 39001 | 4096 | root.0 | 0.011277878460 | 0.047313209819 | 正 |
| 39001 | 4096 | root.1 | 0.013027832965 | 0.050198031192 | 正 |
| 39002 | 64 | root.0 | -0.059652387189 | -0.034964769981 | 负 |
| 39002 | 64 | root.1 | 0.013027832965 | 0.050198031192 | 正 |
| 39002 | 4096 | root.0 | 0.011236906457 | 0.047246810708 | 正 |
| 39002 | 4096 | root.1 | 0.013027832965 | 0.050198031192 | 正 |

七条严格正，一条严格负；负对照39002/n64/root.0完整保留。root.1四行相同来自同一policy graph和四批联合事件的有效共享，不是四个独立统计成功。八个旧C10均负、旧V4与原负corner记录全部保留；本审计未覆盖或重写这些历史。

## checker修复历史

- Root原版：1673项通过后，cloud output名字已含output/却被再加前缀，KeyError。失败包1b054073a73d4bdc413ddd4dc33890767da61da2。
- V2：2062项通过后，将两种读取记录当同schema，KeyError opened。失败包f21074af84e6c63438d0392c4eb8541ceca1aed0。
- V3：9060项通过后，intersect对同一generator求max后再min而耗尽；这不是空数学交集。失败包077104510cd6d847998ee5ccc24b53f66d60baf4。
- V4：14710项中14709通过，最后严格空refutation比较把unwire产生的tuple与list相比。失败包5b5fa0520b7b5805d589441fe744090650f4280c。
- V5：只将该期望改为tuple，完整14718通过。最终 source046ecf16b346719cfce7211c3baf26b08ebe5da9；每版源、before/after、精确diff、intent、原START/status/双流和REPORT均不覆盖。四个失败与一个成功均为保存数据checker进程，科学重放始终0。

V4 REPORT传输一次SSH255 Broken pipe原响应完整保留；同path/同version的一次只读恢复成功，未重启任何进程。一次functions调用在新消息到达时dispatch前中断也记明，无H页已派。所有失误均归checker/运输，不归原候选科学。

## 未闭合的原件范围

ARCHIVE_RESULT.json原正文460,059 B / edb15cc7f0ed885ffe8304cdfe39a9226a20d6cd76bcea7a63c0a0d393314f7b没有被原artifact声明收取，现仅有原stdout pin。保持body_verified=false/not_reconstructed=true，无法借当前archive反推原postarchive cleanup完整状态。本审计没有重构、补写或重跑E+去取得它。未来artifact声明修正属于独立后继，不追认到历史。

原完整统计假设、真实有限合成任务范围和未标定adopt费用限制不变。当前结论是固定保存实验的独立原件与算术接合通过。
