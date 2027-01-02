# 固定signed12 / 399行 / 一次精确LP源码

本包提出一个新的TRAIN结构诊断：在原12个共享posterior系数中允许负数，保留旧48个物理词、原zero-q parent和预算4，以真实绝对值成本及332条正确保护，继续最大化原30条truth的最小IDEAL margin。只解除原固定22个错误保护，不将其标签加到目标。

先读 SIGNED25_THEOREM_ZH.md、PROTOCOL.json，再读 source/signed_problem.py 与 source/independent_check25.py。25个LP变量是12a、12绝对值上界t和δ，t不是新的表示自由度。原379域没有被悄悄改成“同一个域”：本包明确是新的signed绝对成本域。

已完成的廉价稀疏检查由Root绑定，11965B/4c819cb15f4bc10b401b0a10b4b70f39ded5524ab527bac551b9ba8d494c94b1。其非负signed上界只允许继续准备，不证明可行。如果该预检查是严格负，kernel会在新的joint数值解码/LP之前取消。

一次新求解；初始工作集为空，原a0的可行提升未必是顶点；128迭代、循环、位数或资源失败仅为INCOMPLETE。独立验收包含全部399行、399互补和25驻点分量，以及真实绝对成本和signed保护。连续解不会被自动量化或评分。

控制复用已执行的counterfactual v2 lifecycle：单CPU，父子AS合512MiB，总CPU成功40/硬42，work100/alarm106，child退出观察114/cleanup2，Root外层120秒。所有源与输入前后完整哈希；AFTER先保存再比较；失败保留已提交前缀。实际timeout必须绑定真实实现，不能将uutils误称GNU。

SOURCE_FREEZE只冻结源码方案。ROOT_ADMISSION和SOURCE_REVIEW均为false模板；还需完整独审、实际新metadata及Root一次新准入。准备阶段只允许源码编译/AST、字节哈希与归档，禁止目标函数/Fraction/solver/模型/RNG/H运行。未更改任何Git ref。

EXISTING_INPUT_SOURCE_DESCRIPTORS仅给已有路径来源，不宣称本轮重新观察到远端文件。stager必须在创建新namespace前核全部原字；缺文件失败，不生成替代数据。

