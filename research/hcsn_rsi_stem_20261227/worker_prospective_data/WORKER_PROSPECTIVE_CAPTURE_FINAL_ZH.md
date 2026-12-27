# HCSN Worker前瞻观察：完整收尾报告（重建说明版）

**RECONSTRUCTED_AFTER_EXECUTOR_RESET。** 本说明在临时目录重置后根据精确恢复的协议、源码和聚合证据重建，具有新的文件身份；不声称其SHA等于原未发表说明的 `e2c638ad…`。核心来源、冻结条件、真实数据及模型均没有因此改变。

## 已实际完成

纽约时间2026-12-27 **07:02:56.095554–08:02:56.096580**完成原60分钟观察；单调时钟时长 **3600.005506147秒**，收尾原因为duration_complete。协议在 **07:17:56.400883**冻结，未来START严格同时满足sequence >260与monotonic_ns >36733712809418。没有延长窗口补标签或结果后改规则。

共1,277条记录、1,137,359 bytes。完整链、冻结前prefix和source SHA均经独立核验。严格未来NPZ、manifest与verification已经生成；ABI已在实际GPU执行冻结worker100M与metadata baseline的scoring-only评价。本说明不展开未来质量指标。

## 全部分母和排除

|阶段|数量|含义|
|---|---:|---|
|小时内新目录|309|跟踪新通知，未重扫既有约8万目录|
|来源变化后隔离|37|均source_version_changed，其中36次在双cutoff后；不是退出失败标签|
|可归因首次START|272|身份、来源版本和归档元数据满足基础解析|
|未通过双cutoff的START|58|全部排除，含此前暴露的44条记录/10个结果及冻结前其他START|
|未来导出行|214|保留资格、来源、可用时间和未知标记|
|正常终结已观察|211|197零退出、14非零退出，其中4行是不支持类别|
|窗口结束未见终结|3|耗时NaN、退出-1、评分mask=false|
|主评分队列|207|193零退出、14非零退出|
|新请求组次队列|206|再去掉1个与冻结前观察请求组重叠的执行|

未来START的4项额外资格排除均为unsupported_executable_class。本批未来终结没有timeout/cancel/signal类别，也没有将这些类别改成普通非零退出。采集另有428次metadata retry/rejection。gap_free_duration_complete=true只表示在所声明观察方式下完成时长且没有触发丢事件/时钟/预算中止；不表示所有主机进程或37个隔离目录都已取得标签。

## 信息重复与实际时点

主队列207个物理执行、207个不同请求组，但仅 **72种16维原始输入**，重复呈现135次，最大同输入18次；次队列206行仍为72种输入。摘要不同不能推出不同任务语义或独立输入信息。类别为Python171、Shell35、文件系统检查1，其余五类0。窗口含研究与协调作业，不代表一般生产或完整RSI分布。

输入严格为首次START可见的8类executable one-hot、timeout/CPU quota/memory max/nice及四个presence。资源是请求限制，不是实测资源消耗；没有终结耗时、退出或未来统计进入输入。

主队列首见START相对producer START的wall-clock差中位1.948ms、P95 69.920ms、最大2839.411ms，符合预声明0–5000ms。确认标签相对producer terminal差中位2.814ms、P95 12.383ms。可评分行均满足START序号 <首次terminal出现<确认label。缺失时间为-1，未知耗时/退出为NaN/-1。

耗时是supervisor-observed elapsed：START记录在Popen前，terminal记录在wait及输出drain/flush/fsync后。主队列耗时中位1057ms、P95 140535.5ms、最大491175ms；log目标为log1p(ms/1000)。退出目标是合格正常未删失完成条件下的非零退出，不能称任务成功或Utility。

这是离线前瞻观察回放；观察器未在线执行模型，START时子进程可能已运行。输入先于label不证明实际推理来得及在作业结束前完成，也不是prelaunch路由干预。短作业的观察选择机制和截止窗口的未知标签必须保留。

## 历史重叠与验证

只读旧TRAIN 39,974与development 6,682行所选opaque request-group/source ID；未加载旧最终test的索引、特征、标签或metadata_json。historical_test_overlap=-1表示unknown，不是false。已检查范围内TRAIN/dev请求组和物理执行重叠均0，冻结前组重叠1。次队列只能称相对于已检查历史的新请求组。

独立verifier重新计算三类ID和历史membership，不只复用导出flags。原24项synthetic资格及其真实验证结果精确恢复；独立R2审查文件已按完整工具输出恢复并核SHA `b9e008fd…`。八份实际源码的SOURCE_MANIFEST同样精确匹配原 `93f3e96b…`。

## 固定评分与原件位置

四个模型/head/selection/plan SHA均在协议冻结前确认。评分器SHA `3281a07d829f86252fd64af4ca2b186ffe80698662541f32540b1efcca0256de`沿用固定TRAIN归一化、相同mask和七个预声明指标，不拟合、不校准、不调阈值或checkpoint。

实际GPU评分报告位于Pocket的 `worker_observer_v1/replay_20261227_v1/frozen_model_evaluation_v1/report.json`，SHA `f3c916414a75e1940cc97212855f3582d68f9ad96ba62cb823e0d9cb1f18be56`；由root独立接收，不放入本data目录。数据NPZ为62945bytes，SHA `224a1edf83d5783e8c57f1b0dd0d9f8d36cd926cc41a0c494e703e53c502c79e`，仅保留任务目录。source events SHA为 `c4846f2fef39016203e59806ec5a34ae6ed9aae5cbf69ff4d1398dfe80f27390`。

原始文件在 `/home/alex/hcsn_stem49878/worker_observer_v1/`。本次实际闭合了有界采集、冻结导出、独立核验和固定模型评分。语义成功、Utility、规划/记忆监督、跨域状态训练和完整RSI foundation能力仍不能由这一成本领域推出。
