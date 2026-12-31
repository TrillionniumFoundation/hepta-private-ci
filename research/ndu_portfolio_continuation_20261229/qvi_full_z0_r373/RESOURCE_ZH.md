# 资源与费用

状态SOURCE_ONLY，0 compiler/candidate/model/NDU/provider/H运行。

成功路径固定：Model::decode一次（原PhaseFields构造）；12 reference forward +24 typed forward；36 initial_state、2112原Model::step、36末端readout；104 checkpoint/resume。5无效begin在initial_state前拒绝。

begin实际复制5N输入words并Clone完整Model；checkpoint复制400state、累计4、event8、diagnostics2和全部已存trace；resume为move和计数不变量核。不能把这些复制/内存/IO成本记0，也不记成额外物理tick。整个菜单的实际墙钟/CPU/读写由未来owner真实记录。

原word证据正常上界不是估计：16,577,568B，268records；最大group3,495,176B。源内写前hard-cap：每group4MiB、全部group24MiB；RESULT/FINAL各512KiB，独立终态预留1MiB。失败prefix按尝试字节预扣，不能侵入final预留。

未来外层应另限stdout/stderr各64KiB，owner receipt及身份索引各512KiB。全部普通/终态输出上界26.125MiB；若无损导出并预留header，28MiB或7×4MiB transport slots足够。此包未制作/执行新的normal CPU600 wrapper，不能把容量分析当provider资格。

候选正常路线：1CPU，科学480s、收口550s、外层600s；具体AS/CPU/FSIZE/cgroup只以正常profile当次attestation为准。内层不提高继承hardlimit。编译阶段独立；compiler和新binary身份待Root真实绑定，不填未来SHA。未编译binary是否≤4MiB也待实际观察；如需常规strip，要独立保前像/LOAD identity回执。

外层必须按固定SOURCE_FREEZE核4个运行源码，核private两输入与真实binary首末完整SHA/metadata；独立保最终receipt为正常artifact。收齐完整GROUP12/RESULT/FINAL、双流与exit0后才可接纳。预算耗尽允许保prefix并拒绝，不能增时或择组重跑。
