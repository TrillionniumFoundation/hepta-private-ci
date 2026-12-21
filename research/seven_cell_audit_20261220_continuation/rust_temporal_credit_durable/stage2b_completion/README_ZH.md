# A4b Stage2b-1：原 temporal completion 的冷数据 codec

本切片基于已发布 Stage2a（8176ee3ecee54ac72afd3ceef9745b32671a7c01），只新增独立 research crate 的 completion、wire、错误编码及四项实际路径资格，不改产品 frame store、A2 数值路径或 A3。

ScalarCreditCompletionV1 保存原 ScalarCreditAttemptV1 与可选 HEPTACH1 payload。schema 固定为 hepta.scalar-credit.completion.v1；Routed/DENY_ALL、单坐标、至多一次 credit 是明确的版本限制。错误表保存原 TemporalCreditError、PlasticityError、HeadAdapterError、CellHeadError；不认识的新类型会拒绝，不能静默归一成通用成功。

cold decoder 只执行 canonical JSON、已有材料 pure inspect、严格 HEPTACH1 decode 与关系检查；没有 learner 构造、credit 调用或 candidate constructor。候选权重与原收据 delta、原参数身份、下一代、冻结的非目标参数关系逐项核对。这是历史关系验证，不重新计算 delta 或补造原 attempt。

## 实际验证

原 job 1a2969f448b-d253-204a（completion_round1）4 passed；独立审阅后补 DeadlineExceeded 与原 elapsed_nanos/1000 > budget 的纯字段关系，在新目录 job 1a296a395df-d253-20ac（completion_round2）再次 4 passed。原4/4、格式化和完整源码留在 review_baseline；两个执行不是8个独立科学样本。

实际链路是 A3 from_current 冻结来源 → new(material.borrowed_inputs()) → propose → cold 往返。propose 当刻未再次执行 A3 CURRENT 复核，也未进入 source/model authority 或 typed journal；这些仍属 Stage3。每项直接调用实际 A2 propose 一次：

- Candidate：严格回读实际下一代 payload。
- NoUpdate：原零 delta 收据，无候选字节。
- FutureFeedback：原信用错误及 InvalidInput 保留。
- ParameterRange：原信用收据与头适配错误同时保留。

每条原 credit_calls_attempted 都为 1。记录的 elapsed 是原运行测量，不拿 cargo/test wall time 作为性能数据。编码→冷解码等值比较保留完整 attempt、纳秒、收据、错误、候选字节，未把冷解码称作新的计算。当前四条用同一个进程内的 data codec；真正 journal/witness 冷恢复属于后续整链接线。

完整317输入manifest、原stdout/stderr/result、preformat snapshot、父7文件与精确差分保留。最终 just fmt 后未重跑测试；旧材料3项未在本次再次运行（两轮各4 passed/3 filtered out）。原raw fixture pins 是通用runner保留的旁证，不是本次重跑raw测试。

新来源受控，未使用实际用户轨迹授权，也不表明训练收益、选择、采用或RSI。artifact fixture 临时目录随后清理；本切片没有另存它们的二进制。下一切片复用原Store并保留真正的admitted/completed journal与witness，不从冷数据重建live许可。
