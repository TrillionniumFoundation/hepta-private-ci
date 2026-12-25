# HCSN 仓库审计与证据边界

基线取 [main 的 c85ff8b89](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c85ff8b89a7111f5deb37e0c42434ab78dac2026)。研究线并行变化，因此下文对具体提交给出结论，区分主分支、其他研究分支和当前新实现。时间以纽约 2026 年 12 月 24 日的初次快照为准。

## 覆盖范围

| 范围 | 实际执行 | 可得结论 |
|---|---|---|
| 全部远端分支 | 初次读取 5,910 个分支，5,885 个不同提交尖端，5,849 个不同根目录树。递归访问 92,978 个树对象 | 246 个分支名包含 HCSN，2,749 个尖端有含 HCSN 的路径。名称不能代替内容识别 |
| 主分支全部文件 | 遍历 18,326 条路径，17,640 个不同 blob，按路径计 311,899,662 字节。读取 17,861 个 UTF-8 文本并将 465 个二进制或非 UTF-8 文件另计 | 路径含 HCSN 的 1,238 项，正文查询命中 724 项，其中 224 项来自选定源码后缀。两种计数有交集 |
| 跨分支有关实现 | 用 HCSN、RRSNN、continuous spiking、Hepta Neuron、WSP、weight space、rollover 等路径模式与源码、文档后缀取并集，按对象标识去重 | 阅读程序实际处理 13,786 个不同文本对象，共 118,880,552 字节。7,204 个 Python 对象中 7,202 个通过语法解析 |
| 逐项复核 | 金融原式、双通道、复位与反向、HIA、输入输出接口、权重编辑、关键历史实验及本文新增实验 | 可定位具体方程、源文件、冻结结果及复测方式。未逐条运行所有历史分支，未逐行人工复审所有业务代码或历史提交 |

[主分支与树遍历](inventory.py) · [统计](census.json) · [跨分支对象选择](across.py) · [去重结果](across.json) · [本次复算摘要](prior.json)

两个 Python 解析异常均不在上述 main。一个是 [descent.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15a6fe0d454d0dde1fdd995eb08908983ba9d7b9/qualification/hcsn_continuous_flow_20261209/math/optical_study/descent.py) 首行悬空缩进，另一个是 [保留语法失败的历史样本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ee1dcb1ff42f41f1237d42fd828a14f1db17e551/experiments/hcsn_unknown_generator_r20_20261101/engineering_v2_bootstrap_syntax_failure/confirm_v2.py) 第 85 行。保留历史分支。初次选中对象中 334 项含光滑接触，1,373 项含首达，337 项含权重编辑。关键字共现没有找到直接以 Erlang 期限构造本单元的说明，不能据此判定全球首创。

## 主分支实际运行能力

| 入口 | 当前作用 | 不能由此推断的能力 |
|---|---|---|
| [hcsn_qvi.rs](../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs) | 166 参数、8 单元、有限状态与年龄格点的研究型 CPU 推理 | 自动接纳、线上训练和全模态交付 |
| [hcsn_pen_phase.rs](../../../codex-rs/hepta-neuron/src/hcsn_pen_phase.rs) | 八点笔迹相位模型标量推理，临界分类可能受浮点顺序影响 | 任意输入编码器或独立调度器 |
| [hcsn_shadow_readout.rs](../../../codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs) | 七特征流式岭读出核对，涵盖首事件概率、占用率和连续价值 | 自动选择权重和执行外部效果 |
| [hcsn_pen_model.rs](../../../codex-rs/hepta-agentd/src/hcsn_pen_model.rs) | 由现有学习产物所有者核验并只读消费 HCSNPD01 | 接纳本文的新模型或向线上写入 |
| [旧实验汇总](../../../research/hcsn_audit_20261222/README.md) | 五种子概率网络 54.69% 对同宽 reservoir 60.63%，历史表示 81.33% 对 86.17% | 证明数值算子正确后就有任务优势 |

[原式复算](../boundary_channels_20261221/DERIVATION.md)使用已存 Rust 观察记录与 80 位参考，重放 108 个值例、19 个 Jacobian 例、10 个坐标。最大混合值误差 $2.79\times10^{-14}$，导数误差 $2.64\times10^{-13}$。一个边界例的未折现与折现首达量右导数分别为 −4.1401 和 −4.4467。这直接否定把原始首达量在违约侧延为常数后视为一阶光滑的做法。旧 HIA 回执不一致与本次可复算范围见 [NATIVE.md](NATIVE.md)。

## 同期其他研究线

1. [固定期限组合与重启，071226ce](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/071226ceeeec2b2ec2847a7f66407428be128ce1/tools/hcsn/hx_strip_20261224)。本次对该快照执行 122 个检查，覆盖其已有的 20 个 T4 归档、1,362 条记录（含重放）。重算固定期限组合得到 $B=.8709874861$，抵消斜率的混合权重约 .05246593。A7 和债损失偏差分别小于 $4.45\times10^{-16}$、$1.34\times10^{-15}$，原生核 36,898 次匹配。此路线保留固定到期，改组合同。本文更改到期律，直接对一张两阶段新债取得光滑损失。
2. [上下文与在线更新，37ec0271](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/37ec0271088217f01951c91250fa34972990d705/tools/hcsn/hx_strip_20261224/RESTART_ONLINE.md)。复核 CDF、分支统计、历史深度网格、在线混合与尾部。1,024 步 Shakespeare 上，在线计数将 2.690884 位降到 2.438640，价格混合进一步到 2.421317，切线为 2.421328。Austen 上直接在线计数反而变差。增量收益必须拆分记忆和价格曲率。
3. [后续复核，bd2234b0](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bd2234b01b8d51dabb32cc63e7650f1c2d62b8a4/tools/hcsn/hx_strip_20261224)。复跑六个新增或更新的检查，含有限群体、字符写入编译、同预算上下文、连续输入导数及校准。其[同预算字符实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd2234b01b8d51dabb32cc63e7650f1c2d62b8a4/tools/hcsn/hx_strip_20261224/RESTART_CONTEXT.md)中，带临时写入的位移边界为 2.667513 位，切线 2.669308，小型旋转 Transformer 2.728026，GRU 2.606952。效果依赖任务与控制，不能外推到基础模型。
4. 该后续快照已[引用本分支 cb74699d 并补充有限群体梯度证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd2234b01b8d51dabb32cc63e7650f1c2d62b8a4/tools/hcsn/hx_strip_20261224/RENEWAL.md)。其做法是标记一个可用单元，求发放和不发放的价值差，再用条件期望和收缩递推累计误差。对本单元 $g=.35$、相同初态、固定外源输入、终端只读边界，给出不随长度增长的值误差 $1.302/N$ 与全部输入梯度差的 1 范数 $122.22/\sqrt N$ 上界。检查器复算常数分别为 1.301546 与 122.213988。正面接触边界的两步例子中，乘 $\sqrt N$ 的梯度误差趋近 .028647，不能由远离边界的小误差推断全域一次收敛。这项补充来自同组织研究线，尚未覆盖强反馈和多层闭环。
5. [NDU 全模态输出与编码器联训，0fef6855](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0fef685538ed1aeedf8eecdb7cf1d8d4323f290f/experiments/multimodal_output_portfolio/joint_feedback_20261224/JOIN_ZH.md)记载的编码器为 744,371,488 参数。开放其中 918,528 个与下游 825,228 个合计 1,743,756 个，进行六步联合更新。该实验与本分支的三状态振荡网络没有共用整套模型。可在同一接口检验边界状态和全局效用，尚不能引用它作为本模型的联训结果。

末次比对有 5,911 个分支，main 保持原基线，新分支数包含本研究分支。前述全量计数冻结于最初 5,910 个分支，后续按有关提交增量复核。所有新实验都放在本目录，未替换其他研究分支、运行中的训练任务或生产模型。
