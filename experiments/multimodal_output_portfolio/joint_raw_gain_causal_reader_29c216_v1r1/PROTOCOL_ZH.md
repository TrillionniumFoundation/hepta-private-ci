# Joint V1R1 完整保存数据因果消费者

## 固定来源与变更

生产者为 a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4 的完整 240 payload；
前消费者为 4fb93f24312280706de0d0bd38b739a01cbdd7e8b4101dab5fbabf84ca7ef5e1。
本版独立 source/root/key。原生产者、原 verify_saved、原 causal V1 与原失败均不变。
MINIMAL_READER.patch 对 R1 reader；V1_TO_V1R1.patch 对旧 causal reader。gain_saved_causal 与原安装器逐字继承。

R1 gain_dense、gain_io、gain_contract、gain_admission 原字复制；producer source_inventory 验全部原源，
consumer source_inventory 另验本包并保存前后。configure 仅设置固定来源路径；
不调用 admit、admitted_classes、restore_live 或任何数学/候选函数。NumPy 只服务原 typed/array 解码及原字比较。

## canonical START 和正常入口

读回 binding 明列原 request/start/status/logs 全 bytes/SHA/表示。MCP envelope 仅按已存在 unwrap_tool
读取原 content JSON，不重写原 bytes。必须使用 canonical START.job.id，与完整成功 status/logs 的 job_id 相同；
不能把 job_id 添加到原 START 顶层，不能把控制文件 body digest 当 job identity。

原 request 必须完整等于冻结 host=rog、/usr/bin/python3.14、-I/-B/-u、实际生产者源码路径/MF、
实际 ROOT_RUN_BINDING 原字 pin/output，cwd 为该 source_package 的父目录，固定 R1 key、
1CPU、3GiB、timeout600、nice15。JSON 原类型比较不混 bool/int。
START.job 的 host/executable/args/cwd/key 必须同字，env_keys 必须空；如它实际回显资源字段则同核。
START 没有回显的资源不伪造，资源门来自完整原请求、源码常数与 root binding.resource_limits。
不宣称仅凭这些 metadata 独立测得内核资源执行情况。
实际官方 request_digest、reused、launch 和 normal nonce 均原样保留；没有调用运行服务或重算其内部 digest。
normal 必须完整 succeeded/exit0、未超时/取消/自动重试，stdout 完整成功 receipt JSON、stderr 0，
所有流 offset/EOF/bytes/SHA/状态门沿原 helper。

旧 V1 的失败 START 只作为源码 ABI 来源，不是本版成功证据。本版 binding 的所有未来 job/产物 pins
保持 null，不能以 source-only 或旧失败填补。本包不改变科学启动权限。

## 一遍完整保全与 dense

完整 ZIP 每成员 EOF/CRC/SHA、原 run tree、receipt/archive report/PROCESS/ADMISSION/RESULT/源前后
全量沿 R1 reader。每个 raw CAS（含没有被后续字段引用的 CAS）、每个 stencil、每个逻辑图仍检查。
R1 dense catalog 的编码、长度、SHA、所有 i64/f64 原字，以及每图实例/alias 完整闭包必须通过；
dense.expand_inert 在字段语义和 causal 比较前运行。不会把 marker 字典直接当原 tuple，
不会忽略 bool/int、signed zero、dtype、shape、C/F layout 或同图容器别名。

每个已保存 candidate-return 的复用引用仍连接原先完整图，生产者发生过计算才可有 return；
本消费者不重复运行 80 个 candidate，不将复用图记作节省计算。

## 两个新增的因果门

两中心行必须恰有两个真实 gain.once_readout_vjp request/return，每行各一对。四个 candidate PB
的请求/返回在该行 readout PB 前。center case 的完整 forward/reverse ACK 必须对应本图真实
sequence/SHA/phase/run/representation，且满足原 capture 顺序。

原实际 forward inputs 的 parent/owner/cache/state/gains/duration 连接原 forward。
probe request 中完整 forward tape 同字，scalar seed 是原 1/2 的 F64 字；
probe value 连接 case；output_bar/raw_bar/state_bar 三组完整原数组连接 reverse request。
readout PB 使用 parent.composed.readout_tape 和原 feature_bar；其完整 weights 返回连接
reverse 固定参数 diagnostic。directional request 使用该 reverse、原 directions 和同 row。
这些检查在原图单次遍历中完成，无第二次全图读取。

因果 helper 沿用旧 V1 精确源码：不重新计算 probe 导数、feature-bar 求和、physical carry 的
cotangent 加法、directional 内积或 FD；不声称已独立证明这些数值的全 IEEE 图正确性。
父输出=tanh(raw) 的科学来源条件仍属实际生产者固定 parent 构造/原资格，不扩为任意自构 parent。

## 运行和失败

根先 create-only 安装并核本包 MF，再用完整真实产物填 READBACK_INPUT。普通安装 60s/40,45CPU/256MiB，
正常 timeout90；它只物化和 AST/compile，零候选 import。只读验收 300wall/240,270CPU/3GiB，
普通 timeout330、1CPU、nice15；输出至多32文件、单件8MiB、总16MiB。这些门不变，不是已测完成保证。

SIGALRM/SIGXCPU 直接 os._exit(124)，最终结果写入/flush 后 os._exit(0/1)，不取消 timer。
失败保留已 fsync 的原件和错误前缀；若到硬截止来不及完整 RESULT，必须视为缺件/失败。
新 NORMAL_IDENTITY_READBACK、CAUSAL_JOIN_FULL_RETURN 和 full/RESULT 同时通过，加完整 normal，
才可记录本消费者实际成功。暂无实际执行、速度或梯度收益结论。
