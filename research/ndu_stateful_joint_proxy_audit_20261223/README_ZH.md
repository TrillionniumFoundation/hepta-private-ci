# Stateful 归一化代理目标的独立保存记录核验

本模块读取完整数值原件，不导入模型、Torch、NumPy或递归后端，不重新运行生成、物理动力学或梯度。调用者先准入完整源码、原输入、归档namespace及真实执行完成状态；接口为 audit_proxy(bundle, decoded_targets)。bundle.read返回完整原字节，decoded_targets为独立原codec解码并与train8..15来源绑定的八行四模态整数目标。

## 独立计算

对训练前和唯一更新后的soft-feedback树，重算1216个原始F32输出的9728个目标loss/q、校正分数、1168个终端G/费用/奖励，以及每树73条路径概率、9个条件值和315个递归输入槽。文本只计有效byte加一个EOS；图/视频目标v/127.5−1，音频v/32768。标定b、zero_loss、zero_loss/b、zero_q均从目标整数重新计算。实际媒体codec评分和count16策略由另一读者核验，不与这里的代理分数混同。

完整二进制及逐数组身份、形状、dtype、连续offset和有限数值词均核对。固定拓扑和dyadic路径价格精确比较；浮点重求和使用math.fsum和稳定logsumexp。事前门为绝对2e-11加相对2e-10，逐类保存最大差及门比例。这是与原F64值的一致性检验，不是全程序舍入证明。

两组OBJECTIVES与各自最终SUMMARY绑定，重算after的8个条件差、平均条件NDU差及pooled诊断差。不要求改善为正，不挑选检查点或目标。pooled与mean口径分别保留；归一化raw-head配对矩阵是私有诊断。

## 范围

状态数组核完整字节身份和有限性，效用计算使用其中9组floor logits；不重演physical、反馈、投影或神经head前向。全部梯度及F64 mul→add→clamp→cast更新由单独模块检查。独立重算loss和树值不等于独立重算参数导数。

v1只写入并接受源审，未执行数据核验。v2补上JSON溢出小数拒绝及最终SUMMARY绑定，未改变数学目标或数值门。外层保留源/输入身份、完整异常与结果；不能因核验失败修改原科学输出。
