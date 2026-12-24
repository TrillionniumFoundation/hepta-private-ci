# 首错保留补丁的严格范围

基底是实际部署 adapter SHA256 88cd82b7cf72fe78644b87246a14e0b123224358f9d6f53a560eb3fef0d9a00c。
补丁只把 Ledger.problem 中 error_code=? 改为 error_code=COALESCE(error_code,?)。SQLite同一 BEGIN IMMEDIATE 事务内，原 state 转换、updated_at、每次 observation_problem 事件均保持。
第一条未解决错误保留；后续完整回执校验仍由原 Ledger.reconcile 清空 error_code。终态仍不因新观察错误改变。
该差异与固定 hepta-runtime 8851e601… 的 tools/cloud-compute/colab/hepta_colab.py 对应实现一致。这里只提交 patch；不复制/替换完整已安装 source，未执行资格。
不回填原5e的HTTPError，不删除FileNotFoundError事件，不修改 receipt/manifest/submit_attempts，不改变UNKNOWN状态，不恢复已不存在的云字节。
如需要实际部署，应新建完整 release并按已有 dispatcher闭包策略审核，不能覆盖原release、更改旧runner或把源码已审当成已部署。
