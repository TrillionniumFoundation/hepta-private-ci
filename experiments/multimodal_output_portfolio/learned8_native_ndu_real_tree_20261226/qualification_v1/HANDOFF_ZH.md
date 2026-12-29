# Learned8 全 NDU 最小资格闭包：冻结交接

源码与执行器已经完整物化；本轮只有 103 个 Python 的 AST/compile 和原字转运，科学调用为 0。父代理完成源码审阅、Git 发布及实际 publication/input 绑定后，才能以唯一 normal key 启动。

## 数值矩阵和来源

固定原 428 成功作业中两条 train 输入、原 20 块 owner、21 路已保存 G/M 与 native 二进制。新 owner 加 3144 个 learned readout 词，共 22 块 829263 词。零 mix 新树对比原保存树各对应词，不重建或重算旧树，不调用旧 C0；新非零 mix 基线只建立一次固定叶扩展 anchor/coefficient。其后同一联合参数与 embedding 方向，以 h=2^-13、h/2=2^-14 得到四棵扰动树。总计 6 dynamic + 1 same-owner static，1 次 native cotangent 与 1 次完整物理 VJP，2 项中心差分。完整 head 叶条只附加一次；完整 state carry 汇总后仅一次 initial 和 input 反传，直接 embedding/missing 条各加一次。

同一切向的两个步长仅检验局部链式合并，不能给全 Jacobian/Hessian 界，块贡献可能相互抵消。missing 保持离散原字，不做 whole-tree FD。

## 目标与结论边界

这是保存的连续叶扩展加原 native recursive NDU 的连接资格。M 固定，external CE 对新 head/readout 的形式导数为 0，不能称实际硬风险梯度。静态 M 仅按原 dynamic root 与少一单位费用作 exp(-4/2000) 转换，属于单列 F64 诊断，未重评分硬输出。根初值附费沿旧明确 qualification tariff；没有把未校准价格称为真实计算成本。新 learned8 影响 head，原 actor/kernel 仍只消费 first8 boundary，因此本包不声称新 readout 已控制 routing。根的新 actor_mass 实验不混入本轮。

## 固定费用和保存计数

49 类 2985 次正常调用；120 rollouts、1920 batched ticks、127 nodes/254 rows，50 个 C0 batch =100 LINEARIZE，10 个反传 batch =20 VJP；HELLO/QUIT 各 1。旧 native 二进制仅原字复制，不编译。630 snapshots，4680 captures +1922 events=6602 frames。失败/拒绝另外按实际记录，不改为零。输入 loader 的原构造器属于可见 admission 工作，并非零运算。

Group V4 只用于纯研究计算；append、actual return、recorded 与 durable frontier 分开。最终必须完整 flush/close、4680 typed 全读回、31 类精确 allowlist/4096-bit 整数与 Fraction 门、逐请求/返回及计数一致，再加正常终态和两层归档。不会继承旧逐 tick 或 native callback 的单次 durable 语义。

## 资源与启动

ROG 锁定 Python 3.14.4/NumPy 2.3.5。work600s、child780s、normal900s；CPU450s、child AS3GiB、normal1CPU/4GiB/nice15/各线程1；raw1.5GiB、science ZIP2GiB、outer ZIP4GiB、启动前7GiB盘门。完整 typed readback 包含在600s内。这是工程上限，不保证届时完成；不自动重试，不扩大矩阵。

旧 428 原档/源/真正捕获名已绑定：树 call_000015_return，objective call_000434_return。旧帧使用原 reader 的独立 alias，只读 inert projection，绝不由新 HN4GC04 reader 追认旧格式。Pure8 完整原 ZIP 已经由正常工具通道从 desktop 原字转存 ROG，4540890 B/SHA e09f39abec1896d462d25945235fc8e985728f070ce6b5088876733b0053301c；只解传输 gzip，未解原 ZIP 成员或执行资格。

实际启动仅填 metadata/NORMAL_START_template.json 中 commit、publication SHA、input SHA 三处。publication/input 先 create-only 写入并逐字回读；发布与科学授权均由 root 给出。当前模板仍为未授权，未创建实际科学输出。
