# R4 v2：子进程目录准入的一行补正

## 结论与精确增量

T 在完整 v2 合同审阅中发现，已冻结但尚未取得科学运行准入的 a9c750305b5de7c32d6e363a76ac9a4ebc2629e4 包中，child 6b5649ab1c50ed4391d514d2690af17be3db9eb8 的 admit 第 232 行仍固定旧 v1 根。父进程的新请求位于 v2，故该后像会先在第 234 行拒绝路径；这项结论来自确定的文本分支，不是新实际失败记录。

新 child 147600cec2c1cc5e8715b62e00b661c53835643b 仅把上述 root 的末尾 v1 改成 v2，长度仍为 44,660 字节。逐行差分只有这一行，完整反向文本重建等于 6b5649 原文。original_model、prepare_lp、strict fraction、全部数值计算、选角和预算均没有变化。父源码仅同步 child SHA256；INPUT、闭包、启动器、PROCESS、cold 模板、stage 三件只同步传递的身份针，所有字节长度不变。

## 保留的证据与回归边界

原 R4 科学失败 job 1a299bcff98-d253-4e08、严格 parser 报错、48 梯度和 2304 收缩的实际前缀全部保留。原 a9c750 prepared 包也完整保留，不能使用其旧 PROCESS 进入科学运行。

focused 回归包 c57d7a31c394a0b018ccc0d544e824fddef1b635 保持原字；其中数值修复 child 快照仍是 6b5649，core 仍是 261a528。该固定回归有意调用 original_model 和 prepare_lp，不调用 admit，所以本次 root 常量变化不改变其受测函数。必须保留回归自身原真实终态及正常或失败输出；本文不预填回归成功。新科学继续要求 ROOT 接收原 focused 回归的完整正常结果。

这次静态身份核对共 140 项，包含一行前后像、完整来源针、请求正文、字节计量与所有 20 源闭包；它不是新子进程准入运行、求解器运行或模型正确性证明。作者没有调用 H、Python、solver、model、AST、compile 或 ref 写入。

## 精确未变范围

- 原始范数球心 677d；提议来源是未采用的 full93 acac6818；实际 H/S 比较参考是已接受的 partial quarter 129e5fc；三者不合并。
- 48 条完整 fresh F64 VJP、2304 新收缩、一次 LP/方向、三个固定 λ 和全部 288 原 κ 坐标完全保留。
- 数值修复仍只有内部正整数 n/1024 用 Fraction 构造、nominal radius 用规范 pair 输出；外部 canonical parser 未放宽。
- 工作 180 CPU / 240 wall、出版 189 / 250、CPU5、1 GiB、原文件帽和 512 MiB 总产物帽未改变。cold 仍须三份完整检查点、24 树与全部原门。
- 20 源共 538,851 字节；新 stage 仍 40 件 1,159,069 字节；运输 8 件 278,507 字节；453 次完整读取、60,468,517 字节。单纯身份变更没有额外科学工作。

## ROOT 的运输与实际状态

新的 stage 仍是 create-only 文件运输，不执行项目源码。若旧 v2 路径已存在，不能把 create-only stage 当可重放更新器；ROOT 应使用其已有明确前像/完整后像校验的 metadata 更新方式，并保留先前阶段回执。作者未探测远端状态，也未覆盖任何旧源或输出。新科学请求仍由 ROOT 独占并在完整 source/INPUT/PROCESS/peer 和 focused 回归正常接收后决定唯一提交；任何已经提交或未知的历史请求不得换正文重发。

当前 thetaF 仍为 null。本次仅修正执行前路径接线，不增加质量通过、科学成功、全局 NDU 优化或部署结论。
