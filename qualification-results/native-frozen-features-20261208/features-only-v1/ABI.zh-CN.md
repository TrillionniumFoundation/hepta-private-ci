# 独立冻结特征协议（本阶段源实现与边界测试）

入口为 `python -B -m experiments.verification_cell_verify1.software_feature_service`，参数是固定 source directory/session、完整 assets pin、完整 basis pin 和显式 cpu/cuda。stdin 只有一条最多 65536 字节的既有 `hepta.software-inference-request.v1` 公共任务；候选必须为同一 specification 下两个不同程序。

本协议不加载旧 checkpoint、readout、TRAIN 归一化、开发集校准或标签。`SoftwareBackend.features` 直接执行冻结 Qwen `model.model(...).last_hidden_state[:, -1, :]`，返回完整 1024 个原 FP32 分量；新 service 没有 `head_score`、calibrate 或训练调用。全部参数和真实执行仍待下一原生 source epoch 集成验证，当前通过的测试没有真实 Qwen forward。

## 基础身份

`hepta.frozen-software-feature-basis.v1` 严格包含 schema、encoder_identity、base_sha256、feature_width=1024、feature_semantics。encoder_identity 完整保留模型仓库/revision、各原始 safetensors SHA、tokenizer/template SHA、hidden layer=-1、无数据归一化和 backend identity。其原件完整字节 SHA 是 basis pin；它不等于后续零初始化 readout 的来源或资格。

Qwen 是原有冻结预训练外部依赖；此协议没有把底座改称 DatasetIndependent。后续 authored root 仅能声明新 readout 的完整零参数和固定非数据归一化。旧 model V1、软件服务、校准、shadow DENY_ALL 与旧工件字节均未修改。

## 完整输出

成功 schema 为 `hepta.frozen-software-feature-response.v1`，包含 status、request_id/request_sha256、basis_sha256、journal_id、encoder_identity、base_sha256、feature_semantics、两个 candidates、source_journal、inference_cost、measured_service_elapsed_nanos。

每个 candidate 仅含 candidate_id、公共 view SHA、完整 features、原 tensor FP32LE SHA、feature_operation_id。没有风险/成功概率、选择动作、标签、calibration 字段。真实新请求调用两次 Qwen features；forward/token 成本由原 Journal 消费并完整保留。service elapsed 包括 backend 初始化，journal 另保留 asset verification/model load；原生父进程应继续保存全进程耗时和原 stdout/stderr/terminal。底座加载的其他固定模型若由原 backend 执行，其原 cost 也留在同一 journal，不能从总成本抹掉。

原 `model_features` 操作保留实际 prompt/token IDs、完整 view 与 evidence SHA、Qwen base、neutral role、hidden-state kind、开始/结束记录、wall/cpu 和累计成本。Rust 后续 source parser 必须独立复算这些关系、实际两次 forward/token delta、完整 tensor SHA、原 plan/source manifest 与 terminal，而不能信调用方布尔值。

## 本阶段实际检查

3 个边界测试两次通过（第一次 0.116s，bounded basis read 修正后 0.107s）。两次测试各启动一个真实新 Python 进程，携带非法 targets 输入，均在加载 torch/backend 与创建 Journal 前返回 FAILED/exit1；无假模型替代品、无原程序重跑。全部有限合约测试不计科学 cohort。

尚未发生正常原生 owner、完整合法 Qwen forward、新 native Dataset、训练、Artifact 或下一任务采用。本阶段不以接口存在代替这些实际事件。
