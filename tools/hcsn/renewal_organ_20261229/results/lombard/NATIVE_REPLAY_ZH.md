# 用原生 HIA 推进开发区真实输入的状态

[冻结模型](FREEZE_ZH.md)的开发期复算。全部 3,246 条可用音频和 3,242 条可配对视频各走 12 拍，合计 77,856 拍。正式预测和主检验保持不变。原生复算不会读取留出目标。四个读出的计数不能当成四批独立任务。

1. 复用 [leased_stem_20261230](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230) 原发行物、hia_kernel.py 和原 HIA 源码。每次直接把 HIA 算出的状态送入下一次核调用。用相同分块计算的宿主参考独立推进。
2. 每拍两个 64 维层，分别更新边界与就绪。每个视听分支还更新 4×15 的物理状态。音频分支 99 路 × 6 个 θ 率，先作二进制幂缩放再使用同一有界输入接口，末端恢复尺度和归一化。慢通道都用一减指数的稳定形式。双输出接口共计算 75,548,832 个标量，其中 47,739,984 个用于实际状态，余下是该接口在单状态用法中同时返回的零占位。不能按这些标量数报告独立事件或速度优势。
3. 同一次运行中，各核更新、完整边界、就绪、物理、隐藏、68 维读出及 594 维时间特征的已检查值均逐位一致。变更分块后的最终选词也与前向参考相同。音频 3,246 次，另三路各 3,242 次。细节见 [完整收据](replay_dev.json)。HIA 处理递推标量，宿主负责投影、系数、读出、分块和媒体处理。既未在 HIA 中训练也未证明任意平台上的舍入误差界。
4. 这里的 hcsn_video 是额外读出。正式编辑臂保留 HCSN 的声音通路和普通的视觉特征，不能把额外的纯视觉路径记在正式臂的能力上。

同版 Hepta 编译器、构建条件见原上游 hia_kernel.py。复用已验证的临时 ELF，驱动核对源、构建信息和库内容。复算示例使用的 dev.npz 由 grid_extract.development 生成。权重包不含原始媒体。

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
python3 grid_replay.py "$STEM" weights.json private/dev.npz "$LEASE_SOURCE" "$BUILD" scratch.json
~~~
