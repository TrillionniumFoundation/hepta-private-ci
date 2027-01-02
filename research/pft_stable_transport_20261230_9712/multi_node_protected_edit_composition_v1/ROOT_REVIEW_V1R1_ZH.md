# Root 独立审阅：多节点受保护编辑合并 V1R1

状态：PROOF_REVIEW_COMPLETE；本审阅没有执行模型、Jacobian、矩阵求解、策略/PMF、原生程序或部署。

## 读取与版本身份

Root 完整读取 V1 主文 c0ebf80d931d07aa96b9d925e25e6d463d30e541（22,745 B），完整取得并核对 V1R1 ec0a44e61766f0c3d6fd632c6708eb991ce490c6（22,912 B，SHA256 05bca43d44725a1c8a30b8b07255845a90f3be8fe0d83e16b070cc54ef971bd9）。逐字重建证实 R1 只含两处绝对 margin 与残差阈值的澄清，数学界和反例未更改。算法合同 R1 470c2876596562a8a7e36f940e4cc9cb49d8b766（14,641 B，SHA256 dede7dd6ad4d0925e920193098e7fad6b4d6eba46ae73f0e23c27f10d14b202d）已全文读取。

来源阅读身份表和 primary 来源表也已全文读取；其中的 11 件历史源码/研究原文属于作者本轮读取范围，不将阅读身份表本身计为 Root 又读了这 11 件全文。前一非线性回缩证明和合同已在独立阶段全文审阅并发布至 6af19b46f29b443c6bb238c235a7eb0ad59a94ba。

## 数学核验

1. 线性给定提案的必要充分条件是对同一个完整算子直接核 AVα、BVα 和全部竞争 margin；绝对阈值先扣父 margin。各自完整 Av_i=0 的确可组合，局部不同 A_i 不具备该结论。
2. C1,1 混合矩形界的逐次积分正确，每对交叉项至多 L||u_i||||u_j||。域必须覆盖整个需要的混合区域；仅单条射线或父点 Hessian 不够。
3. 缩放弦误差的积分给出 Lα(1−α)||v||²/2；α∈[0,1] 的限制必要。与混合项相加得到主文 (3.3)。G(x,y)=xy 与 x²y 两个反例分别排除不相交坐标和父点 Hessian 零的错误合并推论。
4. 存储和原生误差界使用对应邻域的导数界，并把父与候选执行误差都计入；正数误差上界不证明逐字相同。
5. 两分片 pooled-CVaR 反例的全部有理数可手工核对：局部增益分别 7/40 和 1/80，但完整混合的 ΔJ=−7/400。固定 η 的可加性、sup 与求和的不等式、正权条件下公共最优 η 的等号条件均成立。
6. 共同 η 的 slack 恒等式和固定有限增广 DAG 上的候选占用 telescoping 恒等式成立；要求同一联合候选轨迹分布，不能直接累加各节点旧父占用记录。
7. 合同把数学条件、实际存储、执行/效用验证与权威提交分开，完整保留 stale、失败和 UNKNOWN。它没有实现外部 owner CAS，也不授权自动回放未知作业。

未发现当前主文推导中的实质错误。上述是数学与源接口审阅结论，不是对任何实际多节点候选的通过结果。

## primary 核对

Root 通过作者托管 PDF 独立读取 Rockafellar–Uryasev 的 CVaR 变分公式、Theorem 10 和相关凸性范围，并核对作者出版目录中的 Journal of Banking & Finance 26/7 (2002), 1443–1471 元数据。实际 PDF 首页注明 Version of November 28, 2001；没有把它称为已读正式刊本。

- https://sites.math.washington.edu/~rtr/papers/rtr187-CVaR2.pdf
- https://uryasev.github.io/publications/

该文支持 CVaR 的变分定义；本包的多节点界、反例和合并合同在正文自含，不能把全部工程结论归给该文。本文不是投稿引用列表。

## 当前可发布范围

可发布主文、合同、来源与静态版本核对记录。实际共同域常数、完整保护、真实联合模型/策略、完整机器成本和外部权威提交仍需取得。已知的云端 UNKNOWN 与 HIA worker 未启动状态不因本证明改变。

## 保全核对

Root 已完整 GET 并核对包内19件 Git blob的长度；18条最终 manifest 身份逐项匹配。Git中的完整base64原件解码得到55,753 B，SHA256 37b6e3b600734dfeadcd5db83b541cca78cfb4abb1c4b7259b9524d4ea093d1d，与归档重建清单相同。较早 LIBRARY_UPLOAD_STATUS_V1.json 保留当时尚未上传的历史，后续成功状态以 LIBRARY_CURRENT_STATUS_V1.json 为准。本次Root未重复运行ZIP成员解包或Library上传。
