# ROOT 唯一执行入口：Phase I 负结果数据接收

## 固定身份

本目录是新的纯数据接收任务，未调用 H、模型、codec、优化器或候选接收器。原科学作业 1a295681260-d253-ed9 已有正常终态原件；本包只读取其保存文件。完整 INPUT 和两个 PROCESS 均已具体填写，没有待猜测的路径或占位字段。

- 新任务目录：/home/qian-qi/HeptaRuntimeTasks/ndu-phase1-negative-receiver-v1。
- 新 wire 文件：/home/qian-qi/HeptaRuntimeTasks/ndu-phase1-negative-receiver-v1.STAGE_INPUT.json。
- 纯字节 stage key：ndu-phase1-negative-receiver-stage-v1。
- 独立数据接收 key：ndu-phase1-negative-receiver-data-v1。
- 数据接收 unit：hepta-phase1-negative-receiver-v1.service。
- 运行 Python：原固定 desktop venv 的 Python 3.12.3；INPUT 保留其 8,014,048 B / SHA256 665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a。

选择 desktop 是为在原件所在主机读取完整 207,845,528 B 结果和同机旧基线。本包不启动新的云端或桌面科学实验，也不更改此前云优先原则或任何已冻结科学预算。

## 调度顺序

1. ROOT 全文审阅 receive_negative.py、两份固定数据模块、INPUT、预算和本文，核对 DELIVERY 中各 blob 的完整字节。核实新 unit 尚未启动、新 task 和 wire 尚不存在；若观察到任何既存请求或未知终态，先按原身份对账，不默认重放。
2. 按 BINARY_UPLOAD_PLAN.json 的顺序，向官方 binary_upload 提交 upload/CHUNK_00.json 至 CHUNK_12.json 的完整 JSON 参数，合计 834,069 B。每项保留原始返回。最后提交 upload/COMMIT.json，然后 upload/FILE_INFO.json。要求完整 size/SHA、regular、link_count=1、非空 version 均相符；所有请求使用同一新 upload_id 和 expected_version=absent。
3. ROOT 将 STAGE_PROCESS.json 的整个 JSON 作为唯一纯字节 staging 请求参数。stdin 为空；完整 wire 从已上传固定文件有界读入。stage.py 不导入或启动 receiver，正常时只新建 14 个文件与末尾 STAGING.json。收取原终态和 STAGING 原件，核对 14 个 pin、623,381 B payload、wire 后像和零 receiver/science 次数。未知或失败时保留原件，不跳到数据接收。
4. stage 正常且完整核验后，ROOT 按 PROCESS.json 原样唯一调度数据接收。外层是已用过的 /usr/bin/systemd-run，使用新 unit、同一解释器、源码 SHA 与 INPUT SHA；不增加 shell、下载、模型、额外科学调用或 HOME 覆盖。实际 cgroup、CPU affinity 和 nice 值由接收器自检并写结果。
5. 收取原 request/job/digest、终态、stdout/stderr、原 systemd unit 状态和输出目录全件。成功路径仅 RESULT.json 与 MANIFEST.json；失败路径可能保留 FAILURE.json 或 publication-incomplete 的原 stdout。必须将终态、publication_complete、输出完整 size/SHA 和接收器的实际检查数分别记录；不把准备时的预计数当运行数。
6. 正常数据验收后的科学状态仍应是 NO_ACCEPTED_RESTORATION_DIRECTION、selected=null、thetaF=null。任何媒体字节变化使本版本继承证明不适用；结果应保持 inconclusive/失败接收，不允许靠保存 quality 字段补成独立通过。不调用新 codec 来绕过本次冻结 scope。

## 固定预算与异常处理

纯字节 stage：work CPU 5 秒 / wall 20 秒；RLIMIT 8/9 秒、alarm 30 秒、H timeout 35 秒，128 MiB outer memory。数据接收：work CPU 60 秒 / wall 90 秒，RLIMIT 65/66 秒、publication alarm 100 秒、systemd RuntimeMax 110 秒、H timeout 125 秒；实际 service 为 1 GiB、swap 0、CPU quota 100%、affinity CPU0、nice15。完整读取上限 512 MiB，检查计数上限 32,000,000。

所有失败均保留；没有自动重试、追加候选、增加 solver 迭代、放宽参数帽或质量门。ROOT 如需对未知请求做正式对账，可另存管理原件；不得将未知历史改写成从未执行。该接收器不会更改原结果、模型权重、源码或任何 Git ref。

## 可独立认定的结论边界

本包重建保存方向到三个最终 F32 checkpoint 的精确关系，并核对保存的概率、实际媒体及证书是否共同推出原负决定。它不证明原 48 次 VJP 或 Gram 点积正确，不复算 neural forward，不重算 entropic exp/log，不证明有限投影求解最优，不宣称恢复问题不可行，更不授权部署。完整 21-stage 梯度收缩验证仍是单独未执行的提案。

