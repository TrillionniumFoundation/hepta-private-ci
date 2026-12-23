# 三组 HCSN 训练的云端封装

科学源固定为 `f330c7040ed18d4510ce69c2659a9b07aa3d6868`。原训练器 SHA256 `94ee4b2b25e81097a5e1ab69edc9a2a23ba4f1b0eb6dcbd8bbd5f20946d1009f` 与正式协议 SHA256 `91729152650dce04a93568daddd61e5cd0fd258534186042b9d9e546adee8aa9` 保持不变。四个 epoch、batch 32、三个种子、三组比较和选择规则均不由包装修改。

嵌入时保留 `evidence/qualification.json` 相对目录。旧确认 ZIP 与三份 phase 源从固定 commit 下载并核对。实际训练重新进行桥接与普通 MLP 八组参数方向资格检查；包装在训练同一 Python 进程记录依赖、CPU、affinity、请求与实际 BLAS 线程配置。

科学上限 540 秒、CPU profile 上限 600 秒。运行中只转发种子、实验组、完成计数与耗时；原 stdout 的 epoch 选择和测试质量完整进入结果包，九组结束前不在进度中显示。成功要求九个不同种子/实验组、45 份 epoch NPZ 及对应 JSON、九份预测、逐 epoch 更新/样本曝光、资格/协议/数据绑定和前后源码身份全部一致。

输出 `hcsn_three_arm_results.zip` 与 `execution_status.json`。`training_outputs/` 保存训练器原件，其清单是直接路径字典；最外层清单使用 `files` 字段，二者分别验证。ZIP 同时保存原日志、环境、全部科学源/参考源和回执。非零 `SystemExit`、超时或其它失败都保留全部已有文件和明确未完成状态，不缩短、不重跑、不删较差结果。完整包上限 32 MiB，原 9.2 MB 数据包按固定身份引用。

离线构建：`python build_training_cloud.py`。

离线检查：`HEPTA_TRAINING_REFERENCE_ROOT=<固定三源目录> python test_training_cloud_wrapper.py`。八项检查以 stub 替代科学训练，不建模、不解码数据数组、不联网；覆盖确定性嵌套包、下载失败、非零退出/partial 保留、完整九组、缺失检查点、清单格式、资格来源和逐 epoch 曝光。参考目录可使用 pilot ZIP 解包后的 `reference/`。

这仍是复用 digits 分区的开发实验，其研究范围按正式协议解释。包装与精确 payload 公开冻结后才派发；完整收集后释放本次拥有的运行时。
