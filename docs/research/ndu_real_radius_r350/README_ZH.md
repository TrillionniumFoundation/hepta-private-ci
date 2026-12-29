# R350：完整 80 维共同实数半径

THEORY_ZH.md 给出原两组方向的精确共同半径定义、原神经网络的实数扩展、区间传播、旧可行控制和旧根中心的正确复用条件，以及最优值上下界的完整 support gap。

方向固定为旧 proposal 的 actual_delta_exact；半径固定为原比较对的 common_nominal_radius_word 的精确值。初值和全部 80 个坐标固定。不得把舍入减法、理想梯度、另一半径或 latent/head 半径代入。

旧 V2 的实际 binary64 半径存在约 10^-17 差异。旧数据保持原样；本稿定义新的实数候选，未把此前的正比较转作新候选的已验证结果。

## 当前完成边界

- (R1)–(R14) 的推导及 8 个父源码的 ABI、常数和入口边界已审阅。
- 旧点输入接口、严格风险/费用/时钟/事件门、完整 20 维 carry 可行域及 shared Work 必须保留。
- 原科学归档已从原始四段恢复为 4,692,896 字节，SHA256 a12c224d1cf22bedc67af3b96153bd27ce701a37da56655baa5af343cdf64646，含 341 个常规唯一文件。恢复未执行新科学。
- 新 interval NN 和明确 interval profile 入口正在实现。当前 new_numeric_calls=0，尚无新共同实数半径比较结果。

ROOT_REVIEW.json 给出审阅范围和两处纯文字编辑。COMPLETE_ORIGINAL.json 保留完整原稿、父源原件及其身份。
