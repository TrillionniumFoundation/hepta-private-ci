# 独立 readout 两块：实际原件只读验收

## 结论与身份

本轮独立只读验收通过，30,460 个检查全部为真。原科学作业 `1a2b5514aca-d253-3832d` 正常退出 0，完整且持久化 stdout 732 B、stderr 0 B；源码提交 `316842f40c4719b39180571e70905430775cbc4f`。独立复核作业 `1a2b55aaf18-d253-38582` 也正常退出 0，stdout 832 B、stderr 0 B。

原 RESULT 为 693,813 B，SHA256 `09736bd04544df4b206bdfe5630cf19c94d33550591ad2c3d35fa9b55d91c4f9`。本次复核副本与 root 直接读取的原 RESULT 完全同字。全部144个已发布 science/executor 清单成员（含相应清单）与运行前后副本同字。未更改科学源码、预算、任何结果或引用，未导入候选模型，未执行任何新 forward、native、FD、VJP、target 或 encoder 操作。

完整远端 journal 为 623,978,145 B，SHA256 `81d1265431a87107d415da2656e46a2a2de958d230ee8bf689bb392f41f015ad`。本次独立扫描了全部 9,849 帧、6,967 个 typed captures 和 2,882 个 events；逐份完整解析了受注册表约束的类型、NPY 原字、immutable bytes、Fraction，并与原 TYPED_READBACK 比较。每个实际调用的 request/return、父调用区间及 final index 都重新绑定；4,403 actual-returned、recorded、durable IDs 完全一致，无 open、pending、漏存返回或 logging error。单帧完整不被单独用来替代 GROUP_CLOSE、正常终态及原 archive 成功门。

## 差分检验的真实分辨率

这是两个独立参数块方向，每个方向使用 h=1/16、1/32 各一对中心差分，共四个比较。方向由同一次 base 的完整梯度归一化，仅作数值资格；不是训练提案或新数据选择。全部保存方向逐词与 g / sqrt(fsum(g_i*g_i)) 核同，解析方向内积按保存词重新计算。

| 参数块 | h | 保存解析值 | 保存值复算 central | 绝对误差 | min(signal)/bound |
|---|---:|---:|---:|---:|---:|
| readout_mix | 0.0625 | 1.372344291707823e-09 | 1.372343128025477e-09 | 1.16368234566158e-15 | 4069.403979 |
| readout_mix | 0.03125 | 1.372344291707823e-09 | 1.372347568917576e-09 | 3.277209752839046e-15 | 4069.403475 |
| readout_potentials | 0.0625 | 6.294282778747031e-10 | 6.294271770457271e-10 | 1.100828975945131e-15 | 2393.779600 |
| readout_potentials | 0.03125 | 6.294282778747031e-10 | 6.294289534025665e-10 | 6.755278634551198e-16 | 2393.783171 |

阈值保持 ATOL=2e-13、RTOL=1e-4，且两个信号的绝对值都必须达到 100×bound。最大绝对误差为 3.277209752839046e-15；mix 信号约为 bound 的 4069 倍，potentials 约为 2394 倍，四项的 error/bound 均小于0.01。本次消除了上轮联合方向中小块贡献可能被大块与总容差掩盖的具体问题，但不证明所有坐标、所有参数点或全 Jacobian；h与h/2仍是同一方向的两个步长，不能据此给全局收敛阶或 Hessian 界。

## 完整图、反向链和原生接口

九棵完整 dynamic 树对应 base 加八次试探，每棵21节点、20边。每次试探只改变一个 readout 块；二十个非 readout 块和另一个 readout 块保持原字。embedding、missing、encoded5、kernel、initial mode、qualification fee、全部节点的 boundary/active/age/escape、actor logits/policy/reach 与 innovation law 都逐字核同。八份原 frozen-graph 报告的 2,032 个比较逐项重建相等；另核八次 selected-block shift、kernel/fee 及168份固定M数组。实际 head 输出确实改变。跨 capture 的 Python `is` 身份不由 inert reader 虚构重建，相关对象复用结论仅保留原 producer 检查与源码证据；内容与关联身份则在本次独立核验。

唯一完整 tree pullback 为 `call_000702_return`。22块共829,263个梯度F64词的 dtype、shape、flatten一致性、最大绝对值、非零数及精确有理平方和均已保存；3144个新readout梯度词全部非零。反向链含20边、唯一Walsh initial与唯一input bridge；保存的direct + encoded embedding/missing 两条合并按原结合顺序逐字相等。这不赋予离散 missing 连续物理语义。

原生协议包含180次LINEARIZE、20次VJP、1次HELLO、1次QUIT，共202个真实原请求/返回。九个独立 objective 各绑定20次fresh LINEARIZE及其真实调用区间；VJP只引用正确的本次primal handle与摘要。基线20个primal与20个reverse记录的280个保存F64词，独立按原输入词解释为精确有理数重算，最大误差2.0096394566771494e-16。此280是已声明参考范围，不将其表述为180次LINEARIZE全部另做数学重算。

实际计量保持：9 dynamic/0 static、1完整reverse；180 rollout、2880 batched ticks（5760 row-tick examples）、189节点、378head examples、180 C0 forward/20 C0 reverse；807 native callbacks、200 C0 callbacks。全部4403 named调用与请求、返回、持久计量收敛。

## 时间、资源和完整归档

原科学工作44.826095450203866 s，封内档前47.308214250952005 s，outer53.90668840892613 s；user CPU40.913524 s、system CPU2.041425 s，最大RSS672388 KiB。原限制仍是600 s work、780 s child、900 s normal、450 CPU秒、3 GiB child AS、4 GiB normal memory、1CPU，以及原raw/两ZIP/盘门。本次只读审计自身57.28844185802154 s、user35.876430 s、system10.009431 s、最大RSS1050716 KiB，单列而不混入科学计量。

原group recorder执行332次fsync及332次整组readback，所有9849帧ACK；实际group fsync墙时2.5236966270022094 s，group readback/hash0.6479959259741008 s。pending arrays/content records均为0。计时层有嵌套，不能相加成总成本，也不能把全部wall-CPU差额归因给磁盘或调度。本轮不据此声称与另一任务是无干扰配对性能实验。

原science ZIP：650,453,400 B，SHA256 `bccdec25497fcffaaa7adf262f68b0aef0bcca77ed20d4e3f0dcaa2e2b79426e`，50成员。原outer ZIP：1,302,523,165 B，SHA256 `9470ff5327e1951134f439985e965daac543ed581db8a6ee3d8a4de14083fcb5`，207成员。

两层原归档均全流读取，逐成员与原清单核SHA、大小、CRC和EOF，整档SHA也独立核对。独立审计ZIP为5,729,447 B，SHA256 `afc2da2dceaf924e55371a6e7bbcaf18a8b81c1b77a93a338a6457fc308a7221`，44成员。已从同一固定file version经88个64KiB以内块完整转存，全部44成员本地CRC/SHA/大小再核；解压合计55,354,453 B。

中途共享目录曾真实ENOSPC，产生的零字节分块文件和错误记录保留。前68块不重取，后续从固定offset4,456,448续存到独立/tmp，再核整ZIP并完整复制回共享目录。该I/O错误不影响原科学或只读审计成功；最终交接未把未完整本地副本当成功。

## 保留的科学边界

本次目标仍为原冻结的连续head extension（STRENGTH=1/64），leaf anchor只固定一次，旧M固定。external CE是该固定M诊断，不是新的hard target风险；费用仍为声明的qualification fee而非实测校准tariff。未新增hard输出评分、训练、采用或泛化结论。actor/kernel在这些试探中不变，故不能将本结果记为另一个actor residual实验已通过。

完整原字证据、各capture身份、精确梯度统计、请求/返回及档案清单见HANDOFF.json和44成员审计ZIP。main integration v2保留独立新字节身份及缺失的HIA_LIVE原件范围，不由本科学结果追认产品Rust集成或main CI。
