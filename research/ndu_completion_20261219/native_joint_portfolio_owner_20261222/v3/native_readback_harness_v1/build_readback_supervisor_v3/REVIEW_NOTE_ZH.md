# builder / Native readback v3 静态修订

父 v2 保留原目录及 SOURCE_MANIFEST SHA 1e3b2ab6e8b1a6592f5429ecabbc375f740d0a7876c85fc521d49416abdef713，未执行。原 v1/v2 已修的 OWNER 持有、首异常、fresh-logdir-only 失败记录、旧 harness 兼容性不回退。

## 本次确定问题与最小改动

selector 循环头的 deadline 检查不能覆盖最后一次 EOF/poll/wait 后到成功写入前的时段。静态判断没有证明旧 v5 或 v2 发生过未检出的实际超时。
v6 admission 已加入单一 final_command_check，builder v3 固定其 manifest 和四模块 SHA；build/Git 直接消费 v6 command，因此同样具有命令收尾门。
Native 固定 stdin helper 完整从 v6 command 主体作原先四个有界替换而来，额外导入同一个 final_command_check。完整 derivation 在 FREEZE_WRITER 中逐字核对，没有复制 Native constructor 实现。
所有成功消费者再要求 final_postcondition.passed=true / timed_out=false；旧原 returncode、双 EOF、真实完整流、异常和首个 stop_reason 不丢弃。
统一最终点位于 child wait、流关闭/fsync、字节身份读取之后；严格小于 command 和 program deadline，等于拒绝。之后 RESULT 持久化计阶段开销，不算成已在 child 命令期限内完成。
原 per-case 10 s、程序 90 s、H 120 s，以及 build 300/900 s 等预算都保留。新 gate 多一个父进程检查，没有额外 child 或目录 scan；完整实际费用将由原 guard/outer H 记录。

## 仍未闭合

v6 source-only，不存在本包伪造的 metadata 成功、build receipt 或 Native 结果。v5 失败不能准入。全部 AUTH/SEAL_AUTH 仍待根对具体已发表源和前序真实 H 授权。
原 core/state 各六个 prepared 输入不改，原 Rust source/tests 不改不跑。FrozenJointEntropicTargetV1 实际 constructor/digest/state-id/entry 互操作仍需后续真实离线编译和运行。
此包不闭合 F64 数值误差、Native selector、真实 backend 或一般 recursive NDU。继承 v6 metadata 的 88,000 文件 profile 也不保证任意编译产物能落在该有限门内。

## 交付验证范围

仅 AST 解析、字节来源比较、差异生成、归档逐成员反读；不 import 控制模块、不运行 helper、不执行 Cargo/Native/模型/LP 或新的超时实验。source-only 的 AST 通过不是 Rust 类型检查或真实执行成功。
