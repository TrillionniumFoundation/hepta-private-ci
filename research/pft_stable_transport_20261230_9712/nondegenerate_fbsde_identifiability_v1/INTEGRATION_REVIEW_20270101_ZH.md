# 非退化耦合 FBSDE 证明的独立审阅与最小整合

## 本次整合范围

来源为公开仓库 `TrillionniumFoundation/hepta-private-ci` 的 `research/pft-joint-transport-20261229-9712` 分支，固定 head `7976ff9cb95879163d0eb0cb7150477beb18eac9`。两份原文按原路径逐字保留：`nondegenerate_fbsde_identifiability_v1/THEORY_V1_ZH.md` 与 `nondegenerate_fbsde_independent_peer_v1/STATIC_REVIEW_V1_ZH.md`。本次只补来源记录和此静态审阅，不合并整个分歧分支。

完整来源身份、字节数及 SHA256 见同目录 `INTEGRATION_PROVENANCE_20270101.json`。发布前固定 main 的完整叶路径检查确认两个原路径和原 blob 尚未存在；这是一次加法整合，不删除历史记录或覆盖现有实现。

## 已核推导与结论

证明回答历史参数反演的结构性问题：即使扩散严格正、前向漂移真正依赖后向过程、给定系数的 FBSDE 平方可积解唯一，端点或有限网格观测仍未必能唯一恢复任意时间参数场。

模型 `dX=(theta+alpha*Y)dt+sigma*dW, dY=Z*dW, Y_T=X_T` 在 `0<alpha*T<1, sigma>0` 有显式解。令 `D=1-alpha*(T-t), I=int_t^T theta`，构造 `X=D*Y-I`。Ito 验证给出存在性；`K=X+I-DY` 是终值为零的平方可积鞅，因而证明相应解类的唯一性。

零积分连续扰动 theta 保持端点和整条 Y/Z，改变中间 X；终端分布只能识别积分 M。终端方差为 `sigma^2*T/D(0)`。有限观测网格仍允许每个区间上零积分的连续扰动。选择 L2 最小改动代表需要额外参考参数与度量，不能宣称恢复了历史真值。

本次全文逐式核对 D/I 符号、适应性、平方可积条件、唯一性、逐路径等端点、终端方差、有限网格构造与 L2 正交投影，未发现必须修改的证明错误。已有独立 peer 同样保留了 L2 与连续参数类的限定。本结论不自动推广到任意有限维参数模型或特定 LLM 的全部权重。

## 与解析控制的关系

此结论限定从观测恢复历史未知参数的能力。已知被动律、明确动作与费用合同下构造 matched-control 最优反馈属于另一个问题；前述不可辨识性不是该构造的反例。新动作、新观测或额外先验能够改变可辨识问题，但必须明确新增信息，不能由原端点记录中凭空恢复。

## 背景链接与验证边界

原证明最后一节引用来源分支内其他研究。这些原相对链接保留为历史原文；那些背景文件不属于本次复制或全文审阅范围，可从固定来源目录查阅：

https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7976ff9cb95879163d0eb0cb7150477beb18eac9/research/pft_stable_transport_20261230_9712

本次是证明审阅与来源字节核对，没有运行数值模型、checker 或云任务。仅使用公开仓库材料，未引入私人账户、Library 身份或其他私有仓材料。
