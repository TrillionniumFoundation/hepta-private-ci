# B 组：固定 R2 artifact 的新 loader 与实际路径（SOURCE-ONLY）

本组不会编译或修改 R2 artifact，也不导入旧 native loader。QualifiedProfile 先核固定已通过保存审计的原报告、外层清单与实际 HeptaRuntime terminal 文件，再按该不可变清单核当前所消费的 build/profile/ELF 全字节。它消费的是已独立审计的 R2 保存原件；在归档解包位置加载相同文件不等于重新运行旧构建。新 worker 的完整 source/environment/input freeze 仍是后继必要门。

入口固定 ndu_raw_f64_actor96x3，参数为同步 borrowed 768 B source 和独占 24 B output，完整返回 u64。输入必须为连续小端 float64[96]；输出是新分配的三个小端 int64，数组及其 base 在整个 FFI 调用期间保持强引用且无并发写。不逐字段 struct.pack；直接借当前 ndarray 的已有内存。每次保留输入全字节并核不变，拒绝时核全部输出 sentinel 未变。其复制、检查、FFI、完整状态与严格判据全部包含于新整路径时钟；不伪装成零开销。

run_path 不接受 tree 或 target，仅逐次执行 draft 和选中的 refiner。generator 的 F64 linear 由新路径直接调用并逐层记录真实输入/权重/输出 shape 与 MAC；无全路线枚举或全局 monkeypatch。静态 T 不构造 actor、不构造 actor 特征、不支付 actor MAC。动态路径每次使用实际 spent，并在 T/I 后承担下一决策责任；二次 refinement 完成后强制停止。

所有配置共享 SeedSequence([20261220, seed, input_id]) -> uint64 seed -> PCG64；只有 draft 和实际 T 抽样，不为 greedy 决策增加 RNG。保存初始/最终完整 RNG、每次抽样的全概率位、每次决策完整 96 字段位、菜单/used/spent、严格或回退模式、实际 dot 计数、最终 token/image/route/费用及生成层记录。

semantic_record 只排除明确嵌套于 implementation 的配置/实现调用数与时钟观测；其余全部字段参与主要 guarded_NumPy↔guarded_HIA 比较，包括 fallback 的 F64 logits/probability、严格 scores 和实际费用。两实现不同 native 调用次数仍保留在原记录，不丢弃。较旧 softmax 与 direct-logit 配置允许存在真实动作差异，必须完整报告，不能将其差异全部归于实现速度。

FrozenGenerator 初始化仍会解码其 joint.npz 的全部 arrays，包括不参与本路径的旧 actor 层。后继 worker 必须明确记录实际解码范围，不称只解码使用的生成层。当前 B 组只有源码；新环境有限资格、实际全路径计时和完整 worker 生命周期尚未执行。
