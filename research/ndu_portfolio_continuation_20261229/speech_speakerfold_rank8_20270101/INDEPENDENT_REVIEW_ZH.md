# Rank8 训练 speaker 折外读出：独立静态审阅

## 结论与固定身份

对候选 `e4701ca599253db26b34f7dfadaaaed05634aeb8258cb6d68dc0c2c09c4f95b4` 未发现阻断其按既定包装器进行一次有界实验的问题。本结论是源与已有合成资格的独立审阅，不是自然语音实验结果或生产采用授权。

本次完整读取新增 `rank8_math.py`、`rank8_runtime.py`、`run_rank8.py`、`qualify_rank8.py`、`PROTOCOL_ZH.md`，并核原 `readout_math.py` 的损失、共同 NDU、保留门和选择逻辑。42 件源共 310001 字节全部逐 SHA 与外部冻结清单相符；其中原 36 件继续由 9915839 科学清单绑定。身份明细见伴随 `INDEPENDENT_STATIC_IDENTITIES.json`。没有再次逐行审读全部 36 件历史源。

现有 `QUALIFICATION_CONTROL_2.json` 的 SHA256 为 `5b9e970568bd7e04610018b5681f4581ebf897dbc99316408966600c89a7f9e9`，27 项通过；其中四个源身份与本候选相符。它记录 15 次合成操作、4 次 PCA、8 次 ridge solve、2 次折回、1 次双路径预测，0 自然模型、0 NDU 根，耗时 0.471577326010447 秒。本审只读回这些原件，没有重跑。

## 数学与信息边界

四折都先从 fit48 计算均值、PCA 和投影标准差，再拟合四个固定 lambda。held16 不参与该折子空间或系数求解；每个 lambda 的 64 行 OOF 恰覆盖一次。全 train64 的重拟合发生在 CV_SELECTION 封存后，且仅重拟合被选中的一个 lambda。validation 前向和损失受 CV_SELECTION 门控；test 前向和损失受最终 SELECTION 门控。原 loader 为身份核验读取各 split 字节，实际 speaker 元数据用于训练分组及不相交检查；这些读取已明确记录，不被说成没有接触文件。

代理是带 prefix mask 和逐样本有效长度权重的 atanh-ridge。截距也受正 lambda 惩罚，所以全空 mask 组仍是唯一零解。标准化后的 rank8 系数惩罚不等于原 64 维权重的各向同性惩罚，也不等于直接最大化共同 NDU；协议已区分。

令原 hidden 为 h，训练均值为 μ，PCA 投影为 P，尺度矩阵为 D，系数为 B、截距为 b。折回 W=(P D⁻¹B)ᵀ、b₂=b−μPD⁻¹B 与 reduced logits 完全等价。代码核 logits、tanh 输出双路径，最终选中头另经真实 Torch 完整前向核同一固定容差。该检查不扩展为未选中头的 Torch 数值资格。

选择使用原共同 NDU 和既定 80 次 F64 二分。它是固定数值规则，不是区间分离证明或连续 lambda 空间的全局最优证书。固定训练/validation MSE 保留门、无可行候选返回负结果、实际完整前向重新验门和拒绝时精确回滚两 Tensor，均与声明相符。test 仅影响报告，不改变采用选择；历史 validation/test 已暴露，仍是开发数据。

## 计费与失败记录

独立形状代数复核的上限为：

| 项目 | 上限 |
|---|---:|
| PCA/SVD | 5 |
| 9 维 solve | 849 = 16×49+65 |
| 参数折回 | 17 |
| 双路径 head 行 | 448 = 16×16+3×64 |
| 模型 B8 前向 | 72 |
| 共同 NDU 根 / 二分步 | 15 / 1200 |
| 声明 dense MAC | 628688704 |
| backward | 0 |

MAC 合计包含模型、SVD 重构/正交核/投影、ridge 的 Gram/RHS/残差、折回和两条预测路径；SVD/solve 算法本体与逐元素/I/O 开销明确不属于该 MAC 总量。调用前 attempted、完成后 completed；未完成操作留在 pending，不能在失败时填零。科学费未扣入原共同 NDU，不能据本账宣称成本最优。

新目录、源/input 前后身份、封存选择、仅末层两参数变化、异常回滚、证据容量和 450 秒科学界都在入口内。整树监督和资源限制仍须由独立执行包装器兑现，本审没有将源内计时替代包装器资格。

## 解释范围

该实验检验固定原 encoder 下的低维解析 head 泛化；原 encoder 已见过训练 speakers。它不是整个 encoder 的未见 speaker 试验，不是多模态条件生成、动态 NDU 控制或感知/语义语音质量证明。silence 被采用必须继续记为没有获得超过静音的内容改善。即使 rank8 得到开发 MSE 改善，也需按预声明结果范围报告。

本次独立工作：0 候选导入，0 新 SVD/solve，0 模型调用，0 新 NDU 根；只读源、原资格和 SHA，以及形状预算代数。
