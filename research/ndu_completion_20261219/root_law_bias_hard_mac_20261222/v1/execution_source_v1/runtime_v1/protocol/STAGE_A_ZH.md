# A 组：完整根律的单次 64-bias 反向提案（SOURCE ONLY）

1. 本组只定义提案。现阶段没有导入候选、求导、拟合、评分或选择结果。原三件失败 bias 候选不消费、不覆盖。
2. 固定真实模型为父 82a5a6a41519e2356634ab5581c535e49716730f 的 JointLowCost，原 STEP600 三 seed 7103/8207/9301、同 512 个已曝光训练输入。唯一可编辑参数 theta.image_refiner__2__bias，形状 (64,)，其余参数、buffer、actor 与偏好全部固定。
3. 对每个输入仅执行一次原 model.tree；真实树包括 image_i→post-I actor、image_i→IT text、TI 输出图像。三组 actor 调用沿原公式、合法菜单及 features；此狭窄 bias 子族的 confidence/max/gap 源 p0/pt 冻结。
4. 320 个原始 floating terminal_mass 在该行内除以实际 sum，作为本连续浮点参考的 P。归一化保留在求导图内。参考图使用10/100上下文批量层，不能声称其位模式与最终 batch-one endpoint 一致。
5. 每行返回 m=ΣP exp(−5R)、q=ΣPG、e=ΣP Epixel 及它们对64bias的三个反向导数；R=G−binary64(5e−6)×原 path MAC。pixel 是全部叶的加权平方误差，quality=正确文本指示×(1−pixel)。标签只进入离线训练目标/评分，不进入 actor 或 generator 特征。
6. torch.autograd.grad 的 retain_graph 依次 true/true/false，create_graph=false；没有 optimizer、随机采样或参数 .grad 累积。只允许该 bias requires_grad=true，finally 核所有 flags、grad=None、全参数/buffer 字节及每行 linear 绑定恢复。称解析反向/自动微分参考，不能称 BP-free。
7. 逐行 m,dm,q,dq,e,de 的已返回 F64 数值转换成精确 Fraction 累加。gJ=−Σdm/(5Σm)，gQ=Σdq/512，gD=−Σde/512；绝不平均条件 CE 梯度来代替根目标。
8. 用三向量凸包中距零最近的 h；穷尽三个顶点、三条闭边及可行非奇异内点，精确 Fraction 比较和固定字典序打破相等。奇异 Gram 不强求逆。核 gi·h≥||h||²；h=0 只判定所保存三向量不存在共同严格一阶上升方向。
9. 唯一步长 scale=min(1,(1/16)/||h||∞)，h=0 时1。64坐标各仅一次 F64 舍入；越过固定 L∞ 半径时一次朝 old 的 nextafter，再精确核实际储存差≤1/16。所有实际 gi·stored_step 重算并保存，即使非正也不重选提案。
10. 上述方向结论仅关于返回的浮点参考梯度，未知真实梯度误差不置零。无全域 Hessian/Lipschitz 证据，不消费旧 scalar V3 下界，不把参考上升标记作为真实验收。
11. 每输入15个实际 Dense 调用，384个行等价项，646432前向MAC；每seed512图和1536个反向API调用；三seed合计1536图/23040实际Dense/992919552前向MAC/4608反向API调用。反向MAC未计数并明确为null；三次 reverse 的完整实际wall/CPU与最终全程wall/CPU另报。
12. 每行保存完整320参考 P/G/pixel/R、3标量/3×64梯度、15层的实际输入输出身份与反向调用完成状态。训练数据/模型必须由独立已冻结入口作首末字节准入；本组函数不是独立来源/进程监督器。
13. 第一异常、observer 与 flags 恢复异常、配额或日志错误均保留；失败不追加第二次求导或另一提案。最后输出写入计入完整外层窗口，不把行内或写入前快照冒称全程。
14. 后续 B 组使用原实际 batch-one q+ full endpoint 算子重新生成新旧完整律，单独验收严格均匀512 root净CE增加、mean quality≥原值、mean pixel≤原值。所有seed均评价；零步允许但不能通过严格净CE门；所有负行保留。
15. 独立数学对照：/home/qian-qi/.cache/ndu-uniform-root-risk-gradient-282018167c22-v1/source_v1/ROOT_LAW_BIAS_GRADIENT_ZH.md；作者理论不替代本组实际运行证据。
