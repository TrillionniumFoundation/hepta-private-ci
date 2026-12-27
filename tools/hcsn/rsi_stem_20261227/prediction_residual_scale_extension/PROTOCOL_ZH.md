# 独立尺度与随机表征效应检验

复用 0.1B residual 阶段已冻结的 common/collect/fit/runtime 四源及所有 family/alpha 规则。0.1B 的九份源码、权重、selection 与结果不修改；其 delivery manifest 为 `14a05f62a1b56d199908829eba48bc4eda8d5c3c19eb402cd6e26ce030aa8d6e`。

0.5B 和 1B 各使用 selected64 父 checkpoint，并配一个与原始 initial_hashes 逐张量一致的 seed 初始化主体。这个对照明确为 step0 reference，无读出训练，不能称为 head-only64。新 residual 读出使用完全相同的完整训练集、时间块、目标和正则网格；大的初始化对照的原绝对头是未训练头，不参与 residual 候选选择。

父模型的 seed、采样器、数据 SHA、归一化和回放/呈现签名须与 0.1B 一致；若曝光签名不同，停止并报告验证队列可比性问题。父模型历史 edit_config 另行记录，不假设已有主体训练具有相同 FLOPs 或相同参数覆盖比例。源、fold、alpha 和选模规则在真实 dev 评价前固定。

“dev 未参与选择”只指本阶段 residual family/alpha。上游 v1 已用 dev 评价并选择父模型，且存在历史曝光，因此 dev 不是全链路未见的模型选择留出集。尺度阶段不读取 v1 test 或 EVALUATION_RESULTS。

先保存实际 64 个 TRAIN 窗口作 pilot，测量 feature/保存时间、PyTorch GPU allocated/reserved 和 Linux RSS 峰值。这个块是正式 cache 首块，不重新计算。按实测修正成本预计，再以 batch8、chunk64、CPU2、150秒软段/300秒进程上限推进。一个大 GPU 前向任务，与 worker 短 pilot 在段间交替。运行的是有限真实计算进程，不创建定时续研任务。

新目录为 Pocket4 的 prediction_residual_results/paired_0p5b_selected64_v1 和 paired_1b_selected64_v1。完整隐特征、逐行数据与权重只在 Pocket4；交付源码、聚合结果和哈希。公开全部候选 CV 排名、persistence/input8、原始单位及标准化指标、MAE/逐坐标退化、GPU/CPU差异和实际成本。不能仅凭读出优于旧绝对头宣称主体学习、尺度收益或通用 foundation 成功。
