# 原 N7 T/S 与新候选目标释放控制源码 v3

这份快照提供完整控制源码与可审阅构建器。此刻没有执行私有目标35次读取、operator装配、原T或S；最终RELEASE_PLAN尚待最终S v2与独立审查精确pins，因此没有把草案称作已放行。

source目录四文件与ROG operator-source-review-93254713-v3 的原清单逐字一致。v2→v3仅将新T publication里完整normal proof（会含私有request.stdin）改为job_id与四份完整原件pins及私有保留标记；原normal四文件仍完整私有保存并全量校验，原N7数学/选择/费用/执行源不改变，未扩大1MiB publication上限。target_operator.py与read_target_originals.js保持v2已审字节。

reader在任何目标请求前验证同一gate的request/start/job_id/status/完整stdout与stderr、stdout实际RESULT pin、该文件全量读回和全部35请求。首请求前设置attempted标记，每次调用前后即时保留STARTED_OR_UNKNOWN/原返回；未知中断不自动重取。时间戳只作诊断。assembler核完整原返回、来源路径、版本、长度、SHA、EOF、生成前descriptor承诺与28原始payload，并生成原n7_install.v2接口；不做codec、评分、encoder或模型调用。

原始私有descriptor、payload、工具返回与assembler stdin仅在ROG/desktop私有目录保存，不进Git。代码本身与去敏身份/计数可公开。
