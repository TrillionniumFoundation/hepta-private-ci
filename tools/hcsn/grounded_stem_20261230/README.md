# Hepta 干细胞实验 · HCSN 直接赋权与自编辑

**当前建议**　把输入驱动的双状态 HCSN 用作可编辑事件核。短动作使用从 0.1B 实体模型提取的读出。明确需要长期保持的信号采用带冲突和撤销检查的独立记忆。对精确访问记录保留集合对照，只在相同资源下有独立收益时才采用额外 θ 模态。至今未证明开放任务上的通用基座、全模态生成或持续递归自我改进。

本目录是独立研究分支。基线为 [fad954b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fad954b410ee4e7e320c9e6880d1243e584e5a3a)，审计主线为 [d055b89](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d055b89b582a6d303f315ab3dfe557a8c530f313)。原模型、失败日志和负对照均保留。以下研究模型没有生产授权。

## 读者入口

| 想判断的问题 | 证据与结论 |
|---|---|
| 选取了哪些已有架构 | [范围与缺口](AUDIT_ZH.md)核对 41 个可见仓库、264 个具名分支。主线和分支共 11,677 个不同代码或 Markdown 对象。[架构比较](architecture.md)区分 QVI、相位、移动边界、renewal、显式地址和各角色读出 |
| 怎么填权重 | [研究依据](literature.md)和[三档构造器](scale_replay.py)。DCT 投影、置换、时钟、角色探针、成对驱动与读出全部由明确系数生成。CPU 执行，无 GPU 训练、反向传播或预训练教师写入。使用历史训练权重作对照时另列 |
| Hepta 要求什么 | [接口审查](interfaces.md)列出 7 个族、11 个角色、56 项指标及权重和生命周期约束。[原生资格复核](role_audit.md)中有三个候选统计，完整绑定为 0/56。[四域 Rust 复核](native_q24.md)覆盖 528 个摘要和 53 份 Cell 输出。网页的六种动作头是行动角色内部的细分，不能替代全部角色 |
| 大模型有没有真正运行 | 三档原始 F32 参数均已逐张量构造、落盘及重读。见[构造与失败](architecture.md)、[动作前向](physical_ui_zh.md)、[层间刷新](physical_refresh.md)、[完整数组摘要](scale_results.json)和[实际更新行](physical_rows.json) |
| HIA 执行到了哪一层 | [HIA V9](hia_action.py)执行整数动作选择，Q24 原生算子推进 θ 插值。[V11 原程序](hia_v11_full166.md)回归 56/56。[分段入口](hia_v11_segments.md)在单次原预算内推进至 16 步。大模型矩阵和宿主适配仍有 NumPy/Python 运算，166 系数的图也与三档 F32 图不同 |
| 参数如何分裂、局部修改和回滚 | [参数场约束](literature.md)、[分片与读回](pft_paged.md)、[0.1B 原生代际包](native_cell_bundle.md)、[0.5B 和 1B 多页验证](native_paged.md)。三次本地提交均为 DENY_ALL。跨页目录是新增的实验实现，原版单清单仍受 1 GiB 限制 |
| 与 Transformer 比有什么优势 | [匹配的因果对照](causal_transformer.md)、[带误差界的刷新](refresh.md)、[流式时间与持久状态](streaming_cost.md)、[标量优化](streaming_scalar.md)。HCSN 可保留定长状态和局部读出，原始模型在长时任务上先输给注意力。显式三值状态机也能解决该任务 |
| 真实操作效果如何 | [0.1B 每步浏览器控制](LIVE_RESULTS_ZH.md)、[提取版](COMPACT_ZH.md)、[真人示范](human_controls.md)、[Android 记录](PIXEL_RESULTS_ZH.md)。没有访问真实用户账户或手机。浏览器结果只限离线任务，Android 回放有人工轨迹和指令 |
| 能否自行持续进化 | [编辑器跨代实验](transfer_zh.md)、[写字与识别的自编辑](PRACTICE_RESULTS_ZH.md)均显示收益有条件，尚未超过所有静态对照。正式发布必须与实验评估分开 |

## 三个物理模型和受保护读出

| 规格 | 层数 × 宽度 | 实际 F32 项 | 有效参数字节 | 层间刷新后 65–80 步 |
|---|---:|---:|---:|---:|
| 0.1B | 24 × 1,024 | 100,824,092 | 403,296,368 | 48/48 |
| 0.5B | 30 × 2,048 | 503,687,196 | 2,014,748,784 | 48/48 |
| 1B | 38 × 2,560 | 996,692,508 | 3,986,770,032 | 48/48 |

三档共 784 个张量、6,404,815,184 个有效字节。Git 内保留确定性构造程序、校验摘要、选定的实际增量与短动作参数。多 GB 原始数组未放入 Git。层间反馈、动作读出和原生分片实验是同一母体上的不同版本，不能将各项最优结果拼成一份已通过联合测试的检查点。

未刷新时，三档模型在第 17–64 步均为 72/144，手写单层因果 Transformer 为 144/144。改过的三稳态小电路在限定输入和连续时钟条件下保持到第 2,048 步。三条流、2,048 步时，小电路保存 24 字节，匹配的内容注意力保存 3,538,944 字节 KV。这个数字只统计各自的历史状态，也没有计入模型参数。均匀注意力可化成常数状态。不能把有限线索实验解释成一般语言和推理能力上的胜负。

## 已测任务及限制

- **动作。** [小模型](WEB_RESULTS_ZH.md) 的 23 个已知页面在两种输入方式下各 460/460。再换六个种子，0.1B 全宽版和提取版各自的鼠标、模拟触控均为 138/138。提取版每档只保留 1,263 个动作计算系数，还依赖解码标尺、英语分句和界面适配。关键路径在可证明的子空间，规模上升没有带来本面板的成绩增长。
- **迁移。** 128 份历史网页记录的首次有效控件一致 107 次。PixelHelp 169 条留出指令中 108 条逐步全对，与精确集合无差异。第三批自由表达探针首次只有 52/100，见[事后修订](RELATION_ZH.md)。[AndroidControl 首批](ANDROID_RESULTS_ZH.md) 在 95 个不同演示中 13 条逐步全对，307/547 步联合正确，直接整数头结果相同。回放不验证误操作恢复。
- **感知与输出。** [手填笔迹识别](pen_zh.md)在 3,498 例中正确 2,763，低于[历史模型](pen_previous_zh.md)的 2,880。[英语数字语音](voice_zh.md)正确 175/300。[连续书写](pen_motion.md)和[多笔画修改](pen_motion_v2.md)分开验证几何与识别，第二次字形替换被拒绝。[文字、PNG、WAV 与 GIF](effector_zh.md)只承载有限动作提示。[数字发音器](utter_zh.md)的 120 个合成输入读回 109 个。[听写与点击组合](ORGAN_RESULTS_ZH.md)显示自写回读拦下 8 个错点也损失 18 个正确动作。
- **自编辑。** [运动编辑](EDIT_RESULTS_ZH.md)在换来源时可变差。改为继承已接受版本后，在给定区间条件下可保证各受测点不退化，同提议数的静态方案仍更准。写字细胞给识别细胞新增的三个自写原型在另一批 7,494 条真人输入中改对 15 条，改错 4 条。固定错误触发规则不是已证明的递归改进算法。
- **字节预测。** [前缀在线编码](byte_law.md)在冻结的不同语言和代码来源上与 KT、PPM 和同特征衰减器逐一比较。每篇从空状态开始，得到新字节后才更新计数。[第二批独立来源](byte_pole.md)匹配衰减与初值后，双态比单极点节省 0.000170315 bit/字节，未达到预定门槛。预测下一个字节的能力不能代替自然语言任务验收。

## 快速复核

在本目录执行下列校验只需要标准库和仓内相邻目录。verify_release.py 同时复核清单、网页原始记录与组合结果的计数，默认列出外部依赖缺项。用 --vm、--v11、--miniwob 和 --roles 分别指定 VM、V11、MiniWoB HTML 和 Rust 工作区 codex-rs 的根目录，可检查全部外部清单。完整单测按 [依赖清单](interfaces.md) 准备固定 VM、Linux x86-64 的 HIA 算子、相同的仓库根和本目录导入路径。仓库中没有第三方原始录音或手机演示数据。

~~~bash
python verify_release.py
sha256sum -c LIVE_FROZEN.sha256
sha256sum -c action_fields.sha256
~~~

从仓库根目录重建时，令 vm 指向固定 Hepta 源码的根目录，work 指向有充足剩余空间的独立目录。先做小模型测试，需要时再执行三档重建。

~~~bash
src=tools/hcsn/grounded_stem_20261230
pkg=tools.hcsn.grounded_stem_20261230
export PYTHONPATH="$PWD/$src:$vm:$PWD" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest "$pkg.test_scale_replay" "$pkg.test_refresh" "$pkg.test_physical_actions" "$pkg.test_action_extract"
python -m "$pkg.scale_replay" --smoke > "$work/smoke.json"
python -m "$pkg.scale_replay" --export "$work/weights" > "$work/scales.json"
python -m "$pkg.action_extract" "$work/weights" > "$work/fields.json"
~~~

各实验文档记录具体版本、执行方法及失败情况。没有获得真实执行者、独立观察者和发布策略绑定的结果只作研究记录。后续验收须将感知、规划、行动、独立验证和撤销放在同一版本下，按新任务和新来源报告失败及总成本。
