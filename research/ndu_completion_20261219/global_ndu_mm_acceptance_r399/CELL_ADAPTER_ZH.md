# Cell 全局有限终值适配器

这两个薄适配文件复用本目录既有 mm_acceptance.py 与 joint_moment_state.py；原数学核和 Work 的256位/8192操作界不变。

输入要求完整共同 input/terminal/cost/unit 声明、两侧版本/执行声明、同序有限原子和明确估计误差。费用逐原子进入净终值，保留其与输出的相关性。质量模式明确排除费用旁账，不授予净收益含义；净模式的未知费用、未知估值误差先 HOLD。

本次修正将 parameter_freeze 绑定完整共同合同、两侧 policy/execution、辅助参数与误差证据；只有版本或执行声明改变，比较身份也改变。完整 preimage 留存在 journal，摘要本身不充当实际 provenance 或 owner 授权。

冻结V2源包33f77304eea61297b9fd09b407f75c473ac5ef7d已独立源码审查。固定30项资格的源和owner另分阶段提交；本源码提交不代表测试已经通过。旧27项稿未执行，不回填旧实际。

这是一份参考数值适配器。真实 LearningArtifactOwnerService、FinalUseAuthority、当前版本CAS、费用准入和策略激活均需各自真实入口接合。
