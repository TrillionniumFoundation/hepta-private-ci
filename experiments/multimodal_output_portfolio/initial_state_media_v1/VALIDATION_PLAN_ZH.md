# 固定单次机制资格与资源计划

本计划不执行自然样本训练、模型更新、原 native Episode 或旧参考。所有新入口由 Root 唯一发起，失败原件保留后再决定后继；不自动重跑。

## 原字依赖

原 InitialStatePortfolio/model.py：7481B / 524ca1199a8e190e3b02030d2f411d7ac315d85baa948c441400adb0de0a32fb，来自 main6bb85878。
原 NeuralMedia/model：9560B / 54501976bc57e7fa046dc2f57297f57abee4628d1e1d06222a467f1fe04df48c；codec：7793B / 434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f，来自历史0da0c244。
原 affine model/config 分别12653B / ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26、4854B / 82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e，全部原字不改。

## 固定执行

9 个固定案例：正常四媒体 wire/raw roundtrip；6个空/坏输出；外层契约；原模型和投影初始化；原head固定路径；未观察槽改NaN后的输出不变性；第一次同图四头pullback；后段序列化失败保前缀；最终入口数与参数不变。

初始化对象：1个原 InitialStatePortfolio(dimension3,width12,seed2801)，1个原 NeuralMedia及其原seed3126701初始化调用，1个新 MediaBridge 内的seed3419投影。前后全局/局部RNG身份保留，不在forward中抽样。2次固定路径(1,2)：encode2、refine4、projection2、head8；actor0、feature readout0、旧media initial/advance/policy0。只第一次图反向1次；第二次 no_grad 只检查目标隐藏性，未用未观察数值作检查。optimizer0。

连续目标固定为 q=(四个原soft_quality均值+最小值)/2，m=q−1−19/64，J=Phi_2(m)=8m/(4−m)。范围m∈[−83/64,−19/64]，费用仅一次。它只是新明确的固定共同flow proposal目标；其方向仍为普通joint-quality方向的共同正数缩放，不声称动态portfolio收益或实际serialized objective导数。原seed预期即时EOS空文本，完整机制成功会保留这个拒绝结果，不代表四模态输出已被owner接受。

总47个参数张量、841573参数词；冻结15237词，允许trainable826336词。本固定路径预计19张量有梯度，其中11个body/projection张量65408B全数组保留，8个head张量只保存完整字节hash/shape/非零数，明确不声称保存了head全坐标。原参数前后逐张量hash一致，没有更新。预计检查122项，硬上限256；实际按原结果报告，不提前把预计数算成通过。

原codec emit尝试/完成14；decode尝试18，其中3个损坏容器预期抛错，所以完成15。3个文本拒绝中decode正常返回但后续拒绝：空UTF8、无效UTF8、缺EOS。所有实际wire与转换raw保留。错命名、超长与错顺序在parser前拒绝；序列化第三槽dtype错误保存先前两个wire，不触发新模型forward。

两个composite forward各772884 dense-weight MAC，共1545768；这是从dim3、width12、两次refine的结构算式，不包括激活/affine flow、backward、数据与参数复制、hash/codec等，因此不是新的Episode总报价或实测耗时。旧MP1与200M上限不变。

使用已资格 HeptaRuntime ROG CPU环境 Python3.12.3/Torch2.9.1+cpu/NumPy2.3.5，新私有目录独占创建；无安装/网络/数据下载。外层H180秒、2GiB、CPU200%、nice15；child165秒、内部检查120秒、线程2。源码10件加freeze按完整字节身份前后读取。result的2MiB为接受上限，超出保原完整结果并拒绝，不截断；外层最多读4MiB结果。stdout/stderr、正常H终态与双EOF、结果完整分页原件一并保留。未知运行状态不补派第二次科学入口。
