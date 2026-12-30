# 直接赋权的 Rust neuron 离线消费

主仓固定为 [6b1c5f94](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6b1c5f943748344b708a6752b5294dde3cdde307/codex-rs/hepta-neuron)。实验从原仓精确取用 97 个 Rust 源文件，涉及 hepta-neuron、hepta-types、hepta-infer-core。SOURCE.json 含每项长度与 Git blob，构建时逐项核验。在临时目录重建最小 Cargo 清单，使用 Rust 2024、非测试构建和本目录 Cargo.lock。没有改上游源文件、开放产品权限或启动推理服务。复现时需要本地已有对应 Cargo 依赖。

## 实际入口

| 入口 | 作用及本次位置 |
| --- | --- |
| [hcsn_qvi.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b1c5f943748344b708a6752b5294dde3cdde307/codex-rs/hepta-neuron/src/hcsn_qvi.rs#L158) | 研究用 HCSNQ001。Model::from_parameters 直接填入 166 个 f64，再经 encode、decode 和 [forward](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b1c5f943748344b708a6752b5294dde3cdde307/codex-rs/hepta-neuron/src/hcsn_qvi.rs#L305) 计算八细胞时序特征及十个分数。 |
| [multimodal_stem.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b1c5f943748344b708a6752b5294dde3cdde307/codex-rs/hepta-neuron/src/multimodal_stem.rs#L51) | ModalityProjectorV1::new 校验显式 Q24 矩阵和摘要。[project](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b1c5f943748344b708a6752b5294dde3cdde307/codex-rs/hepta-neuron/src/multimodal_stem.rs#L344) 验来源和代次、做乘加、附缺失掩码。这里只提供一种数值模态。 |
| [memory_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b1c5f943748344b708a6752b5294dde3cdde307/codex-rs/hepta-neuron/src/memory_model.rs#L222) | MemoryCellModelPortV1::from_bytes 将 HMCELL3、清单、配置和来源身份绑定。[execute](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b1c5f943748344b708a6752b5294dde3cdde307/codex-rs/hepta-neuron/src/memory_model.rs#L278) 接受 Q24，转 Q12 后做整数模型前向。预测向量按原约定为零。 |
| [runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b1c5f943748344b708a6752b5294dde3cdde307/codex-rs/hepta-neuron/src/runtime.rs#L298) | 普通 tick 在非测试构建拒绝任意回调。tick_reference_memory 是本实验实际走过的内存后端。tick_with_inference_control 需要推理控制端口，未在本地启用。 |
| [weight_edit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b1c5f943748344b708a6752b5294dde3cdde307/codex-rs/hepta-neuron/src/weight_edit.rs#L127) | 编译受约束的仿射权重修改。此处未调用。独立的 [手写数字](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b1c5f943748344b708a6752b5294dde3cdde307/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs#L82)、[影子读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b1c5f943748344b708a6752b5294dde3cdde307/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs#L249) 和 [任务头](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b1c5f943748344b708a6752b5294dde3cdde307/codex-rs/hepta-neuron/src/task_head_native.rs#L100) 也有各自入口。 |

这些锁定模块中没有发现 HIA 编译入口，QVI 也没有自动进入 NeuronRuntime。driver.rs 显式调用 QVI、做 f64 到 Q24 的最近舍入并组装投影输入，adapter.rs 负责受限清单、主体、模型配置、运行时绑定、日志见证与恢复。QVI 仅研究前端，正式 tick 核实的权重是 HMCELL3。清单中的 encoder 身份同时绑定 QVI 字节和投影清单，这种绑定由实验宿主提供，不能证明宿主输入真实。QVI 解码器能拒绝错误头、结构和非有限值，但仅修改一个有限权重仍可能合法解码，因此必须另验独立权重摘要。

## 合成协议与直接赋权

每次先给一个四位字，再给一个四位字，各重复 w 步，四通道用 ±1 表示各位，第五通道交替 ±1，最后插入 b 步全零。后一字 0 至 9 为有效，10 至 15 必须拒绝。枚举所有 16 × 16 对。每种条件含 160 个有效、96 个非法码。无真实语料和梯度训练。这个任务是已知格式的合成时序回读，能够直接看到有效区间时，末个有效样本按符号解码也能满分，不能用它声称学习会识别自然输入。实现中的最后一个物理样本是空白，直接解为零会命中 16 个有效码。

QVI 采用四对互不耦合的低层与高层细胞。低层输入对应位的增益 2，第五通道增益 0.02，低到高同位权重 6，自回授 0.5。两个相位增益均为 softplus(−4)，初始边界在中点，实际演化包括 40 个活动格点、8 个等待格、重置和逸出。四列高层边界的时间均值记作 m，终值为 z。仅用 z 分类时旧字影响仍强。若在中点线性化并忽略相位项，每步保留系数为 1 − 1.5 × 0.0125 × (1 − 0.5/2) = 0.9859375。用第一段单位脉冲在两层传播，12+12+1 步后的终值与均值之比约为 2.287。经合成探针检查后手写 2.25 作为抵消系数。前后版 QVI 使用相同动力学，调整均值读出，按十个符号码向量与 z − 2.25m 的内积读出。所列数据均为机制检查，不视为未见任务盲测。

同一组特征再经原生投影逐位算 2z − 4.5m，复制八组得到 32 项，附一项缺失掩码。Q24 转为 Q12，硬截断层按位汇总八个副本，每个增益 6，总增益为 48，末层每码的符号匹配和减 3。若四位读出均饱和至正确的 ±1，则目标码得到 +1，任何不同码至少一位反向，分数至多 −1。非法码没有正分数。主组最小带符号差为 0.0217573 以上。单次投影实值误差至多 (2 + 4.5)/(2 × 2²⁴) + 2⁻²⁴，转 Q12 再加 2⁻¹³，故主组 48 倍投影在最坏舍入下也超过 1。该界只覆盖已计算的特征及整数转换，不证明浮点动力学跨主机恒等。

## 结果

| w | b | 扰动幅度 | 终值头对 /160 | 差分头对 /160 | 整数头对 /160 | 非法拒绝 /96 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | 1 | 0 | 22 | 160 | 160 | 96 |
| 8 | 1 | 0 | 22 | 160 | 160 | 96 |
| 16 | 1 | 0 | 22 | 160 | 160 | 96 |
| 12 | 1 | 0.10 | 22 | 160 | 160 | 96 |
| 12 | 1 | 0.35 | 22 | 160 | 160 | 96 |
| 12 | 8 | 0 | 22 | 160 | 160 | 96 |
| 12 | 24 | 0 | 22 | 22 | 10 | 36 |

相位长空白会使差分读出失效。扰动是固定算式，不能当成随机泛化。七组共 1792 个前向中，独立 Python 标量重建使用四个两层列、双曲正切边界和独立通量式，分别核对每组 Q12 输入与读出掩码组成的有序摘要，七组均相同。支持对照的权重字节也相同。第一组 256 条再进入真实内存后端和持久化状态，128 次后关闭并恢复，256 次稀疏索引与正 drive 集合一致。每次先测试未批准普通 tick 及过期代次，各拒绝 256 次。普通 tick 失败时锚点不变。校准生效窗口刻意晚于实验全部 tick，所有结果弃权且无权限。模型身份、错源、权重变化另有拒绝断言。所有实际文件只使用隔离的临时日志和见证，试验结束删除，无应用或外部服务动作。

## 复验

check.py 只用 Python 标准库即可重建两个权重包、检验封存摘要和独立标量回放。WEIGHTS.json 存储明确的 HCSNQ001 与 HMCELL3 Base64 字节及投影参数。另两条命令选一条，前者以目标仓检出根为当前目录，后者按 SOURCE.json 只读下载固定公开源。Cargo 构建始终离线。运行从包含 engine 的项目根目录开始。

```bash
python3 -B engine/neuron_consumer/check.py
python3 -B engine/neuron_consumer/replay.py --source .
python3 -B engine/neuron_consumer/replay.py --fetch
```

重放允许三个浮点统计量的绝对差至多 10⁻¹²，整数摘要、状态和所有决策必须一致。该验证不替代产品侧来源授权、用户同意、真实任务校准或运行许可。