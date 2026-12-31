# ParameterFlow 实数准入修复独立审查

固定原始主线 b33629dd4317cc12ca359cb4fa611385dc905b7d；被审目录 /tmp/hepta-parameter-flow-input-fix-b949。全文读取 REAL_INPUT.patch、修复/执行说明、verify_original_and_candidate.py、test_real_inputs.py、RUN_INTENT、EXECUTION、ORIGINAL_AND_REAL_PARITY 与原两阶段 stdout/stderr。本审查没有导入模型、重新执行控制/梯度/训练或修改源码。

## 生产差量

原 model.py blob 939701b21871b1a049943ca2de24078074bb9503，修复后95c99514167e3e3f627d7ecb69e94b535f051337。仅四处新增guard，每处两行，总8新增、0删除：

- renewal_step：channels、initial、dt，在np.asarray及expm之前检查complex。
- ParameterFlow.__init__：dt，在边界求值之前检查。
- forward：theta与inputs，在float强制转换和financial_channels之前检查。
- loss：target，在forward之前检查，避免对无效监督执行整条状态链。

新拒绝覆盖complex dtype即使虚部为0，也避免静默接受不同于声明实数域的输入。未修改金融核、指数/Frechet、反向tape、归一化、目标或教师。FeatureFlow与GaugeFlow继续调用同一ParameterFlow；没有复制另一个模型实现，因而输入/target拒绝沿真实转发链生效。没有发现这一差量的确定数值或控制流缺陷。

## 已执行证据的准确归属

原根代理第一阶段在冻结旧源上复现五条complex输入被接受、虚部丢弃、产生ComplexWarning并继续计算的路径：theta、inputs、target、channels、initial。constructor与renewal dt新增拒绝有新测试，但不应把它们也计成原五条已实测静默截断路径。

第二阶段6项原unittest通过：以spy证明无效forward不进入financial_channels、无效target不进入forward、无效renewal不进入expm、无效constructor不进入HX.evaluate；同时覆盖两个真实gauge wrapper和合法实数全梯度。拒绝时无warning；原模型+修复模型的实数执行共有十个字段用np.array_equal无容差比较成功。

原两命令exit0，壁钟约0.800秒和1.265秒，源摘要在执行前后相同。原12步训练资格未重跑；没有优化、拟合或新teacher。新证据只证明这几个输入合同与两时点实数控制，不能升级为全域数值/新模型质量通过。

## 记录措辞

脚本的np.array_equal验证逐元素数值完全相等，但没有直接断言dtype或比较底层字节。FIX_AND_EVIDENCE的“逐位相等”和stdout字段valid_real_fields_bitwise_equal应在说明中解释为该无容差逐元素检查；保留原stdout字段和实际数值记录，不回写日志。这个术语收紧不要求改修复源码或再运行原控制。

删除四个新增guard后的完整AST相等支持“除域拒绝外原算法未变”，并不替代大域数值资格。当前原/新源与继承wrapper的hash、原stdout/stderr及parity JSON摘要单列于STATIC_REVIEW_RECEIPT.json。本审查自己的tests_run、model_imports、science_executions均为0。

