# Colab 训练成本试运行

科学入口保持提交 `924333c3fa61ca145b0576de8f79b7ada7e3b674` 的五份原件，三份 phase 参考源固定为 `17568f4011b1947a3731dbc764689244b6ef0ac5`；数据包由协议中的固定 URL、字节数和 SHA256 验证。

只解码原训练分区和 seed 1103 checkpoint。使用训练原顺序前 16 行，固定四步动力学，三次测量前向及前向加反向。两行前向加反向预热、十六行确定性参考前向在计时区外。没有优化器、参数更新、验证/测试数组读取或效果选择。

包装在同一实际 Python 进程中调用原入口，记录 NumPy、SciPy、mpmath、CPU/affinity、前后 threadpoolctl 线程观测及 UTC 起止。线程环境变量表示请求值；没有新依赖安装。输出为 `hcsn_train_cost_pilot.zip` 和 `execution_status.json`，保留原始报告、stdout/stderr、环境、全部科学源/参考源和文件清单。固定原数据包通过身份引用，不在小结果包中重复存储。失败状态明确保留。

四 epoch 总成本仍是排除优化器、普通基线和 I/O 的投影，不能称为完成训练或 540 秒预算保证。正式三臂训练是后续独立阶段。

离线构建：`python build_pilot_cloud.py`。

离线封装检查：`HEPTA_PILOT_REFERENCE_ROOT=<三份固定参考源目录> python test_pilot_cloud_wrapper.py`。测试用 stub 替代科学调用，不建立模型、不解码数据数组、不发网络请求。参考目录保持 `SOURCE_MANIFEST.json` 中相对结构，也可使用云结果 ZIP 解包后的 `reference/`。

协议、包装源和精确 payload 公开冻结后，以新唯一请求使用标准 600 秒 CPU profile。完整收集后释放本次拥有的运行时。
