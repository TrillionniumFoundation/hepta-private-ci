# 受控 QVI 的真实懒执行资格

新执行器与资格协议先固定于 `bb51a9d0ee3f5be66a2c063983cc3ba5be605e54`，再运行原定 20 个合成 case 和 8 个非法输入 case。首次执行全部通过，wall time 为 0.725076474 秒。未读取 benchmark 行，也未修改这版源码。

三种执行模式分开保留：sampled actor 使用预先提供的独立 uniform；greedy actor 只按当下合法可见 logits 选择；static 使用预先固定路线，从不求值 actor。最终 token 仍按完整十类概率独立采样，不能把控制 greedy 化误写为 token 确定输出。

20 个 case 包括全部七条可达路线的覆盖、七条真正绕过 actor 的静态路线、独立控制随机数、原 actor 的 greedy 模式、三个固定 logits 的 greedy 模式，以及七条不同路线混在同一 cohort。覆盖用的逆 CDF 区间中点来自当下 actor 概率，没有使用标签或 reward；这些覆盖例不作为性能抽样。

独立 spy 观察一次初态初始化，只执行实际继续样本的 QVI step，且每个输出只调用一次双 head。七样本混合 case 实际执行 160 tick-examples、32 次批处理 step、17 次样本级 controller、7 次 decoder。对应工作为 `[4,21,21,38,38,38,38]`。静态七条路线各自的 actor 调用均为零，工作分别为 3、19 或 35；动态最长工作 38，没有漏收最终强制 Emit 的 controller。

相对完整训练树中已选定的物理叶，完整状态与累计 readout 最大绝对误差为零。decoder 在 cohort 大小变化后出现最高 2.7755575615628914e−17 的 F64 差，连续图像最高 1.1102230246251565e−16，均低于事前 2e−13 门槛；**不能声称所有浮点输出逐字节相同**。选路、token 逆 CDF 结果和最终 uint8 图像完全一致。未见像素输入、非法 uniform、未知模式及越界路线均在任何初态、step、actor、decoder 调用前拒绝。

原始收据与输出保存在 `results/lazy_v1/`。收据 SHA256 为 `ef35797f941ca63e31d07ef547d240ab4919c184a4244ce030e52e30f8500e98`。这项资格证明了指定合成 case 的接口与记账一致性，没有估计真实数据 utility 改善、硬件加速、原生 HIA 速度或任意未检验参数上的误差界。
