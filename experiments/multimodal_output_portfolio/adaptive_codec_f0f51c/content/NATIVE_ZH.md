# 逐请求回放联合生成器

[前向程序](forward.rs)把 61,660 个参数按固定顺序传入，独立执行编码、初值映射、物理推进、动作与内容头。它直接链接原主线的 hcsn_qvi.rs，文件 SHA256 为 dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28。一个进程可以处理 1 至 4,096 个独立请求。输入每次只有当前授权的 257 个特征。程序在请求购买前写出初始动作、385 个内容数值和 400 个状态坐标，刷新缓冲区，只有收到相同通道凭据才能推进。目标和评价器没有输入端口。

[执行端](native.py)从前 1.6 秒提取特征。在读取任何付费片段之前，复用[第一阶段 HIA](../speech/order.hia)的根决策。根预算寄存器仍为原模块的三格，单次可买 A 或 V。实际账本独立按 1/128 计价，初始五格。购买 A 或 V 消耗二或四格。只允许一次购买，保留至少一格作修订。新的 [revise.hia](revise.hia) 收到五个定点 logit 和一字节状态，状态等于购买编号左移三位加余额，只接受 11 和 17。按保留、文字、静图、声音、视频顺序打破平局。修订额外收一格。两处 HIA 和 Rust 的决策必须一致，任何分歧中止。近似定点并不保证所有近乎平局的实数排序相同。

## 实测

- [机器码测试](revision_v1.json)直接装载 Hepta 生成的 Linux x86-64 共享对象。99,278 个合法输入与独立参考相符，16,256 个错误凭据均被拒绝。
- [合成路径](contracts_v1.json)将两个动作头分别固定，覆盖全部 11 条路径，验证真实通道、修订目标和文件回读。另有 16 类非法数据流得到失败状态，24 次重复操作均被拒绝。某些流错误在已写出部分响应后才能发现，因此只有宿主完成核验才能算作交付。
- [自然语音回放](native_v1.json)三个种子合计 2,880 次请求，1,504 次付费，4,384 次 HIA 决策。独立前向与 PyTorch 参考比较 1,753,600 个状态坐标，最大差 2.06e-15 以内。动作分数、内容参数最大差分别在 6.22e-15 和 1.78e-14 以内。11,520 份 UTF-8、PNG、PCM WAV、AVI 与参考逐字节一致，独立解码值与预测数组一致。解码后重算三次 CE 与[离线分支枚举](RESULTS_ZH.md)相符。自然样本只实际走了两条路径。
- 解码前的单请求延迟中位数依次约 7.77、4.42、4.08 毫秒。含 Python 端特征、进程管道、HIA 调用、内容渲染和封装，不含文件读入、模型装载和事后评分。共享 CPU 上有并发任务，不据此主张性能优势。训练用 PyTorch，Rust 负责物理演进和内容头，Python 承担观测、扣账与编解码。这个执行端未接入普通 Agentd 请求或采用机制。它能拒绝通道错配，但仍依赖可信宿主提供正确片段和账户。

## 复算

沿用[联合训练](PROTOCOL_ZH.md)、[离线评分](RESULTS_ZH.md)和[HIA 编译器](../speech/HIA_ZH.md)的环境。令 PRIVATE 指向私有训练目录，HIA 指向对应编译器检出。以本文件目录为工作目录，使用新输出名。需要同版编译器与链接器才能直接比较二进制摘要。不要分发私有模型与媒体。

```sh
export PYTHONPATH="$HIA:../speech:..:$PYTHONPATH"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
rustc --edition=2024 --crate-type=rlib --crate-name=hcsn_qvi -O \
  ../../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs -o "$PRIVATE/libhcsn_qvi.rlib"
rustc --edition=2024 -O --extern hcsn_qvi="$PRIVATE/libhcsn_qvi.rlib" \
  forward.rs -o "$PRIVATE/joint-forward"
python3 ../speech/build_order.py "$PRIVATE/order-v1.so" "$PRIVATE/order-v1.json"
python3 revision.py "$PRIVATE/revision-v1.so" "$PRIVATE/revision-v1.json"
python3 contracts.py "$PRIVATE" "$PRIVATE/contracts_v1.json"
python3 native.py "$PRIVATE" "$PRIVATE/joint_native_v1.json"
```

按上述目录结构重新编译并[完整复跑](native_rebuild_v1.json)。首次与复跑的可执行文件摘要不同，源码格式及构建路径有差异，未建立可重现构建保证。两轮的路径、所有文件摘要、数值误差和 CE 完全一致，合成路径及异常测试的汇总文件也逐字节一致。第二轮三个延迟中位数约为 6.07、4.41、3.61 毫秒。重复回放不增加统计样本量。
