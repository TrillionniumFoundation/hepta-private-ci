# 主线 NDU 会话接管计算预算与交付登记

在[组合控制](RESULTS_ZH.md)上接入未经修改的主线 [FeedbackGenerationSessionV1](../../../../../codex-rs/hepta-ndu/src/feedback_generation.rs)、[HCSN QVI](../../../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs) 和 [Digest32](../../../../../codex-rs/hepta-types/src/digest.rs)。独立构建必要的源码与类型库，不需要服务权限。没有把全部守护进程或训练采用流程编译进本实验。

## 执行与边界

[桥接层](session.rs)从根输入生成四个草稿。Python 控制器只读取已付费的观察，估算当前交付和最佳下一次购买的完整价值，并指定下一观察通道。Rust 先校验保底交付的来源与价格，再由会话在交付和继续之间判断，未获得许可时不提供付费输入。主线使用 1e-12 的比较容差，研究策略使用 64 倍双精度机器精度，结果不同则中止。购买后从根状态生成新预测，以原摘要、通道、隐藏向量和 400 个新状态坐标更新摘要，确认后才能继续。已授权来源独立存在，不允许跨通道替代观测。

- 模型稠密线性层账本以一次乘加为单位。根初始化单独计 60,712，含 40 次初值投影。一次额外预测 60,672，含编码、驱动、隐层和形成控制特征所需的全部预览。最终从选中的隐藏向量各重算对应的输出行，共 24,640。根账本初始化后至少要保留 24,640 才能交付。5 格限制最多一次额外预测，其他合同最多两次。这里没有将物理演进、控制器回归、归一化、输入特征、编解码或管道计入稠密乘加。
- 观察和修订另记效用费用，不能用尚余的乘加额度绕开。[HIA 程序](settle.hia)读取授权掩码、预算和四个来源。主机与 Rust 另行校验。HIA 的 41,250 条边界组合和 65,536 条扰动组合均与独立实现相符，含 106,393 次拒绝。[机器码记录](settle_v1.json)列出每种结果。程序负责验收保底包和最终包，完整价值仍由外部估计。
- [执行器](dispatch.py)按来源使用实际相位和可见末帧，封装文字、静图、语音和视频。送入主线时明确改为文字、语音、静图、视频顺序。Rust 读取各文件实际字节重算摘要，确认版本与会话封存，再返回摘要、剩余乘加、总工作量。Python 独立核对摘要、解码与计分。该流程依赖可信宿主，尚无独立来源证明、跨进程持久化或普通 Agentd 授权。

## 实测与复跑

[第一轮](ndu_session_v1.json)和[从干净目录重编译后的回放](ndu_rebuild_v1.json)均在三个纯监督 Hepta 权重上执行 6 格反馈选择。每轮 2,880 个请求，视频购买 2,880 次，文字修订 6、静图修订 2,879、音频修订 0、视频修订 2,874。扣除 17,279 格，计算 420,549,120 次稠密乘加，调用 HIA 5,760 次。11,520 份文件经会话确认并回读。实际四项评分与离线量化预测在 1e-14 以内一致，CE 0.44734321331911。另有 195 条合成强制路径和 780 份文件，覆盖全部双观察的 81 组顺序对照，同一分配的两种顺序交付摘要相同。未把强制路径计入策略表现。

两轮模型结果、动作、费用、摘要、误差与 CE 全部相同。编译产物摘要不同，两次的中位单请求时间跨度分别为 8.93–19.01 毫秒、60.40–68.93 毫秒。计时覆盖 Python 构造请求、控制、管道、Rust 前向、HIA 验收、封装、摘要确认与回读，不含整批原始文件装载、拟合和真值计分。并发负载下差异很大，不能由此宣称吞吐或速度优势。原选择头在共享配置下不执行，编译器会报告相应未使用项。[构建记录](build_v1.json)列出复跑版本及源码摘要。

## 复算

先按[本轮数据准备](RESULTS_ZH.md)生成私有文件，并使用[相同的 Hepta 编译器](../../speech/HIA_ZH.md)。用 [build_session.py](build_session.py) 在空目录生成依赖与程序。若编译环境变化导致 HIA 动态库摘要不同，验证器会拒绝，不应跳过核验。当前目录下执行以下命令。

```sh
export PYTHONPATH=".:..:../../speech:../..:$HIA:$PYTHONPATH"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 build_session.py "$PRIVATE/session-clean"
python3 settle.py "$PRIVATE/session-clean/settle-v1.so" "$PRIVATE/session-clean/settle-v1.json"
for item in rav content_panel.npz content_fits shared_bank
do
  ln -s "$PRIVATE/$item" "$PRIVATE/session-clean/$item"
done
python3 verify.py "$PRIVATE/session-clean" "$PRIVATE/session-clean/replay.json"
```
