# 固定 main 移植正常门槛：取消原件

本包对应唯一新事件 1a29ede8b76-d253-be97。它不是旧 C75 门槛的续跑，也未获得完整资格。

## 实际结果

H 权威终态为 cancelled=true、exit_code=-15、timed_out=false。started→exit 的 authority wall 为 541.764 秒；该数值包括本事件监督/准备，不等同独立编译 CPU 时间。原 just test 日志保留 904 条 Compiling，未出现 Finished profile、Nextest start 或测试 case。因此本轮为 0/124 active cases 执行，6 个默认 helper 也未进入实际调度；不可写成测试失败率或通过。

cancel-request.json 只含时间、job_id、launch_nonce，没有取消主体或理由。随后本任务根的 GENERATED_CARGO_TARGET_RETIRED_795c_912.json 明确声明用户直接清理退役这个精确 target。两层证据分别保留：不从原取消请求推断主体，也不忽略后续明确退役约束。没有读取 marker 中指向的任务边界外 proof 文件。

原新 target 已不存在；未读取其内容，未重建、未换路径恢复、未重跑。原监督 PID 和唯一 child PID 均不存在；原 cgroup 已消失。事件生成的三 wire 目录为空。

## 实际源码

取消后以及 marker 出现后分别重读全部 13,291 路径、187,208,871 字节，实际物理树仍为 0557677a9e8316062b4730a47a41d51101951d0f；codex 树仍为 39f0429c4a4d630cc5ae7ed99b8725ee638d4987。源和冻结 control 未改。整个 main 的 4,163 个 research/tools 非执行路径未材料化；本包不声称完整 main 已落盘。

## 成本边界

OBSERVATION_02 记录累计 CPU usage_usec=471432874、内存峰值10,458,267,648 B，memory.events 各 OOM 计数为0。这是取消前观测，不能冒称终态总 CPU 或最终峰值。事件实际限制为CPU1..4、200% CPU、16 GiB MemoryMax、nice19、jobs1、test_threads1、7200s外层上限。没有证据将取消归因 OOM 或7200s时限。

## 冻结证据与保留限制

原 gate.log、START.json、H终态、原 job request/cancel/exit/witness/started/child、两次编译观察、源码全身份验证均原字留存。runner被外部终止，未生成RESULT.json；本包不伪造该runner结果。PACKAGE_MANIFEST.json 对包内各原件计算SHA256/Git blob/长度，只作身份校验。

仅归档，不执行fix/fmt、不启动新Rust、不改Git source对象/index/refs。完整候选源码与原138路径补丁由main工作目录保留并单独交付。后续任何执行须尊重该明确退役边界；本取消事件不能升级为PASS。
