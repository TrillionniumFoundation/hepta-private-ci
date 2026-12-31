# qskip-bank4：资格检查设计，尚未执行

当前只有新 Core、生成器、节点映射、源级等价证明和自定义静态 SSA/边类型检查。新 HIA official verifier/build/native/Gram/model 计数均为 0。本文是设计，不是资源准入，不绑定或重放任何旧 unknown 请求。

## 先审查的源级门

- 原始 Core 760c724d… 与新 e20871e5… 的主入口和 finalizer 全对象相等。
- helper entry、乘积、shift、route、状态 blocks 原样；place 的原 ops 和失败边相等。
- 每个 add_suffix_q 恰有 4−q 次 load/store；每对使用同一 dominating checked byte offset。
- 低字保持原值；最高字及最终 carry/top 界仍检查。
- 局部 SSA、call 签名、branch 条件与边参数类型完整。这不是官方资源/借用 verifier。
- 新 image 若获批准，唯一导出仍为主入口；消费者不能绕过 producer 前置条件调用 helpers。

## 后续有限资格计划

完整新 source/protocol 经审阅且正常资源可用后，才考虑一个新身份的 prepare→build→qualify→actual。旧 image 不加载、不重测。拟保留 raw-F64 的 26 有效、46 外部拒绝、20 host 拒绝案例语义，以及完整 u64 ABI/Core status、allocation guards、未用输出槽和 source bookends。

原 recipe 的 minimal_one 覆盖 q=0；max_shift_123/highest_product_bit 覆盖 q=3；coupled_shift_boundaries/shift_remainder_pair_grid 包含移位边界；full_max_domain_32x33/top_limb_32_terms 检查高位累加；负 cross、抵消和 finalizer 借位仍保留。这是源审判断，没有重新生成 fixture 或执行案例。真正新协议冻结时须核对逐 q/r 与 carry 覆盖，不能借历史通过标签替代新 image 资格。

拟总上限为 native 82（72 资格 + 10 真实）、bigint 46（26 合成 oracle + 20 同轮真实强基线）、official build 1。没有实际调用授权；当前执行计数全部为 0。资源保持原四阶段 CPU/AS/FSIZE 和外层成本口径，并在新协议中重新绑定。

## 公平比较与停止条件

同一原始 F64 bytes、两种强 Python、每父 1 warmup/4 measured、公共序列化和未缓存完整路径不变。不得把原生 host 工作移出计时，或仅给原生缓存权限。编译、prepare、源/工件检查与后续打包分别记录。

静态银行 source ops 预计仅减少约 15%，helper 静态大小增加。先审可核工作量与风险，不凭此追加计时样本、宣称更快或扩大到完整物理先验/训练。若发现语义、资源或边界问题，保留该候选与失败证据，不能放宽门槛换取通过。
