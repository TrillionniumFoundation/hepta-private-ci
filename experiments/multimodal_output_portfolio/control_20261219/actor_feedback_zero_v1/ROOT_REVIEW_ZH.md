# ROOT 静态审阅：反馈残差的零初始化资格

本审阅完整读取 `feedback_actor.py`、`run_zero.py`、`tree_builder.py`、复用 support、新输入合同、协议和来源说明。未运行新 Torch forward/backward。以下结论只允许推进一次已冻结资格实验，不能记为实验已通过。

1. 从固定原 `sources/tree.py` 用 AST 定位完整 `build_tree_text_memory`，原函数 SHA 为 `d91c45f56abd617313416bd5811ca60e119c00a417b84eb68cde2eed52a703df`。逐字应用三个已列替换后，结果与新 `tree_builder.py` 完全相同。support 与 212 资产合同也分别与原冻结文件逐字相同。
2. 重新阅读原 `fresh_batch` 与 `comparable_record`：目标只在树生成后的评价中使用；原完整比较仅排除输出 bundle 的文件名。新投影另外先精确核对三项 actor 元数据再恢复原值，其余状态、law、费用、质量和媒体身份均保留比较。
3. 原 actor 的线性层、extra 构造、tanh 与 softmax 路径已核对。新后继路径明确执行零残差乘法/加法，未用零权重捷径逃过 autograd。根直接走原 `base.policy`，新增特征只来自已经公开执行的动作和其实际输出反馈。
4. 原 checkpoint loader 仅以零参数对象接收有限 F32 原词，没有随机初始化；新 residual 也是正零。旧参数全部关闭梯度，检查原 checkpoint、独立残差词、全局 RNG 与 `.grad` 未更新具有明确实现依据。
5. 四个训练节点的解析式是连续 softmax 链式导数 `p0*(1{r=0}-pr)*1.5*(1-tr²)*phi[k]`。固定探针覆盖四种公开动作；梯度检验不能替代离散 Hamilton law 的改进证明，协议明确保留这一范围。
6. 全部新树与固定旧原件比较，无需再生成第二套旧树。训练资格落盘后才读开发材料；开发仅作兼容性验证，既有重复使用/文字重复不能被标成全新 final test。
7. 支持代码实际核对 cgroup、解释器、Torch 版本、线程数，保留硬 CPU/文件大小限制与失败发布空间。外层运营仍须冻结并绑定真实 Git/输入身份，科学参数里的提交字符串本身不是该证明。

ROOT 静审未发现阻止该资格实验的问题。只有实际完成 16 树、1,216 个媒体 payload、144 个树策略调用及四个 enabled backward 探针，且全部精确比较和原 32 floor 通过，才可记 `ZERO_INIT_QUALIFIED`。这种资格仍是后续训练的入口，不是已训练改进、参数最优性或部署接纳。
