# R355 十六个固定初态候选：完整原件与独立保存数据审阅

## 结论与边界

原固定菜单完整执行，保存的数据、张量字节、候选来源、源/输入身份和实际调用计数一致。独立保存审阅分四组通过：元数据/布局 **6,829**，精确已存坐标与 RNE 算术 **1,409**，终端舍入 **212**，原 H 终态及 stdout 接合 **7**，合计 **8,457**。这不是重复执行科学程序。审阅侧模型、初始化器、forward/backward、NDU/root、native、优化器、抽样和新 H process 均为 0。

图像四个正方向的保存 NDU gain 为正，四个负方向为负。语音八个候选的原 NDU gain 均为 binary64 的零。全部十六行的 rigorous_gain_sign 原样为 null，没有选步长、选候选或采用。有限浮点观察不升级成严格实数增益、全局最优、独立测试集优势或生产资格。

本包公版只含报告、程序、源码身份与汇总统计。所有媒体、梯度坐标、初始化器/主体张量、完整私人 RESULT 和逐坐标核验结果均在独立私有证据包；不写入 Git。

## 1. 原件身份及恢复范围

| 原件 | 字节 | SHA256 |
| --- | ---: | --- |
| R355_PRIVATE_EVIDENCE.original.tar.gz | 8378820 | 981c31e385a9f9514ac68990e4f99c6e9f61b975226a8c33c3ade02f01f367e2 |
| 独立 OWNER_RESULT.original.json | 263526 | abaec19b9fd7ae49af5fdda1e6975bb52a2822356aa823336335cb6ccddccea0 |
| result/RESULT.json | 236034 | 199d549a9be128b9888b81a699629f849e8b9cf7db595fe1aaeee087c18c7e6b |
| R354 原 archive | 7402904 | 873237e32d8470c3f28d49008bb327afceffe5978a0aed0da5cd1cb7bf8ad9d0 |
| R354 RESULT | 167810 | 55d615b8f00c0b76730486935f3dbcd8008f4bb56f50267e5839cbb6b390fc8c |
| R354 TENSORS | 11610112 | 0eb5c1e5c8bd8562cfa589de854cb05df514380cd219e68a2b2401be06b8e062 |

archive 的固定 version 为 66306:44897837:8378820:1798606471434676084:1798606471434676084；OWNER_RESULT 的固定 version 为 66306:44897838:263526:1798606471504675630:1798606471504675630。128+5 个完整 binary 页逐页保存，块 SHA、offset、EOF、拼接整 SHA 与远端 file_info 首末相同。无读取失败、无旧科学重派。

安全读取所有 119 个常规 tar 成员：118 个原件正文合计 13,397,647 B，加 45,530 B 的 ARCHIVE_INDEX 得正文总计 13,443,177 B；tar 展开长度 13,537,280 B。索引逐件比对 bytes/SHA，拒绝路径逃逸、重复名及特殊成员。独立 OWNER_RESULT 在 tar 写完之后产生，已另外五页全取，未误称它在原 tar 内。

R354 Library 整包 15,474,555 B / 0f4de7d3c552f45597f68abc161c5b1ddda890d8b5853055670330bfa3f7bb72 经既有 Library 对象恢复；其原 archive 是嵌套成员。完整恢复并验证该 archive、原 RESULT/TENSORS；不是据 R355 摘要重建父梯度。R355 小 payload 的十四个 slice 均与原父 tensor descriptor、JSON 路径、offset、长度和原 bytes 全等。

H job 1a2c54cb797-49c7-1d41e 的独立只读 status 为 succeeded/exit0/full/durable，stdout 2543 B、stderr 0 B 均 EOF。stdout 与独立 OWNER_RESULT 的 archive/child/science 三个字段完整结构相同；owner 快照时间与最后 stdout 时间相差写入收口开销，不强求两个时间数值相同。

## 2. 已执行对象、固定菜单和完整成本范围

图像和语音仍是各自四样本的两个独立 reconstruction 经验目标，原 checkpoint 都是原 step100。每种使用同一个已保存 R354 零初始化器基线和同一原梯度；eta 为 1、1/4、1/16、1/64，正负两个方向各一次。十六候选都从该基线独立出发，不是十六次串行训练更新。

每个候选只复制 initializer W/b 两个张量。主体/输入投影/decoder 的 22 个原参数张量各模态首末字节相同；合计44个张量，逐候选 before/after 共704项参数身份比较通过。没有梯度重算、B、optimizer step，global RNG 保存身份相同。

| 原实际操作 | 数量 |
| --- | ---: |
| 模型 / initializer 构造 | 2 / 2 |
| 独立提案 / W-b copy | 16 / 32 |
| 原主体 F / initializer F | 16 / 16 |
| 原 NDU F / 标量二分步骤 | 16 / 1280 |
| body Linear / functional initializer Linear | 176 / 16 |
| 已知 body dense MAC | 39,632,896 |
| 已知 initializer dense MAC | 376,832 |
| 已知 dense MAC 合计 / bias add | 40,009,728 / 1,016,320 |
| 主体参数 hash 字节 | 50,920,704 |
| 新 B / native / optimizer / old-baseline F | 0 / 0 / 0 / 0 |

这些 MAC 从保存的实际 Linear 输入/权重尺寸独立重算。它们不包含 scan、逐元素非线性、NDU、格式化、I/O、参数复制/散列等全部机器成本，不能叫完整 paid work。原 science 1.211063651004224 s、max RSS 237112 KiB；OWNER_RESULT 快照 1.8819187689950923 s。原 owner 读 29,845,869 B、快照内写 11,508,848 B、archive member 回读 13,443,177 B，最终 receipt 自身写入在快照之后，不倒填进快照计数。

69 个成功科学输出完整，包括16 CASE JSON+tensor、16 PROPOSAL JSON+tensor，以及 STARTED/RUNTIME/PARENT_REFERENCES/JOURNAL/RESULT。33个独立 tensor frame、805个 descriptor 全部连续覆盖原二进制体；ref 按ID解析，不依赖 JSON 字段顺序。JOURNAL 是48个可连续解析的完整 JSON 对象，虽扩展名为 jsonl，不能把物理换行当记录边界。

运行使用原 matched_rog 比较前件：Python3.12.3、Torch2.9.1+cpu、NumPy2.3.5，单线程 profile 等九字段与父声明相同。readiness 不是版本资格；本审阅没有运行任何 cloud 探测。R354 未保留数学库/运行库全 ELF 身份，因此此处只证明原已接受解释器/profile 接合，不冒充全部库的逐字资格。

## 3. 梯度来源和十六行实际值

所有候选坐标精确等于 theta0 +/- eta G：基线 W/b 全0，eta 为二的负幂，已存坐标逐项有理检查无差异。原梯度 G 是 R354 保存的浮点 implicit gradient；未重求梯度。其精确平方和的近似十进制如下：

| 模态 | W 的平方范数 | bias 的平方范数 | 合计 | 基准 value 相邻间距 |
| --- | ---: | ---: | ---: | ---: |
| image | 1.4279747439441014e-8 | 5.601344373246053e-9 | 1.9881091812687069e-8 | 5.5511151231257827e-17 |
| speech | 2.1035446505673926e-20 | 2.7925959613077178e-18 | 2.8136314078133917e-18 | 2.7755575615628914e-17 |

下表的预测仅为已存梯度的线性项 eta*||G||²，不是实际候选值、不带 Hessian 余项界，也不把原浮点梯度升级成严格实数梯度。实际 gain 则从两个保存 value words 的精确有理差核得，等于原 gain word/JSON。

| 模态 | eta | 正向一阶预测 | 正向实际 gain | 负向实际 gain |
| --- | ---: | ---: | ---: | ---: |
| image | 1 | 1.9881091812687069e-08 | 1.9880957435880475e-08 | -1.9881226109852435e-08 |
| image | 0.25 | 4.9702729531717671e-09 | 4.9702645332772022e-09 | -4.970281297644874e-09 |
| image | 0.0625 | 1.2425682382929418e-09 | 1.2425677153871106e-09 | -1.2425688256101353e-09 |
| image | 0.015625 | 3.1064205957323545e-10 | 3.1064206762465574e-10 | -3.106421786469582e-10 |
| speech | 1 | 2.8136314078133917e-18 | 0 | 0 |
| speech | 0.25 | 7.0340785195334792e-19 | 0 | 0 |
| speech | 0.0625 | 1.7585196298833698e-19 | 0 | 0 |
| speech | 0.015625 | 4.3962990747084245e-20 | 0 | 0 |

图像八件的全部3136个 reconstruction 坐标以及全部四个 losses/terminal 坐标都与父本不同，原符号如表保留。encoded 原输入投影结果在十六件中均逐字未变，符合只改初态的合同。没有把图像正 gain 当成超过原均值等强基线的证据；本菜单没有新比较这些基线，更没有新增 holdout。

## 4. 语音零 gain 的直接保存证据

八件语音 reconstruction 均变化：每件16,210–16,379/16,384个 word 不同；loss 有1–4/4个 word 变化。eta1正向的最大 reconstruction 差 1.7916224059888464e-14，loss 最大差1.0842021724855044e-17；负向 loss 最大差1.1275702593849246e-17。然而全部八件的四个 terminal words、最终 value word 均与父本相同。

另以独立整数 RNE 检查父本和候选共72个 terminal 坐标、108个原运算：image 的 RN(-1/4-L)，speech 的 RN(-1/4-RN(L/2)) 均逐字等于保存 terminal。语音32个新坐标与父本未舍入量落在同一实际 terminal 舍入格内；最大未舍入 terminal 改变量为5.637851296924623e-18，检查域内距该格边界最小正余量为2.6020852139652106e-18。此步骤没有重新计算 reconstruction loss、NDU、逆H或模型。

语音最大 eta1 的线性预测为2.8136314078133917e-18，只是基准 value 相邻间距的0.10137175487829052倍；eta1/4、1/16、1/64约为0.02534294、0.00633573、0.00158393倍，均低于半格。这与保存的零差一致，但因没有实数有限步余项/根包围，不能据此证明真实增益恰为零或真正为正。直接已证事实是：输出微变，loss微变，原评分尺度在 terminal 处舍入到相同输入，原最终值也相同。

全部六对样本的初态在每个候选中均有非零差。eta1语音的 pair maxabs 范围6.601386104421181e-13–2.4195090375656036e-12；显式 summary Jacobian 最大7.471056505187187e-12，四样本各自 Frobenius平方1.3147154066046202e-21。图像 eta1对应最大4.085315284757189e-6、平方约8.924842117310588e-10。已从保存的 s/W 逐word核 RN(RN(s*RN(1-s))*W)；这没有重算 sigmoid，也没有 AD/FD。范数 reduction 只用预定保守舍入上界核查，不假称知道 Torch reduction 结合顺序。

因此输入敏感性已经出现，末端有效性在语音原尺度上仍未出现。这是信号强度及传播/浮点表达的具体限制，不能用“W非零”或“Jacobian非零”替代学习收益。

## 5. 目标与费用没有改写

原 image terminal=-.25-MSE，speech terminal=-.25-.5*MSE；均使用四等权 training 样本，固定原 Profile(1,.02,.005,.1,4,.02)，rate=0。没有把图像/语音像素相加，未声称同一四模态联合law，也未从 actor 随意改概率或效用参数。

原实验 rate=0 的目标没有将全部真实 encoder/body/decoder/运行成本换算成效用扣款；审阅仅报告实际操作与时间。因此不能从这16行声称全成本净优势或任意调费用后的最优控制。后继必须保留同尺度和固定费用声明，不通过增大质量权重、缩小常数基准或改风险偏好制造数值收益。

## 6. 纯初态自主演化目标尚有的接口差距

content_initial_state_v1/bridge.py 的 media_forward 先从 raw 得 summary 和初态，随后仍把同一个 raw 传给原 model。HCSNImage 对28行完整序列做 input_projection；HCSNSpeech 对64个完整帧做同一过程，再取各样本最后有效帧状态。HCSNStem 每步仍读当前输入；上层输入也依赖下层当前输出。当前闭合的是“内容相关初态 + 原外部驱动序列 + 原body/decoder + 原NDU”，不是“仅压缩初态、随后无外部内容输入”的新架构。

原 block 的自身线性状态传播含 exp(-.75 dt)、exp(-lam dt)，dt>=.05、lam>=.5；长序列可能削弱初态直接影响。但上层驱动依赖下层，不能只取一个对角衰减因子解释全导数；原件未存全系数序列，本审阅不补造其因果数值。实际可引用的是保存梯度量级、端点字节差和舍入层级。

独立 CONTEXT_STATE_NEXT_ZH.md 给出持久context状态与真正压缩初态的不同合同，仅为SOURCE_ONLY设计，不把包一层API当架构完成，也不执行新模型。

## 7. 原始停止、首错和审阅范围

原 science、owner 的 first_error 为 null、cleanup空；原H完整成功。另保留审阅器/封包器自身三次格式停止：一是把含索引119成员的正文总量错同不含索引118原件总量比较；二是误猜父 Library 展开布局。前两次原报告、脚本、tool receipt 均不覆盖；第三次为封包末尾将 metadata audit 的嵌套 pin 当成平铺 bytes/sha256 的 KeyError，已保留完整初版包和 traceback，并由独立续接程序 969 项全通过核完其全部208成员、原118件及审阅输入。原科学和已完成8457项审阅均未重跑，之后按真实索引/嵌套archive继续。没有任何科学重跑或数据修复。

SOURCE_SCOPE.json 逐路径列出21个Python文件的原身份与全文范围；两个video pinned upstream文件与已全文读的相同父文件逐字接合。16个原科学源与冻结父件相同。其他text/video/regression定义在本次没有forward，不能从读源或AST误称它们本轮执行。所有源、输入和私有张量的最终只读身份再次接合；完整检查原件保存在私有证据包。

结论限于这一次固定、训练样本、CPU binary64、两独立重建目标的16候选及其保存证据。
