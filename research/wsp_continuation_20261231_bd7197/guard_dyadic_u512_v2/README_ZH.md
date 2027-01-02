# 原始 F32/F64 字保护的原生 u512 源提案

完成项：Root 的 TINY/dyadic 引理 R2 独立数学审查通过；新增两个原生入口的 author、原字输入 ABI、纯字节 packet API、证明与静态成本、正式 SDK 接线和下一阶段门已写完。

**尚未生成新 Core，没有新 Hepta parse/verify/compile、SDK、VM、native 或真实数组资格。** author_guard48.js 仅通过一次 node --check；其他文件不因此获得运行资格。本目录的 MATH_REVIEW 审查 Root 的独立正文，不是作者替自己签 native 源通过。

## 原始输入的消费

- row入口读96个原始F32字段字、48个原始F64特征字、原mu与原sign，自己解码和检查域。
- budget入口读原F32字段及原parent各96字、48个原RMS F64字，精确两行居中、RMS正性和父锚L1检查。
- 宿主packet_layout.py仅拼接已有bytes，不生成整数系数、不重新求特征、不采用调用者的合格布尔。
- 所有输入只读；scratch为新1024B独占缓冲。数学失败、输入不支持、格式失败分开。原模型事务/完整恢复不由这个核取代。

原 TINY 不被丢掉：在域内精确比较是 D*P >= D*(Q+mu)+99*V+1。max_grid432和幅度前提均在原生内部检查；未满足时不声称原guard数学失败。原始sign与mu的任务语义、整容器SHA、old24、原父身份和实际F64消费者验证仍由已冻结任务闭包提供。

## 文件

PROOF_ZH.md 是实现证明和移位/循环界；ABI.json 是完整输入输出与拒绝语义；SDK_ROUTE_ZH.md 指向已读329f真实API；NEXT_STAGE_PLAN.json 保留所有执行门false。source/author_guard48.js沿旧9个u512 helper函数对象新增10函数；source/packet_layout.py仅处理字节。original/保留旧author、Core、qualification_phase和来源清单，theorem/保留Root R2原字。official/是本轮API核对的固定官方源码。

当前355案例/表示符合workload.v2的512上限。若Root另准两表示完整evaluate(built,built)，710逻辑决定对应1420 VM+1420 native、4 compile，不是旧18次资格。完整参数域证明与实际输入资格分开，不能由边界fixture替代。

## 保管

旧作者/旧Core与Root原证明均不改。新author曾在掉线前本地写入并通过语法检查；Root随后报告容器已替换、旧/dev/shm消失。本包的权威交付是不可变Git tree和逐blob读回，不能称当前本地全包已物化。没有H process、科学派发、Git ref更新或公开capability。
