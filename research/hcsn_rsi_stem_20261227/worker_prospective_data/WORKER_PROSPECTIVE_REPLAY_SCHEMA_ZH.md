# 前瞻NPZ数据字典（重建说明版）

RECONSTRUCTED_AFTER_EXECUTOR_RESET。本文件依据精确恢复的源码/协议/manifest重建，使用新的SHA，不冒称原本地说明的字节身份。

每行对应严格双阈值后的首次START。features_raw是float64[N,16]，feature_mask是bool[N,16]。

|列|字段|含义|
|---|---|---|
|0–7|python/shell/build_tool/repository_tool/filesystem_inspection/system_tool/other_language_runtime/hepta_binary|one-hot，未保留程序参数或任务正文|
|8–11|timeout_seconds/cpu_quota_percent/memory_max_bytes/nice|请求上限或有效nice，不是实测资源消耗|
|12–15|上述四个字段的presence|归档字段有有效整数，不代表用户显式填写|

缺失资源数值为0，对应数值mask=false。features_fixed是float32[N,16]，只做固定单位变换log1p(timeout)、CPU/100、log1p(memory/1048576)、nice/19；实际评分仍从raw使用冻结TRAIN normalization，不重新fit。

duration_ms和log_duration为float64[N]，后者log1p(ms/1000)。exit_nonzero为int8[N]，未知为-1。measurement_mask只表示已观察正常未删失终结，false时两个耗时均NaN。duration_mask与exit_nonzero_mask相同，primary_indices=flatnonzero(duration_mask)。new_group_mask再排除已检查TRAIN/dev和冻结前观察请求组重叠，new_group_indices为其索引。

input_valid、observer_candidate、timed_out、cancelled是独立bool标记。disposition为bytes64。不将超时、取消、signal或缺失终结变成零耗时或普通成功。

source_id=sha256(pocket4:job_id)，execution_id额外绑定host/job/nonce；request_group_id=sha256(pocket4:request_digest)，均bytes64。同请求可有多个独立物理执行。历史TRAIN/dev物理重复采用保守排除；旧test未检查，historical_test_overlap固定-1。

START/首次terminal/确认label序号、首见与标签wall_ns/monotonic_ns、producer_start/terminal_unix_ms均为int64，缺失为-1。主队列必须满足START<首次terminal出现<确认label。source_start_record_sha256和source_terminal_record_sha256绑定净化观察记录，未见终结时后者为空。

必须先按primary或new_group索引选行再normalize和forward。当前为冷启动T=1，同模型相同输入可缓存；没有跨作业状态。207个主队列执行仅72种输入，独立物理执行不等于独立输入信息。

七个固定指标：log MSE、log MAE、Brier、binary log loss(nats)、请求组等权mean log MSE、请求组等权mean Brier、回变换log-location MAE(ms)。组内先平均、组间等权；请求组全为单例时组均值与行均值是同一信息。空队列unavailable，两个模型始终相同mask，不按结果调整cohort/alpha/checkpoint。

输入可用在label前不证明实际模型能在作业结束前完成预测，也不证明prelaunch干预或在线deadline收益。目标仅为条件process exit与supervisor wall elapsed，不是任务Utility。
