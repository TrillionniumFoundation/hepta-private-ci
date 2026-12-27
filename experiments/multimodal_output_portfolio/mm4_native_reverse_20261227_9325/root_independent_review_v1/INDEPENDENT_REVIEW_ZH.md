# 既有 MM4 原生反向资格的独立源码与保存证据审阅

## 结论与状态

所审范围内，没有发现足以否定这次既有 MM4 向量资格的确定源码或数学阻断。它已实际覆盖新的光滑终端探针、真实两行 MM4 条件生成图、两原子原生 C0、动作 CE、context CE，以及一次完整反向链，并以四个方向、两个固定步长核对保存的方向导数。因此，取消尚未冻结、尚未执行的另一份 13 个 N2 前向点／104 次 LINEARIZE 资格草稿；保留草稿和取消记录，不重复运行这部分工程验证。

这项接受限于它实际定义和运行的目标。此次终端是新定义的 target-free 光滑探针，参数中心也是明确构造的探针 owner，不是 B2 已训练的 shared checkpoint；没有优化器更新、独立 Direct 训练、硬输出重新生成／评分或新 foundation encoder 反传。不能把这次通过记为 B2 监督目标已训练、硬质量提升、完整模型训练完成或全参数梯度的逐坐标认证。

必须随正文更正一处计数表述：科学入口为准入已有公开 TIAV 输入，实际执行了 **8 次既有公开输入 codec decode**。准确表述是“无新 hard 输出序列化、compose 或目标评分；无 private target 释放；无 foundation encoder forward”，不能写整次科学调用完全没有 codec。独立读回器自己的 `new_targets_or_codecs=0` 是另一个过程的真实范围。

## 1. 审阅对象、来源与范围

发布目录为 `experiments/multimodal_output_portfolio/mm4_native_reverse_20261227_9325/`。父任务观察到的仓库头为 `d93e498ff4df653dc4f761618b120945caaeb176`；本审没有操作 Git ref，也没有把该头观察写成一次新的独立 Git 验证。

本审全文读取了三个新 Python 模块、独立读回程序、两个 README、源码清单、实际准入与执行身份、进程完成记录、STATUS、compact RESULT、独立读回 HANDOFF／RESULT／实际正常控制，以及发布清单。`mm4_live_reverse.py` 同时与已全文审过的原 9418cd0e 源进行完整差异对照。发布目录的 25 个文件均完成本地全字节读取及 SHA256 身份记录；较大的完整 RESULT／PROTOCOL 的坐标内容不因此被宣称全部逐项数学复算。

关键原件身份如下：

| 原件 | 字节 | SHA256 |
|---|---:|---|
| `source/SOURCE_MANIFEST.json` | 504 | `6d940c959e8ef5ca7e84003d173aebc57979ad2396f434b861d2554c92d913ba` |
| `source/mm4_live_reverse.py` | 24,208 | `9f2d809d290b27c56aeee257cffdec89caa6c277f3fb63988273a65d0826f625` |
| `source/run_vector_qualification.py` | 24,953 | `f795c6b3c97dd285cafc30aee241de9f0c5eb342589c6c7430349342296e0670` |
| `source/vector_retention.py` | 7,292 | `25d86d4a407485cee2841f1bb7d0d83dc5272d39421792c4a0fb1e75b821afdb` |
| `actual/RESULT.json` | 175,383 | `eee244322fc6d7629da756fc955a31467e4ddcf16f3d96d0daa7b1f22afa0087` |
| `actual/RESULT.compact.json` | 16,660 | `2881190db27e495e35244a6a471f1a3d99adc9aef9cea50de28cc7a7740ba639` |
| `independent_readback/readback_vector.py` | 12,127 | `534299194e943c8f04dc11ee0850e2c77e7bf4ee0386c2c54d9f73edb2a24422` |
| `independent_readback/RESULT.json` | 1,138 | `b6809a3ff5bf26109b52ff4724b1536063a83eaf660def1e5bf96fee612ec675` |

依赖绑定仍是旧 recovery source MF `128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0`，以及既有两行公开输入绑定 SHA256 `170f1026b7e7536d9c94f4845b9f505fbb830b0cc36dae12658a37cf2b9aae2d`。使用 P18_08／P31_06 development 两行，没有读取保留的七视频前瞻目标。

完整科学 ZIP 在 ROG，937,107,177 字节，SHA256 为 `3988697144eecfe04e159adf1ddf9bd277267ff77d19a2060cd555e66d7b97d7`。本审没有重新下载或逐成员再读这份大档；对其完整性采用已保存的独立读回结果，并审阅了该读回程序和实际控制。发布清单没有声称将该大档放入 Git。独立 HANDOFF 另引用四个本次发布清单未包含的工具文件，分别为 `READER_INFO_TOOL.json`、`THREADS1_RUN_TOOL.json`、`FIRST_RUN_TOOL.json`、`INSTALL_TOOL.json`；不能把本审范围扩写成已读取这四份未随目录提供的原件。

## 2. 实际计算矩阵及保存结果

科学作业为 `1a2b87ae87c-49c7-309`，原 key 为 `ndu-mm4-live-vector-93254713-20261227-actual-v1`，request digest 为 `6cc162c90cc73c133eb33ca562bf0d7bb1c2728e354bd190c4f61694f7fb4a5d`。正常终态为 exit 0，stdout 1,804 字节、stderr 0，均 complete／durable。

固定矩阵是一个中心加四个方向各自的正负两个步长，共 17 个完整 N2 前向点。每个 N2 点包含两行，每行四个 paid action、每个 action 两个 sign；所以一个点有 16 个 paid frame，但只有 8 个两原子 LINEARIZE。不能把 frame 数与双原子 native 调用数混为一谈。

| 项目 | 实际数量 |
|---|---:|
| 完整 N2 前向点 | 17 |
| paid frame | 272 |
| 16-tick 物理步 | 4,352 |
| LINEARIZE | 136 |
| 完整 N2 反向所用 VJP | 8 |
| 原生命令，含 HELLO／QUIT | 146 |
| 原生保全 callback | 583 |
| 总逻辑保全记录 | 17,265 |
| 读回器选择并完整验证的 typed graph | 612 |
| 中心差分比较 | 8 |

136 次 LINEARIZE 的回调为 136×4，8 次 VJP 的回调为 8×4，再加生命周期 7 项，合为 583。612 个选定 typed graph 是 583 个原生图、17 个点值图、一个完整 pullback、一个输入、一个方向、一个费用，以及 8 个差分图。上述数量是同一实际作业的分项，不是新增的独立实验数。

中心递归目标值为 `0.5336810997294978`。两个固定差分步长为 2^-12、2^-13；原比较门为绝对误差 5e-9 加相对误差 2e-4，解析信号下限 1e-11。保存结果如下：

| 联合方向 | 保存解析方向导数 | 两步长中最大绝对差 |
|---|---:|---:|
| 八个生成模块参数块 | 0.0053021149846529305 | 1.3017278227556162e-12 |
| 物理 body 与 modal drive | -0.00007766038489061546 | 2.6849076889719214e-13 |
| critic 两块 | -0.0021795681232634483 | 1.2785745118898406e-11 |
| 两行 embedding | 0.0000009450578977994274 | 1.3419777410305945e-13 |

四个联合方向都通过，但联合方向可能掩盖块间抵消，不能独立认证每个参数坐标。embedding 方向先在保存 F64 向量上去除径向分量并规范化方向，随后使用 e±hd；没有把每个扰动点重新归一化为单位球点。因此这项检查对应入口允许的连续 embedding 扰动，不是 foundation encoder 权重梯度，也不是精确球面有限差分的声明。

保存 STATUS 报告归档前 wall 为 689.1650695039425 秒，user CPU 457.642751 秒、system CPU 9.626077 秒、峰值 RSS 297,608 KiB。完整进程和资源上限应继续以原控制为准，不能仅用 user CPU 判断能否迁入 600 秒云 profile；937 MB 原档也已超过 96 MiB artifact 限额。

## 3. 被验证的目标与完整反向链

终端探针定义为

\[
G(o)=\frac35+\frac1{32}\sum_{m=0}^{3}
\operatorname{mean}_{j\in I_m}\tanh(o_{mj}).
\]

四个固定索引集来自已准入的可见／缺失布局；文本限定于固定槽位和 ASCII 类，非文本使用原缺失位置。每组非空，理想实数范围为 `(19/40,29/40)`。相应 raw-output bar 在选定位置为 `sech²(o)/(32|I_m|)`，其余为零。该定义不读取目标内容，也不等同于 Levenshtein、硬 codec 或四模态真实质量。F64 前向均值和 tanh 的保存词再用于该程序的记录；解析条是其连续实数表达式的导数，不是整个 IEEE 舍入程序的精确导数。

一次 FD 矩阵中的终端函数固定不变，终端 identity 为 `0d60628f3a2cb6998f8c3a8f1e6ac988c77a4e3e4563a5178d66603fd160b040`。因此没有用每个扰动点重新建立局部 anchor 来改变目标。

源码保留原负风险 C0：

\[
(1+\rho)y+\kappa y^3=m-A\tanh^2 Z.
\]

终端费用先进入 child；current fee 在 C0 之后扣；dynamic-root fee 在相应 continuation action 上扣；critic fee 在行 action CE 后扣；context 聚合继续使用本次实际计算并保存的原 log 权重。费用没有移入 cubic，也没有把 root fee 重复扣在叶上。

审阅到的完整反向连接包括：

1. 终端连续输出 bar 经 actuator 的 raw-output 接口回到新生成参数、previous-output carry 和 readout 特征；原 head 的导数没有被第二次 tanh。
2. 每个 continuation 的 value bar 进入新鲜 native VJP。事件概率同时影响原 raw weight 与 increments，两条链共同累加；不把只对固定 increments 的 raw-weight 偏导当全部事件导数。
3. C0 的 `full_state` 已含固定 ψ 映射的系数链。额外保存的 coefficient bars 仅为诊断，没有再次累入同一状态 bar。
4. 负指数收益 CE 的 value bar 是 posterior；对独立 raw log weight 的 bar 为 `-posterior/eta`。继续通过实际 softmax／log-normalizer 链后，logit bar 为 `(prior-posterior)/eta`。critic 与 value 的共享路径在各自接口汇总，不能冻结策略路径后称全梯度。
5. 八个 paid frame、common 输出 carry、critic 和 event 的状态／特征贡献汇到同一个真实 root；root readout、initial pullback、input pullback 各在合并后调用一次。
6. root、八个 paid frame、input／initial tapes、encoded 原词、trace.initial 和 common previous-output 链有跨帧绑定，不能把单帧分别合法视为共同父图已经一致。

本次 `mm4_live_reverse.py` 相对原 9418cd0e 版本的完整差异仅为新增跨行费用合同一致性：在 native 使用之前分别取得两行 fee identity，要求 `resource_policy_sha256` 和 `old_fee_record_sha256` 一致，再使用各行已核 identity。它不要求两行实际 visible_count 相关总费用数值相等，也没有改动 C0／CE／生成器反向的算术。

## 4. 与 B2 训练和质量目标的区别

该中心保留原 23 块 base 参数的原字，但新 actuator／critic 参数采用明确的非零正弦探针初始化，而不是恢复 B2 shared 训练端点。原代码设置生成参数尺度 0.02、drive 0.03、critic 0.02。实际数据仍是同一 development 两行，并不使这个新探针自动成为 B2 目标复现。

物理方向扰动 body 与 drive，embedding 方向扰动输入；这些方向可以改变 root.state、ψ 所得的 rho／kappa／A 及事件 law。它们对检验完整链式反向有价值，但不是固定系数偏好下的质量改善消融。若下一步只训练新 11 块、冻结旧 23 块、独立 kernel、输入与原 ψ 代码，则还需明确哪些状态在该新图中实际保持固定；当前接口 C0 系数取自 root.state，不能把 paid-state 参数变化与 root 系数变化混写。

以下事项本次没有发生：

- 没有按新梯度更新参数，因而没有证明一步训练提高任何目标。
- 没有独立优化同容量 Direct，也没有新 Direct 对照结果。
- 没有把新文本、图像、音频、视频进行 hard serialize／decode／评分。
- 没有读取新七视频目标，也没有新增 encoder forward 或 encoder 权重 VJP。
- 没有证明共享神经网络的全局最优、未来输入上的 uniform 梯度误差或硬质量泛化。

这不否定现有资格的用途：它已把“完整新 11 块／旧物理输入链能否经过真实 native C0 和递归 CE 反传”的主要工程风险从纯标量参考推进到真实向量图。下一步应把已验证端口接到预先固定的监督目标和一次实际提案，而不是重复相同的向量 FD 矩阵。

## 5. 8 次既有公开输入解码更正

`run_vector_qualification.py` 调用旧 `mm4_inputs.load_public`。该入口读取 16 份既有公开输入原件，并在原 `codec_hooks` 下执行两次 `media.admit_packet`，每行四模态，共 8 次 codec decode；对应输入 recorder 的 `decode=8`。

所以 README 中“未执行 codec”若指整个科学过程，范围过宽，应改成：

> 本次为已有公开 TIAV 输入准入执行了 8 次 codec decode；未新生成 hard payload，未执行输出 serialize／compose／hard scoring，未释放 private targets，未运行 foundation encoder。独立返回读回器没有 codec 或目标调用。

这项更正不改变 136 LINEARIZE／8 VJP／17 点矩阵，也不要求重跑科学。原 README 和实际记录应保留；本补充单独发布。

## 6. 原生与独立读回证据的边界

native 可执行 593,656 字节，SHA256 为 `45713b4fdfe2fdb8d786a70ab63fb60b18548be93d9fa88633789fcb79bb9972`。保存生命周期为 136 contexts、146 commands、exit 0、没有 abort，stderr 与 stdout tail 为空。请求与返回逐序号及原 wire digest 匹配由独立读回器检查。

独立读回首先有一次实际失败：作业 `1a2b88cd75e-49c7-4ac` 在 NumPy／OpenBLAS 阶段给出 76 字节内存分配错误，stdout 0。随后新的只读作业 `1a2b88e25f6-49c7-4cb` 使用线程限制后 exit 0，stdout 1,042 字节、stderr 0，complete／durable，耗时约 13.6885 秒。原失败保留；这不是重新运行科学前向或 VJP。

成功读回程序的覆盖为：全部 71,725 ZIP 成员的长度／SHA／CRC、54,437 个 CAS 对象解压与 hash、17,265 个 ledger 项，以及选定 612 个 typed graph 的完整验证。它使用 inert GraphView，不构造 live owner、不运行原生成器或 native。它把保存的完整 pullback 和四个方向重新点积，把 17 个保存点值与逐点记录交叉核对，再从保存值复算 8 个 FD。

这些是有实质独立性的保存证据复核。但 612 个选择图的语义检查不等于所有 17,265 个返回均重新计算了科学结果；全 ZIP／CAS hash 完整性也不等于全图 IEEE 误差外包。本审不新增此类主张。

## 7. 下一次监督目标与一次 Direct 比较的最小合同

下一步可直接复用本次已经通过的向量入口，不再安排另一份相同目的的 13／104 资格。为使一次训练提案具有可解释结论，至少需要以下内容在新结果前固定。

**第一，冻结真正要训练的连续终端目标。** 对既存 development 监督记录明确输入、target／alignment 来源、固定类别或坐标、每模态归一化、联合质量形式与权重。若使用文本 DP 产生离散对齐或标签，则条件梯度要以已冻结的对齐／标签为条件；不能把通过离散 argmax、编辑距离或 codec 的不可导部分隐去。禁止在每个方向／候选上重新建立目标后仍称同一个全局监督目标。

**第二，使用完整共同参数和实际合并梯度形成一次提案。** 新 11 块的 generator、drive、critic 各路 bar 应在同一目标下汇总，保留每块完整数组、范数、缩放、投影前后原词与源身份。固定 step=1/16，采用事先明确的原提案归一化／盒规则；原步长、费用、动作 support 和温度不按结果调节。记录零梯度、边界拒绝与候选失败，不能以局部 surrogate 降低代替共同前向已经验证。

**第三，独立训练 Direct。** Direct 使用同一预定起点、同一输入与监督、同容量合法生成模块、相同训练预算及一步 1/16 规则，独立计算其静态目标和梯度，不能直接拿 shared 更新后的权重当作“独立优化的 Direct”。静态前向不使用的 drive／critic 块应报告为不活跃参数，不能只以名义参数总数假称有效容量相同。Direct 的实际计算账与规范推理费用都要单列，不替它扣未发生的动态工作。

**第四，固定偏好与可学物理状态分开。** 最小首轮可冻结旧 23 块、kernel、输入、ψ 代码及风险／CE 温度，仅更新新 11 块；本接口 root.state 因而可逐字核定。若另立消融共同更新会改变 rho／kappa／A 的状态或参数，则保留原 Jψ，同时增加固定参考效用和外部硬质量诊断；NDU 升高本身不能解释为质量升高。不得把温度或费率学习作为未声明的收益来源。

**第五，以最终同时生效参数重新生成并评分完整实际输出。** 更新生成头或 readout 后，不可复用旧 G／M 或旧 payload。必须保存新四模态完整输出及真实 codec 返回，再按已准入的 development 目标评分。分别报告递归 NDU、外部 CE、逐模态质量、joint gross、原费用、全部离线枚举与训练工作。先前 static dominance／Stop 结果继续保留；本次探针通过不推翻它们。

**第六，部署选择只能消费可见信息。** label 侧最优动作表只用于研究上界，不是可部署 critic。若扩大静态 mask 菜单或加入 entry fee 之前的 Stop，需单独固定可见状态、合法动作、预算和真实收费位置，不能将当前强制全模态 prefix 的结构缺口包装成 critic 训练不足而盲目增加 actor 迭代。

**第七，固定有限执行矩阵并保全失败。** 最小目标是一个 joint 更新与一个独立 Direct 更新，以及它们的完整重新前向／hard 比较；数量和准入先固定，不按初次结果改变样本、步长、损失权重或重复训练。现有真实向量 FD 可作为基础资格证据；如新的监督终端导数或提案实现引入新链，只对该具体新增链安排必要资格，不能把已有 17 点重新执行作为默认步骤。

## 8. 最终处置

接受现有 17 点 MM4 原生向量资格在上述固定光滑探针及保存证据范围内的通过结论。取消未冻结、未执行的 13 点／104 LINEARIZE 草稿资格，不修改原 13 源纯资格及其一次 17.299 秒实际记录，也不合并两项作业的调用数。

当前真正未闭合的是：一个明确固定的 development 监督终端、完整新 11 块共同更新、独立 Direct 一步训练，以及最终实际 hard 输出比较。完成这些可以检验训练是否改变真实目标；重复同类 probe FD 不能替代它们。

本独立审阅没有调用候选函数、FD／VJP、模型、native、codec、目标、远端 START 或 Git 写操作。
