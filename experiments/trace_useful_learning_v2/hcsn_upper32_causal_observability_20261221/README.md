# P15 因果可观测性与合法消息边界

原保存分组的逐成员核对定位了四个 Cell 的全部正 alias 组：每组是 32 个样本的第 0 步，其余 2,528 组为单例。原当前输入包含 x、y、delta_x、delta_y、position 五列；旧 upper 同步读取旧状态，当前外部输入要经 lower 的下一状态才影响它。[完整源码与理论审计](package/P15_ALIAS_CAUSAL_OBSERVABILITY_20261221_ZH.md)给出实际读取顺序与来源绑定。

当前五维输入已经可由调用方取得，但 32 个首帧只有 29 种原字节元组，其中两组重复输入在四个 Cell 中都对应不同目标。增加这五维直达消息能够细分原观察分组，却不能零残差实现全部保存首步 drive。相同合法历史下的组内目标方差是该信息合同的下界；它不能推广成整个任务 CE、全部动力学或所有新上下文的不可实现性。见[原成员](package/evidence/POSITIVE_ALIAS_MEMBERS.json)与[首帧输入](package/evidence/CURRENT_INPUT_T0.json)。

包内给出“不可约冲突 + 合法函数拟合误差”的平方分解，以及新增合法消息细分分组后的方差分解。teacher-forced 状态里的目标信息不能当作部署时已获得的信息；完整序列 offline 上下文与 streaming 当前前缀也须区分。新增消息需要明确字段、时刻、来源、schema 与成本，不能直接继承原同 schema g4 的授权。

这 38 个文件是只读审计与推导原件。实际只读提取 wall 为 1.4141271649932605 秒、CPU 为 1.408749392 秒，native forward、law、回归与目标生成均为 0。[后续条件投影协议](package/PROTOCOL_CAUSAL_TARGET_PROJECTION_V1.md)在本包封存时仍是未执行设计；此包保持该历史快照，后来独立事件另见[条件投影结果](../hcsn_upper32_causal_projection_20261221/README.md)。本次发布不重算科学数据。原 P15 的不合法无约束候选与合法 ridge 未突破旧下界的负结果保持。完整文件身份见[PACKAGE_MANIFEST.json](package/PACKAGE_MANIFEST.json)。
