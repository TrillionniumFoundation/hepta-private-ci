# 批内共享正确文本图像子表达式：实现与资格草案

## 状态与对象

本目录只含未执行候选；原26份训练源码、三个已完成fit、V1未知启动与正式fence历史全部不改。新模块复用原 draw_batch 与 psi，仅替换条件信用中的重复 image_refiner 子图。没有额外抽样、训练数据或部署菜单变更。

固定数学依据是 SHARED_COUNTERFACTUAL_ZH.md 的同函数共享链式式子。资格针对局部子表达式重用；不重复原24棵完整均值参考树，不把新的数值对照称为另一套均值证明。

## 缓存合同

缓存在一次 credit_losses 中创建并消费，不跨batch/参数更新。所有target-blind路径已经结束，才读取同一标签张量。每个输入行的所有根T-prefix共用 h、draft image/logits、correct label，因此只对排序unique行计算一次两层图像MLP及sigmoid；没有T时零额外图像调用。共享图像与上下文均保留梯度。

actor仍按原lane和其 text probabilities 计算；prefix/suffix p-score、detached Q质量、原联合质量、实际部署费用和独立critic部分梯度不改。所有原T行必须映射到正确union位置。返回整体actual Work库存，新增 unique_t_rows、image_union_rows、credit_image_forward_macs、credit_actor_forward_macs。各suffix的actual_forward_macs现在只记录其专有actor调用，共享图像费用只在整体账本计一次。

对本轮保持的midpoint_q_integrand，精确保留的数学对象仍是已声明p-score积分量；不变成对q目标求导或消除有限格点偏差。不同GEMM批形会有末位舍入差异，实际资格按预先固定容差核对，不预设600步Adam轨迹逐字一致。

## 保存记录的动机

已完成未共享训练的保存记录审计（无模型重跑）给出：

| seed | T-prefix N | unique行总量 M | 原CF MAC | 可省重复image MAC |
|---|---:|---:|---:|---:|
|7103|24662|13225|128636992|56361536|
|8207|24004|13116|125204864|53656064|
|9301|24445|13069|127505120|56060928|

这是沿旧保存轨迹的成本重计。共享后真实新训练的N/M、预算端点与指标必须重新据实记录，不能把这些节省当成已经获得的新更新或收益。自然正确TI图像的潜在可复用量分别只有8/2/2；当前候选不复用这条路径，以保持一次确定的图像批处理和清楚的图所有权。

## 预定有限资格

使用固定三fit已经保留的训练输入、初始或闭合checkpoint，不开验证集。新runner落盘后再核正式PLAN与全部文件身份；以下是其固定设计：

- 8个强制布局：无T（含STOP/I/IT）、单一T、同row多T、T的初始token不同、两row混合、实际正确TI、错误TI、union含索引空洞。两个固定参数状态各覆盖一次，共16例；每例2row×4lane，旧/新独立模型图。
- 另2例回放原保存格点表：7103第1步、8207第421步（使用其MATCHED_BUDGET第420步状态）。每例32row×4lane；双方恢复同一已保存采样状态，记录实际cells、RNG前后与已保存路径关系。
- 总计18对、396个完整22张量梯度对照；旧/新合计768条selected路径。没有optimizer或完整tree调用，没有新统计样本含义。
- 原/新target-blind路径的route/token/leaf/fees、概率与logp、RNG必须一致。correct-token actor保持原row布局和概率核；新共享image值的舍入误差单列。
- 正向model/critic surrogate的逐样本视图与scalar loss关系都检查；梯度分别保持18模型张量和4critic张量的部分导数。所有梯度对照预用已有atol=2e-9、rtol=2e-7；记录每项误差且首失败停止，不按结果调阈值。
- 每例核真实returned/attempted Linear调用、原5216N与新288N+4928M，不只核理论公式；无T零CF、actor次数与选中路径工作量不变。
- 资格总前向MAC由实际行/层库存报告；后向MAC仍未知。额外索引/图管理与实际wall单列，不能从Linear MAC推出普遍加速。

## 后继效果检验的范围

兼容资格闭合后，用相同三个seed、初值、批次、600步和学习率固定新训练，原未共享三fit及旧iid_zero作为保存对照，不重跑基线。不选择seed或checkpoint；同前向预算的闭合更新端点与600步结果并列。保留全部正负差、FP/RNG分歧、完整计时和费用。当前候选不承诺效用改善或训练提速。
