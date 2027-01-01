# Stage A：原 TRAIN 两参数可行域

研究日期2027-01-01（America/New_York）。本包仅准备，未运行Stage A。Root唯一派发；review和admission模板为false，不能当执行准入。

## 数据与目标

九个原文件479120B，原384 TRAIN、每表示354保护行；只用原saved-q、父/当前字段、RMS及原约束。没有64流/1536评价面板，不把已暴露流当新holdout。混合JSON中的label和latent字段会被解析，但不参与构造、选择或目标计算。未消费NPZ成员只做CRC/SHA。

保持当前primary的old24字，预算相对原zero-q parent，总加权L1≤4。后24列采用a′=γ+α(a−ā)，α∈[0,1]、γ≥0、全部a′≥0。输出两组370半平面、354行完整ID/角色、α=0精确区间与有限F32 half-word内收范围。空区间/网格是有效阴性结果，不证明二维家族无解。原点(1,ā)的708行精确保护条件失败则按来源/构造异常终止。

## 计算范围

原helper7754B不变。严格stdlib NPY/NPZ解析；F32/F64转精确Fraction。每表示derive/interval/grid各一次，最多4个原helper二分、每个最多31轮。独立参照用全48列重算708个margin及尺度；独立bit_length/整数商向内舍入验证F32首末与相邻字。没有solver、候选选取/物化、实际score、model/filter、训练、RNG或新样本。这些有理运算有实际CPU成本。

结论只涉及已保存特征的参数条件，不证明实际F64点积观测包络、特征生成误差、新候选资格、ACT/ESCALATE、未见分布或金融NDU。

## 正常私有云路径

安装CLI为 /home/qian-qi/.local/bin/hepta-compute。正常plan/execute/inspect/collect，固定 --colab-private-inputs-v1 --timeout 60，不改profile。entry单独传；9data与helper/protocol/descriptors/freeze/review/admission共15件走正式private manifest，不把私有data嵌入源码。

云Python3.13.18绑定已观察的6536120B解释器SHA，不依赖NumPy。正常private child单CPU、nice15、45/46 CPU秒、1GiB AS；entry再限30s wall（24工作+6收尾）、20/22 CPU秒、256MiB。环境不符即停，不暗换路由。

materialize_once.py仅在ROG新namespace复制原字为0600、AST/compile而不调用任务、构造manifest。Root只替换请求stdin中的最终review/admission，源码和数据保持。当前false模板在mkdir前拒绝。该metadata job不运行科学入口或CLI。

## 保存与失败

每个stem完整半平面和行明细先fsync，失败前缀保留且不重试；15inputs与entry前后逐SHA绑定。私包只含当时的before-child attestation，collect后另核provider的after-child attestation。

ZIP与summary合计<4MiB；完整私包进Library，Git只存源码/合同/hash/安全聚合。内部completed JSON不能覆盖真实外部失败。原helper/proof/binding多尾LF运输副本与精确恢复收据均保留。准备阶段未读原数据数值、未执行任何Stage A函数。
