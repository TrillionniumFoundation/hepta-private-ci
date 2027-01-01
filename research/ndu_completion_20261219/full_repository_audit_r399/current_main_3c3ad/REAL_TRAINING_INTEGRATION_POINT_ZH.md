# 真实主线中接入全局 NDU 比较的最短接口

## 结论

最短路径是已经真实更新 HCSN 权重的 **`training_updates.update`**，而不是再建一个只接代理 reward 的新 solver。它已经有完整候选参数版本、真实 decoder 前向、完整128原子收益、接受/恢复和 CURRENT checkpoint。当前 main 通过 SOURCE_RESTORE/INDEX 指向冻结源提交 `82655405824dbd8bd56d55fd86ae0d11ae35d849`；本轮已全文核下列12个主链原件。主报告固定 main 仍是 `3c3ad76133539a319d9687719cbee6719d52f203`。本建议 **SOURCE_ONLY，没有改候选/执行/部署/ref**。

它可立即提供“真实模型输出产生的重建代理终值”的比较接口；目前还不能提供“包含实际费用的语义净终值、同 context 动态控制 episode、生产激活”的完整合同。三处缺口必须明确保留：`terminal()`的−0.25是固定任务偏置，不读取实际费用；`Meter`的MAC/events/bytes只是工作账，未定义价格或写回Y；`retain_current()`是实验私有checkpoint，不是生产owner激活。

## 1. 真实调用点与版本归属

下列路径均相对逻辑运行根 `research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/`；在冻结Git中位于 INDEX.source_prefix 下的同相对目录。完整内容、SHA256与来源条目都在本包 `sources/`、`read_sources/`、`SOURCE_MANIFEST.json`。

| 接点 | 已读实际行为 | 精确 blob |
|---|---|---|
| `training_models.Fence` | generation绑定label、所有parameters/buffers、inputs/masks、configuration、RNG；重放期间核版本/内容 | `77a119db5359172231959ec154464404a806fa60` |
| `training_models.Predictor.forward` | 原模型或ContextStream真的执行encoder/body/decoder，返回reconstruction | 同上 |
| `training_models.terminal` | image `Y=-.25-MSE`，speech `Y=-.25-.5*masked_MSE`，有限FP64/shape/support验证 | 同上 |
| `training_passes.forward_dataset` | 固定train/validation/test；完整128原子由B8真实预测构成，返回y/losses/generation | `5f90fd569677e946addcf39e16463b1cfa40f77e` |
| `training_law.moments/value/law` | 等权128原子；mean、centered variance、F、U、whole-law cotangent | `67482e7c0fa2e59d43c9f976e9ff8fb27e6fb3f6` |
| `training_implicit_ndu` | 现有固定H与80二分、解析一阶autograd；不是向外区间证书 | `e24be0aae02ec02382e52550e06acbc50ba30943` |
| `training_cotangents` | 同完整law/同generation的cotangent与重放字节核 | `35469162017d013d1292e272db494ce98e47194f` |
| `training_updates.update` | old完整forward/gradient后，最多6次真实proposal→candidate forward→比较；accepted后才保CURRENT，finally处理未commit恢复 | `1200279374cac9897298dc594b0dd40d8a08d98f` |
| `training_update_utils.direction/restore/retain_current` | 分组gradient_F方向；逐参数精确恢复检查；checkpoint含generation与accepted_steps | `a906e1a8a9a38a63fdd4a61498610ba55988af9a` |
| `training_meter.Budget/Meter.predict` | 准入→真实hooks→B8完成检查；失败保partial/uncompleted未知；所有trial/replay工作仍在账 | `b759a78f4597c3a9c932952afd0b2d40b665f2ab` |
| `training_evidence.Evidence` | 有界持久事件；私有PT写/flush/fsync/replace/父目录fsync；retention errors另留 | `f355819d874428ab239cda8d35d362d130c880a1` |
| `training_runner/experiment/qualify_training` | 四臂、同初态、有限更新、结果/失败与质量边界 | `9d0d48f55c19568f270426cc35d07c7e8a077cb8` / `3cdff698026ea7655986617fabf7a88e6e4ad966` / `04e2be32fb62a79515329888a3ed8462171eb878` |

特别注意命名：`training_updates.update` 中 `eta=2**(-6-j)` 是**优化步长**。若接入 root 新理论的辅助参数η/λ，应使用独立、固定的字段名如 `aux_eta/aux_lambda`，不能复用旧变量让两者混淆。

## 2. 可以直接复用的真实循环

当前一次 update 先固定旧参数/input/RNG Fence，实际运行完整旧law和梯度。每个trial将真实parameter改成proposal，用原decoder取得候选完整y，再比较 `candidate_value['rhs']-current['rhs']`。原门为 `1e-4 * step_size * slope + 8e-12`，另要求接受时U实际改善。拒绝调用restore；若始终未committed，finally也恢复。参数、候选generation、实际值、trial decision和计费work均留事件。这里不能把代码中的8e-12当作已经证明的浮点/统计误差上界。

因此最小 successor 可在 **candidate y已取得、原trial decision尚未作出的位置**添加旧辅助参数下的比较记录，并让接受规则明确消费它。真实forward、checkpoint和rollback继续沿原链，不替换为离线拟合的reward轨迹。全局目标和共同H必须固定，旧程序/原actual保留，改变的目标/门单独冻结；不得改写既有四臂结果。

Root给出的“固定旧最优辅助参数下G改善⇒J改善”在此可用作接口合同；本报告没有重新审新理论全文，不把口头公式当数值实现已资格。若只能得到近似旧辅助参数，必须同时有可核旧间隙上界。用有误差的数值/模型值时，候选与旧值应各有保守区间，比较的是：

`candidate_G_lower - old_G_upper - old_aux_gap_upper > 0`。

若以上区间确实覆盖相同目标、相同可行策略类下的真G，且gap上界有效，这个门才支持真实J改善。没有区间或gap时只能记录观察差，不能贴certified标签。若J之后还经过共同严格递增H逆，排序可继续；变更H/成本位置/策略类必须重新接合。当前固定128原子可避免把抽样误差与有限law精确平均混在一起，但Torch FP64和root计算的数值误差仍需独立限定。

## 3. 净终值与实际费用：现存代码缺了什么

`terminal()`目前根本不读meter。图像/语音y是−0.25偏置和重建MSE，故已经可以说“真实decoder产生的代理质量值”，不可以说“实际费用已扣除的净收益”。`training_meter`完成Linear/block/decoder后增加dense_macs、block_events、output_bytes，记录host_seconds；失败保outstanding hooks，明确未完成工作不推成零。没有货币价格、用户效用单位或把工作计数映射到Y的函数。

最小费用适配需定义并冻结：

- **终值类型**：`gross_value`、`observed_cost`、`net_value`、参数/输入/generation、实际输出身份、成本单位和观测来源。
- **objective中何种费用**：部署episode生成费与为评估/训练此proposal付出的replay/trial/证据工作费分别记录。不能把一次完整训练run的累计MAC随意均分后扣进每个原子，也不能让拒绝trial免费。
- **逐原子或明确聚合分配**：当前真实meter主要保存B8汇总。若目标按原子收费，应给真实观测的分配规则/依据；引用PER_EXAMPLE只是模型quote，须保实际B8核验和其适用条件。
- **净law与矩**：由同一有限law上的 `net_value`重算 `E[Y]`、`E[Y²]`、centered variance。对成本不确定/未完成状态必须传播未知或上界；不填0。
- **误差合同**：固定law精确枚举、真实抽样law估计、模型预测law三者分开。当前MSE枚举不自动给真实语义joint law的校准误差。

这些接口可以紧邻 `forward_dataset` 产出的y/每chunk工作receipt，而不是另造与模型无关的壳。若只想先验证root新G比较对真实权重更新的接线，可先明确继续用现有代理Y、费用旁账，名称与报告不得称“真实净终值改善”。完整费用进入Y属于另一明确目标变更。

## 4. 激活与回滚边界

当前实验有两个层次：内存parameters的试探/restore，以及私有CURRENT PT的保存。`restore`对所有active parameter copy回旧tensor并逐项 `torch.equal`；inactive参数有身份检查。`retain_current`保存generation，`committed=True`在保存返回后设置。成功路径可复用为实验内接受。

但这**不是生产owner的模型版本激活**。没有在这12源中看到外部worker的lease/CAS、并发旧episode pin、或外部部署rollback receipt。若要接真实推理，应把接受checkpoint的内容身份送入现有模型owner准入接口，再由该owner返回可核激活回执；不能直接把“写出CURRENT”说成正在服务的权重已切换。

持久化错误也有边界：`Evidence.tensors`的顺序为.pending写/文件fsync→os.replace→父目录fsync/close。replace后仍可能失败；随后update的内存restore不证明磁盘CURRENT仍旧。因此此类错误须保持持久状态unknown并核真实文件身份，不自动宣称成功激活或成功磁盘回滚。这里不另加通用修复，也不把源码可达故障写成已发生事故。

## 5. 与控制器版本的最短桥

上述训练入口目前改变实际权重，但每样本episode结构固定，不执行一个候选动态控制器。`NeuralAdapter/owner_bridge`已经有真实initialize/advance/readout调用和费用quote/observation，是后续控制器评估的合适consumer；Rust MP1/generation owner只有supplied law与output身份，没有真实decoder。故两条实施层级应分开：

1. **最短权重版本验证**：沿现有update，固定旧辅助参数，真实候选decoder输出→有限代理law→误差/比较→实验checkpoint或restore。可立即写source适配，仍需新的冻结与正常资格。
2. **真实控制器/全模态目标**：同checkpoint+input context之上的owner驱动真实NeuralAdapter动作，取得实际输出和费用，组成episode终值law，固定controller version与辅助参数；比较后再走明确owner激活/rollback。当前缺共同语义context、joint law校准、费用价值映射和生产激活接合。

当前已读的ModelStore明确 `same_context_multimodal_claim=false`，只有text/image/speech；video adapter明确unavailable。不能用这条现成独立请求路径直接宣称四模态联合controller已完成。完整路径和原件见主报告第2–6节。

## 本轮状态

此文只给真实源接口及最小设计：未写/运行新的adapter，未修改历史33科学源、Rust或ordinary refs；未加载checkpoint或新建provider。新增3份meter/update-utils/evidence原件均由当前INDEX精确连接并全文读取；总scope为61 current文件+12 snapshot源，0旧canonical信用。
