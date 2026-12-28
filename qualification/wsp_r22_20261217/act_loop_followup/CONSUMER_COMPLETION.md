# 实际 evaluator 与 ACT 质量主门：续审完成

这是act_loop_audit/TARGET_CONTRACT.md之后的补证，不覆盖或改写其“顶层evaluator尚未绑定”的历史观察。本次直接通过正式h读取当前已固定runtime的resident_evaluate.py原件：48529字节，SHA953e43e2df527f48ae02dcff392e696871c61ac7d651ded48c582b916f00359e，与原runtime inventory逐字节匹配。完整审计副本位于runtime_sources/resident_evaluate.py，原执行路径没有修改。版本token及依赖源码身份见CODE_PINS.json。

## 数据依赖已经定位

| 部件 | 实际行为 | ACT是否参与PRICE主评分 |
|---|---|---|
| evaluator单条outcome | parent_probs的argmax与target构造parent_correct；action_observation校验v2 profile并输出action_head_brier | ACT Brier被记录，与PRICE Brier分字段 |
| promotion.assess | 在固定窗口结束后读取candidate_brier、parent/calibrated_parent_brier、classes、hit、时间与path覆盖；执行sign与样本门 | 不读取action_head_brier或ACT recommendation |
| parent_calibration.assessment | 对同一观测比较calibrated_parent_brier与candidate_brier | 不读取ACT |
| price_baselines.value_assessment | 比较同窗laya_candidate、frozen_parent及其他PRICE基线的Brier | 不读取ACT；execution_profitability_proven=false |

这些依赖均与现场runtime pin一致：promotion.py SHAa3d9ceb8…、resident_parent_calibration.py SHAb8de3e60…、resident_price_baselines.py SHAe6b39383…。原源码明确statistical qualification只是shadow提案，canonical owner仍必需，没有自动交易切换。

promotion的原窗口/样本/覆盖/时钟/PRICE主改善/sign/基线门没有被本审计改动。ACT输出的profile与probability合同错误仍可能使单条观测失效；“主评分不读ACT”不等于“任何非法ACT内容也被接受”。这里讨论的是保持输入/时间/原PRICE结果和有效ACT输出合同的合法编辑。

## 可以得出的因果范围

固定encoder/scorer/PRICE校准，单改ACT末层只改变ACT输出。原模型没有ACT回馈PRICE的推理路径，ACT训练阶段也显式冻结PRICE和上游。对同一组有效、固定的PRICE观测字段，以上主判据得到相同PRICE改善统计；ACT正确性Brier即使改善，也不会作为单独效益项进入这条qualification判断。

这是一项目标集成事实，不是证明ACT毫无用处。ACT研究输出可以由其他明确消费者使用；当前只绑定了此resident预测/owner接口和future-price资格路径，未声称穷尽任意外部服务。不能把未经检查的外部NDU控制器自动算进该模型图。

对端到端收益不足，至少应把“参数不能达到当前推荐门”和“推荐/质量尚未进入价值控制目标”分开。前者已有四态预算外包；后者不能靠在相同正确性CE上反复更新权重自行补齐。若未来接入真正ACT价值门，必须先固定其目标是父答案正确、当前候选答案正确、还是具备费用/停止/风险约束的终端效用；不能将名字为ACT的两通道映射成Call/Put。

## 缓存与下一步边界

原source94的394→40选择已按原algorithm逐项复现，但此候选没有保存parent-action-cache回执，原job没有cache-input引用，明确的worker输出文件也不存在。即使其他合法parent缓存后来可用，它只含parent logits，不含source94的PRICE相关hidden。详见CACHE_INVENTORY.json和SELECTION_AND_NEXT_FAMILY.md。

本次没有新encoder或head计算、没有改训练/评估服务、没有编辑候选或资格记录。源码续审关闭了evaluator来源缺口，没有关闭未来质量或NDU数据缺口。
