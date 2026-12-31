# R372 native-head Colab v3：独立保存数据同行审计

## 主要结论

已预冻结独立审计源码及 58 份原输入身份，并仅执行一次标准库保存数据审计。结果为 **4,265 / 4,265 检查通过，0 不一致、0 异常、0 cleanup error**。270 项 binary64 中点单元检查、24 份保存 joint-law/risk/root-bracket 记录、6 份完整梯度 law、90 个实际序列化参数位移与严格增益证书均接合。

原 normal Colab 请求确为 `COLLECTED` 且释放回执为 `released`。原科学一次执行 12 个 native forward / 704 ticks；全部 90 个 head 参数改变，body 前 806 字节不变。保存证书给出的 native 实际头更新增益下界约为 **6.6419418049818411880e-5 > 0**；保存实际 native logits 对应的直接风险差区间约为 **6.9322197956770910831e-5**，严格下端为正。

这是固定输入、固定已保存 features、固定共同 payoff/law 和一次 head 更新的结果。审计没有重新执行 native、模型、NDU/root 搜索、平方根、采样、负例、编译器或 provider。它不证明全 body/encoder 学习、语义质量、未见数据泛化或全局参数最优。

## 冻结、执行与完整性

审计 SOURCE_ONLY 原包：Git blob `289199168b4cb9f3e357e16657165c19872a6c9a`，97,853 B / SHA256 `46b95c1972a138176469952fcf10c8a04013601ec96c54beaf2013844d5a6dcd`，11 件，完整 create/fetch 回核。SOURCE_FREEZE 3,358 B / `02ec136d7be33f7b00d11b54247c256578131a3aa189873efab43e27ce5d6c9b`。INPUT_FREEZE 26,228 B / `4e4c75a742613d1115c2ef5903282d070bd961f7f22c0ace05e3a90aed9e3c9d`，58 件合计 5,159,094 B。

唯一审计执行由 `source/execute_saved_once.py` 启动本地隔离 Python 子进程。外层 90 秒，审计正常合作门 60 秒，100,000 check、64 MiB read、单输入 4 MiB、ZIP 展开 16 MiB 固定帽。实际审计 0.4657196309999563 秒，owner 0.731382007999855 秒，exit 0；实际 read 10,491,272 B。处理 1,541 个规范约分 rational record，最大 15,223 bit。完整 stdout 402 B、stderr 0 B。输入 58 件和审计源 9 件的九字段身份与 SHA 前后一致。

准备中一次工具端 JavaScript 语法错误发生在 dispatch 前，保留在 PREPARATION_EVENTS；其不是科学执行。审计没有试跑、调阈值或按结果重选菜单。交付阶段另做 213 项保存回执/源身份接合；该动作不重复 4,265 项数学审计。

| 审计原件 | 字节 | SHA256 |
|---|---:|---|
| CHECKS.json | 1394208 | a03aaca2b22243db8399e5f6039ff9689d5e1e7c4dd4d5d7bdbaea4a481498e5 |
| RESULT.json | 79522 | d3819ee5102e1b95faa5c62708795923a25fa188f339fbd99103ff2a5df6085a |
| FINAL.json | 400 | 91f6bfe6a28bccf6e8751387ba0de1446c84109586dc7463f5e79cc7d07000e6 |
| execution OWNER_RESULT.json | 867 | 309074417fbbea5fdb8d438146ed3c5893130ea2f4af793c87830bb2c6024184 |
| stdout.bin | 402 | 3c6d430254397ce3b033e4224b05dd405a5332da8e0367b4c08ef01af52588b5 |
| stderr.bin | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |

FINAL 与最后实际 stdout 都绑定 CHECKS、RESULT 的全部字节，stdout 还绑定 FINAL。审计没有仅凭结果内部的 planned-complete 字段确认完成。完整参数、fixtures、H 控制与原始传输回执保存在私有档案；公开包只发布审计源码、文件 pin、结论以及去掉 actual/expected 原值的逐项审计索引。

## binary64、serialized Delta 与 native 接口

真实 QVI 源 `hcsn_qvi.rs` 为 18,313 B / `dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28`。166 参数中的 `[0,76)` 为 body，W 为 `[76,156)`，bias 为 `[156,166)`。head flatten 为 `10*j+o`，即 feature-major 的 80 W 加 10 bias。`Model::step` 不读 head 参数，故固定 body 与输入时没有 head→state 反馈；保存前后 8 维 features 的实际 f64 words 也逐个相同。

原 readout 先置 bias，再按 8 项依次 add(mul)。本审计没有用通常编译选项推定不融合；它使用真实保存 native logits 与精确 lifted ideal affine logits 的差构造 endpoint bridge，因而不依赖对编译器 FMA 的未经验证假设。

更新原顺序为 `g64=RNE(ghat)`、`step64=RNE(g64/128)`、`theta1=RNE(theta0+step64)`。独立检查器不调用原 RNE 函数，也不生成新的 rounded 候选，而是把保存的有限 f64 word 精确提升为有理数，用相邻 word 的中点 Voronoi 区间与偶数尾位判定该 word 是否是正确 RNE。90 次梯度转换、90 次乘法和 90 次加法全部接合。此菜单中实际中点 ties 和 zero words 均为 0；不能扩称已实际资格全部 tie、subnormal、signed-zero 或 NaN 分支。

证书使用的是未舍入的 ghat/e 和真正写入 AFTER.hcsnq 后读回的 `Delta=lift(theta1)-lift(theta0)`。90 个更新参数的序列化布局、old/new bits、运算顺序、source/checkpoint pins 全部接合；没有用理想 `eta*ghat` 代替实际 Delta。

## 完整共同 law、平方括区间与梯度

每个条件样本有 5 个正平方归一化二元概率对：一个 latent gate，两个 gate 分支各有两个条件二元输出。完整共同 law 是对 latent 的同一混合后得到的 4 原子分布。固定标签 00，payoff 为 `[0,-1/2,-1/2,-1]`；beta=1/8、Delta=1、cost=0、外层 H 为 identity。不能从单独边际自动推定这个 joint law，亦不能把它称为真实多模态生成任务的外部效用。

独立审计用直接乘积法则重建保存的 atom 质量与 dq，逐项核正质量、和为 1、dq 和为 0、均值、二阶矩、方差、均值导数和方差导数。不是只比较原程序报告的 PASS。前/后 ideal/native 共 24 law；其中 6 份 before ideal law 的完整梯度独立接合。

保存的 `inverse_root_interval=[lo,hi]` 针对 `1/sqrt(1+variance)`。审计仅作整数/有理数平方验证：`lo^2*d<=1<=hi^2*d`、固定 2^-128 网格、相邻上端以及下一网格的严格不等式。不重新搜索根、不求 sqrt，也不导入候选。由保存括区间单调推出的 risk 区间全部与原字相等；risk/gradient 的上下端和六条件等权平均均完整保留。

## 增益证书的独立接合

证书核验的是实际固定 head 位移的充分下界

`B_head = ghat dot Delta - sum(e_i*abs(Delta_i)) - (L/2)*||Delta||^2`，

再减前后 native/ideal logits 的统一 endpoint 误差，得到 B_native。L 使用源证明的全局曲率常数和保存 features 的精确 dyadic 范数；审计逐式接合源中的系数、维度与取 max/平均的不同口径。

| 保存量（下列为精确有理数的十进制显示） | 数值 |
|---|---:|
| L | 10.69751836265447255725 |
| 未采用的 weighted alternative | 8.28839447458640753654 |
| 实际 Delta 平方范数 | 5.41530746922205767095e-7 |
| ghat dot Delta | 6.93159356060391130275e-5 |
| 梯度区间误差罚项 | 1.14127258066719404574e-45 |
| 二次曲率罚项 | 2.89651755457114409590e-6 |
| B_head | 6.64194180514679689316e-5 |
| 前后平均 logit L1 偏差之和 | 6.21009713429675646508e-15 |
| 17/64 endpoint 罚项 | 1.64955705129757593604e-15 |
| **B_native** | **6.64194180498184118803e-5** |
| 直接 native gain 区间下端 | 6.9322197956770910831146425903244e-5 |
| 直接 native gain 区间上端 | 6.9322197956770910831146425903245e-5 |

这些十进制只为阅读；原分子/分母和严格符号在私有 RESULT/CHECKS/CERTIFICATE 保留。没有把显示小数的相等误当成区间宽度为零。全部 six-case 权重为 1/6；输入中 0/2 与 1/3 分别重复，只有 4 个唯一输入，所以其有效质量为 1/3、1/3、1/6、1/6，不能称 6 个独立样本或新 holdout。

## normal provider、构建与保存原件

本次原请求 `ndu-r372-native-head-v21-282018-colab-v3`，account tomas，adapter job `a3136557-1419-4eab-8379-a62c22087590`。完整正常执行/收集回执中 state=COLLECTED、compute_succeeded=true、原 owned runtime/kernel 与 endpoint/key 接合、submit_attempts=1、run/observation 均 cloud_execution_stopped=true，release effect=confirmed，release receipt phase=released。两份 plan/inspect_before 原件恰好同字，报告按重复来源保留，不当成两份独立观测。

15 个 transport 产物与 14 个 science 原件共 29 件完整恢复；7 个固定 ZIP 槽中只有 part000 非空，725,146 B / `0808974e28e8fc7cd67c641dfdf5db874d8e0fe1a9ea4ce5620d1230ea305939`，完整 14 文件展开为 1,617,451 B。4 个 CLI 原回执、原 frozen input archive 及 root materialization 另列在输入清单中。6 次只读传输错误保留，未发生科学重派。

源码/fixtures 共 19 件的完整 pin 与 input archive 接合。使用的是常规 strip 后 ELF：1,312,880 B / `24552ebf6560f165369acdf05eda340c7fe446a9d39072e5dd9a5264b54dbd02`。审计核 ELF header、entry、没有 interpreter、4 个 LOAD 段及已保存的允许节表定位变化掩码哈希。原未 strip 的 5,556,496 B 大 binary 本轮没有恢复；其来源只能引用完整 parent build receipt，不能写成审计亲自重编或恢复。

原 actual Python 是 3.13.18；CPU600 子进程实际 AS 16 GiB、CPU 550/560 秒、FSIZE 4 MiB、affinity=[0]、cgroup_enforced=false。不能将这些写成 2 GiB cgroup 或整组 CPU quota。science elapsed=0.2608005659999435 秒，outer elapsed=0.5391374000000724 秒。原 16 负例记录全部保留并核其身份/消息；本审计未重复执行负例。源主证明较早写 14 负例，而版本化 OWNER_V2_ADDENDUM 和实际菜单明确为 16，未静默改写旧文字。

## 交付与结论边界

公开 peer 提供完整审计 source、冻结输入身份、报告、实际统计和所有 4,265 行的 name/pass/actual-pin/expected-pin 索引。私有完整档案保留 58 输入原件、全 CHECKS 的实际值/预期值、RESULT 的全部精确参数位移、原控制面回执及最终 stdout/FINAL/owner。没有将原始控制 nonce 或模型/媒体正文送入普通 Git ref。

这次证据闭合的是：**同一真实 native body 的固定特征 → 完整 joint conditional law 的精确梯度 → 一次实际 90 参数 head 更新 → 序列化/浮点端点误差 → 固定目标严格正增益 → 正常 Colab 收集与释放**。HIA 178 模块的 raw/composition 原资格、全模型端到端学习、实际多模态 decoder 质量与全计算成本目标仍是各自独立范围，未被本证据替代。
