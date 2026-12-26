# Visible video repair — 未执行 V2

入口是 run_fresh_phase.py；完整数据流与数学分别见 ACQUISITION_AND_ENCODER_ZH.md、THEORY_V2_ZH.md。所有源都须先由root发布。当前没有新选择、新annotation/media/target、processor/model/encoder或生成运行。

本版实际三臂，不再执行已知被同决策直接实现支配的16tick兼容臂。保留V1完整原字；V2另外纠正文案z的额外2。原模型/codec/自然400/聚合Store源均明确列出来源，无重写旧研究。

调用格式：
  <root核验的绝对Python> -I -B run_fresh_phase.py
    --source-manifest <本包实际manifest的SHA>
    --config <本次root冻结的完整JSON>
    --authorization <真实发布与单次执行授权JSON>
    --output <此前不存在的独立输出根>

config固定schema natural400.fresh-phase-config.v2，字段为schema、role、parameters、normal_h_idempotency_key、python_executable_sha256、prior_success_authorizations、runtime_lock。parameters只允许对应role在入口里列明的字段。数值三个role的runtime_lock必须是原完整3.12.3环境锁的实际descriptor；metadata角色须为null。原件descriptor是{path,bytes,sha256}；本轮没有把未知model路径或未来结果SHA写成假占位。授权文件必须含真实source commit、同config SHA、同source manifest、同role/key、all_source_bytes_verified=true、execution_authorized=true。

root提供normal h的executable/argv/stdin=空，固定单CPU、nice15、memory及timeout依EXECUTION_PLAN。每阶段不同新owned output和固定key，0自动retry。入口不发云请求、不安装依赖、不分配GPU、不启动下阶段。旧HEPTA_RUNTIME_JOB_ID原样记录并核前后不变。

成功必须同时满足：正常h实际exit0/两流完整、receipt PASSED无error、inner PROCESS/RESULT无error、SOURCE闭包前后不变、FULL_PREFIX_MANIFEST全原字、ZIP原CRC/SHA/全成员，以及固定role计数。单有RESULT/PASSED不够。强杀/磁盘满时可没有封口文件，只有实际prefix；不可改名接着重跑。

所有完整源与config/authorization原件进入输出；完整archive包含private阶段目标，不能把整个prepare归档交给encoder。encoder只拿public observed根与固定公开manifest；generator只拿实际encoder结果与固定旧owner。目标文件路径只在scorer段使用，且这段严格位于48份生成封口之后。

原source包未含可用模型路径、已存在的同源Python或实际新cohort。fresh_model_admission与fresh_owner提供严格可调用接线，不声称缺失资产已经就绪。任何科学执行前须进行AST/compile-only并记录；本包的科学执行状态仍为0。
