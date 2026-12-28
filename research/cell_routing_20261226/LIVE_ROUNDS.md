# 把现场复跑的中断损失限制在四条公开请求

[旧记录](MASSIVE_ONLINE.md)的三模型全量运行曾在汇总前中断。本轮只处理[公开任务](MASSIVE_DATA.md)。授权、主机独立性、结算资格均未改变。三组模型各需运行 712 条本地 SDK 请求，设备上一个 GPU 串行前向。计数区分域选择前向、工具返回后前向与只有一个选项时的直接选择。每组 178 批，每批四条，提前冻结两种学生的预测。四个独立 SDK 调用全部通过后，按真实返回顺序更新。重算和恢复均不增加模型调用数。

## 重启规则

- [执行器](live_rounds.py)为单一写入进程设计。每批存动作编号、预测、完成顺序、观测用时、前向计数和上一批摘要。写到同目录临时文件并同步，使用排他硬链接发布，再同步目录。失败后重新读取连续前缀。未完整发布的临时文件不参与计算。若在模型调用后、发布前中断，最多会重算四条公开请求。本方案不能用于会产生外部副作用的动作。
- 加载时按批次重新计算更新前预测，检查来源顺序、模型和原始公开动作是否一致。每条有效更新后重解正规方程核对。更换模型前后根据记录恢复学生。完整汇总缺失则可从 534 批重建。已有完成记录不可覆盖。完整撤回只作用于这次内存学习状态，已发布的公开测试材料本身不做删除声明。
- [分离核对](live_round_check.py)重查每笔动作、重构当时建议及完整支持者表，并在三次模型交接时用样本空间的对偶解核对读出。函数复用同一个学生实现，不能当作独立消费者或远程运行证明。第三方若仅给出一套无签名文件，无从区分重放与新前向。最终报告必须附实际进程运行来源。
- [单元测试](test_live_rounds.py)在临时目录使用历史动作和人工计数，覆盖六次中途恢复、最终重建、重复写、缺批、错序、错误归属、摘要不符与时间检查。测试中的 534 批不计为现场 SDK 调用。

## 运行

按[原方案](MASSIVE_ONLINE.md)准备相同校验值的 SDK、公开文本、权重和设备产物。加载保存在本目录中的分片特征，用 NEIGHBOR 指明按 sdk_source.json 固定的源码根。home 下使用 panel/local_text93.json、s、q、m80、implementation/engine.so 和 biased.so。设备二进制严格锁定为本次 CUDA 12.0、sm_89 的产物。启动进程不提供外部服务密钥，禁止发送追踪。下列三行按次序各执行一次。运行中断后从未完成的模型继续。

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export OPENAI_AGENTS_DISABLE_TRACING=1
python3 -B -m unittest test_live_rounds
python3 -B live_rounds.py "$home" "$journal" s 178
python3 -B live_rounds.py "$home" "$journal" q 178
python3 -B live_rounds.py "$home" "$journal" m 178
python3 -B live_rounds.py finalize "$journal"
python3 -B live_round_check.py "$journal"
~~~

若入口动作与旧记录不一致，会保留原有前缀并停止该批。该分歧需要单独审计，不会填回缓存动作。这里仅报告重启实现与离线回放验证。现场结果另列。
