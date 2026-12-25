# 官方 PyTorch / NVIDIA 修复的实际离线结果

固定 40 项全部通过，H 原任务 `1a2a478f52a-d253-15647` 实际退出 0；stdout 30 B、stderr 0 B，双 EOF，完整且持久的终态已核。

- NVIDIA：20 项，6 接受、14 拒绝；完整固定 wheel 与 RECORD 通过，另一版本、另一 URL、错误 tag 和损坏字节均按原合同拒绝。
- 官方 backend AST / guard：20 项，7 官方决策/反例、4 guard 接受、9 guard 拒绝。固定五个官方环境键；未替换 FunASR 入口。
- 真实框架导入、模型 forward、网络请求均为 0；本轮 wall 0.191805731 s、CPU 0.154762318 s。这些是限定范围的离线资格，真实 provider 闭包仍须重新通过。
- `CASES.jsonl` 保留所有 40 项和全部反例；官方 wheel 的原 RECORD 和实际本地校验收据亦保留。

完整科学源码已发布于 `609011acb8e059b7e3b32805cbf33d9a29859f20`，24 个源/构造文件完整回读并独立核 Git blob，真实 `git ls-remote` 退出 0。运行源码 21 件加 freeze 和原 30 输入仍各自绑定；源码 freeze 为 `2bd8ddacda93dec59629637b5fd2a6c602f7a02585392a5ee5660b0ee5087b77`。

字节构建 H `1a2a47fd308-d253-15725` 实际退出 0、827 B / 0 B 双 EOF。生成的执行代码为 186406 B、SHA256 `e543e496709e1fac3260546a539751b041908a297a99fd0674f738b4ba14975e`；45 个 capsule 成员完整重验，8 个原固定公开资源由执行端读取。本次构建未调用模型或网络。

原 provider `17a00658-82b6-4da5-8026-fe33a81af239` 的 failed/1、stopped=true 与模型请求/forward 的 null 均保留。本目录的源、资格和字节构建结果不能代替新 provider 实际退出、完整权重加载、四请求与真实文本输出的结果。
