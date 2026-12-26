# 局部参数场 actual verifier：独立静态复核

本次只读审查五份源码，没有读取 actual 输出或第三面板数组，没有模型调用、拟合或新增测试。范围是数学公式、记录 schema、计数与既定门的连接；这不是实际执行成功的回执。

| 文件 | SHA256 |
|---|---|
| verify_actual.py | 29ace7447b1fc5fe6bae113a3e7e290f9dc28af64987e4e42acb57953e9dd954 |
| verification_records.py | adf7e47bac5c4d85a4cd5c9e8cff13ad81af154e6fee2d6ee72d920e9c776c43 |
| verification_observations.py | 7642bfa324dc216e4c3b11bfda30785d096949a6a9c1b5b7ced60a1f387c1ee7 |
| verification_execution.py | 987219fe739165e9d21e253471d36bca76caa8bbf5d7ff3d19750e40fc525f90 |
| verification_math.py | 423108af8cd371fce4c369a7c5439cd25b02359faf18a1c591661e1a4335786d |

绑定 actual manifest a1568e825cadb79e7324d4094e5864a430d26d24a6a25b55266cab365ca70dba。未发现阻止所列版本使用的明确数学或 schema 实错。

完整词表等价 NLL 使用真实标签 logit；标签在可写集外时不把冻结桶当标签。KL 为 Δlog Z−E_parent Δlogit。top1 将冻结最大 logit 与可写列共同比较，平手取最小原 token ID。路径概率同时检查 log-domain 和 exp-domain 的原 .95 门，没有给科学门附加比较容差。

greedy 核对每步 prefix 等于 prompt 加已生成 token、生成 token 等于相应实际 argmax；核对无提前 EOS、最终 EOS 或最大步数停止，以及完整目标序列。teacher path 与自由生成分开。六面板行数合计 304，teacher 33，总静态行数 337；模型调用数为 19+33+Lb+Lf=52+Lb+Lf，field 调用数为 6+1+Lf=7+Lf；基础 token 数 304×128+33×128+33×32/2=43664，另加两个生成前缀总长，均与代码相符。

来源、输入、候选、保存数组 dtype/shape/raw SHA、完整父状态、77 tensor、module/gradient 元信息以及事后文件身份均有独立记录连接。旧风险是 64/96 与 32/96 加权的 half-mean-square，原 2.5e-5 门保留；保护 max-logit、NLL/top1 和每个面板 mean-NLL 的原门独立判定。执行完整与科学成功保持分开；此前拟合 provider failed / post-input unconfirmed 不被升级。

复核边界：原完整冻结 logits 没有逐项公开，等价压缩依赖保存的完整数组比较和 hash 回执。独立 F64 field 重算可能改变最终 F32 平手，因此代码分别检查独立数值重算、保存 correction 导出的精确 F32 写入和实际数组。该数值近似复核不是全域 F32 实现证明。第三数据只核对冻结 offset、保存 provenance、token 范围和重复上下文，不重新 tokenize，也不声称语义独立。实际结果须在执行终止后另行验证。
