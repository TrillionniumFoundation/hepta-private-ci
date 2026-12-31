# R13 事前协议：保存矩到实际联合字段，唯一两格式

状态：源码冻结待静审；本文件不记录任何新算术执行。逻辑请求固定为 hcsn-joint-rate-fano-compile-r13-20261231-v1。目录 tools/hcsn/joint_rate_fano_compile_20261231_r13。

## 对象与输入

只读取下列原件，按完整 bytes 与 SHA256 校验，执行结束重新校验：

| 输入 | 固定提交/路径 | 字节/SHA256 |
|---|---|---|
| R11 原始实际结果 | eec777cfa6d679a6033ea17908434021160e4180 / tools/hcsn/rate_variability_20261231_r11/run_v1/science/RESULTS.json | 179016 / 3adad43f9fd0fddd808657c9c45320b4ec0b6b6ef095cc9a9d2b4cdf06f8f3fa |
| 单调域与一次解析候选的保存算术 | 81bafa2625b6c22b1c9b244208f6ec66a258ef9e / tools/hcsn/rate_variability_20261231_r11/finite_inverse/monotone_fixed_box_20261231/run_v1/RESULTS.json | 597456 / 38028d60ff7bf162b5291ac9eeff89909b67d6df3bcf313ef1b6edaa4c27e30d |

精确核对 R11 的原 12 门、父原件的 10+6 门以及理想金融场身份。这里的金融场身份仅绑定原始矩所属对象；本请求不加载 FIELD.json，不导入或调用 R8/R11/R12 数值核。R12 的缺失大件不作输入、不恢复计算，预算失败和归档缺口仍保留。

## 完全冻结的候选与目标

按 F64、F32 顺序只消费父原件保存的两个实际 c：

- F64 小端字节 bc9025459ba2dbbf，c=−1944653033727023/4503599627370496；
- F32 小端字节 da14ddbe，c=−7244397/16777216。

两个 c 均为已保存解析提案的编码，本请求不再作 Newton、不选第二目标、不搜索其它编码。逐格式检查实际解码值、d=c−c0、其线段在原小域内以及各自已保存 C 残差；不能混用两种格式的界。

精确目标沿用父原件：r*=21/50，C*=saved_newton.normalized_target，F*=C*(1−r*/5)^2，h=1/5。C* 不使用显示小数。原理想场固定，只有两个字段 [c,s] 被编译；h 及金融参数不编辑。

由原 R11 的 query.ideal_intervals.r/z 取 active mean/其 c 导数包围。检查 beta=−c0−rho_old、保存 mean_cc_upper=2a/beta^3<22、a=17/20，再用 M=M0+Mc*d+[0,11d^2]。所有区间端点以 Exact Fraction 算术后向 Q192 外舍入。

按 M 中点提出 s=(1/r*−h)/mid(M)，编码并实际保存读回。F64 使用 <dd；F32 使用 <ff，允许经 binary64 提案转换但最终门只认读回字节。每个 c 前缀必须逐字节保留，实际 1≤s≤3/2。

## 固定 15 门与失败语义

1. 两输入固定身份及原 12+16 门；
2. 同一理想场/原小域内均值曲率；
3. 原精确 rate/Fano 目标不变；
4–6. F64 实际 c 字节与线段、正 mean/C/clock、实际 rate 与 Fano 两误差门；
7–9. F32 同样三个门；
10. 两份合格副本与受保护字节；
11. 全部固定调用/写入计数；
12. 输入执行前后不变；
13. 当前源码执行前后不变；
14. 真实资源与内层 20 秒；
15. 原始结果能够以有限大小运输。

F64 的 rate/Fano 绝对误差各≤1e−9；F32 各≤1e−7。门未过立即保留失败，不改目标、不放宽门、不增加候选。负均值/C、越域 c/s、错误输入/源 SHA、原门缺失、编码不匹配、保存/读回失败、超时与空间不足均拒绝。此前成功门和失败门原位保留；未到达的门不冒充通过。

先将已算 mean/C/中点/clock 提案与阶段写入检查点，再记录独立编码尝试，float/pack 成功后才记编码完成。这样转换异常或超时仍保留已完成提案。先写两个 PROPOSED 字段，二者均验收后才写两个 QUALIFIED 副本。每次写入先记 attempt，再记录 opened/written/fsynced/readback_verified；只有完整读回成功才增加 completion。失败前缀可包含已完成文件，但任何最终失败都撤销所有文件的整体准入。合格副本不是运行时部署，runtime_adopted 始终 false。

固定成功计数：2 输入读取尝试/2 完成、2 postflight hash 尝试/2 确认、2 格式尝试/2 完成、2 均值包围、2 观察包围、2 已算时钟提案、2 编码尝试/2 编码完成、4 参数文件写入尝试/4 完成、2 合格副本。新增 ODE/金融/field/forward/root/Newton/BP/GD/FD 调用均为 0。所有写入也算成本，不只报告最后两份副本。

## 资源、终止与原件

唯一执行使用 run_isolated.py，经明确的 SOURCE_MANIFEST.json 与固定提交入参验证后只启动一次 compile_saved.py。资源细节见 RESOURCE_CONTRACT_ZH.md：CPU0、父软 AS64 MiB+子硬 AS192 MiB，总并发软上限256 MiB；子20秒科学算术，父25秒不可忽略的默认 SIGALRM 覆盖整个执行/收集。此处不隐含 GPU、云时长或长实验。

输出由显式 provider/persistent-root 冻结映射限定：local 使用 /workspace/scratch/3c210f35677b，ROG 使用 /home/qian-qi/work/hcsn-audit-3c210f35677b，Colab 使用 /content/hcsn-audit-3c210f35677b，Kaggle 使用 /kaggle/working/hcsn-audit-3c210f35677b。根路径必须已存在且实际 resolve 后不改变，结果必须 resolve 在其内；实际 mountinfo 必须明确为非 tmpfs/ramfs。云会话的非RAM工作目录仍须正式 collect 成功后才能释放，不把虚拟机内文件误称长期持久化。目录已存在时只恢复原执行，不覆盖或重派。预检至少16 MiB可写。两个输入仅约0.78 MB，不物化6.8 MB FIELD。原始 RESULTS≤1 MiB，压缩运输≤49152 B；保存原件和四个实际字段后，包装器立即输出带 SHA 的数据运输。压缩对象只含结果数据，不隐藏执行代码。

成功须同时具有：原 RESULTS 15 门通过、编译器 exit0/终端通过、包装器源/输入/资源/完整原件运输通过、子进程已回收。exit0、文件名或一个格式过门都不能单独代表成功。未知启动只沿原身份恢复，科学失败不重跑。

本结果若成功，证明的是原固定理想场/旧局部域/构造目标下的一次保存数据编译。旧金融建场、R11求解和父曲率证明仍有历史成本；不构成通用训练、语义权重编辑或泛化优势。
