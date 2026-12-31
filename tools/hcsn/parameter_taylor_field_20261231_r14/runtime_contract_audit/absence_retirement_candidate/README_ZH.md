# R14 独立当前缺席退役候选

源文件已准备；未安装、未运行。请先读 THEORY_ZH.md 的终态定义及 PROTOCOL_ZH.md 的执行边界。

本候选保持旧 pre-science 合同及其失败。只有两个真实当前缺席观测、两个持久未来 fence、原 worker 终态与原 source/input/job/account 前后核验都成立，才允许新的资源终态 RETIRED_ABSENT_HISTORY_UNKNOWN。若资源存在，本操作不会释放它。

proposed/ 包含完整10份源码；registration/ 包含34-file control和29-member compute清单、独立scope policy及两份launcher候选，原全局配置和reuse身份一并保留。没有全局release-map更新，没有旧观察白名单扩大，没有科学重放。

上游原件：
- a8fa2e9bfc9fe09fc141b0a0978df57bc110a034：未部署的精确源码族修复候选。
- e4e2c0a5b3079ae88cfd24a5588e8f0c94f6cc3e：新增40行阶段链、实际只读查询返回及新失败范围。
- 71269a13d2c28ead5f25c9873eaa12df0f05faad：四份adapter/runner原文及精确版本差量。

原当前科学结论仍为未知。新候选的零执行计数不能用来把原未知科学次数填成零。

325d 后的限定修订见 ROUTING_REVISION_ZH.md：原 R14 的旧生命周期入口须在外层精确隔离，其余请求仍原样委托。当前仍未激活或执行。
