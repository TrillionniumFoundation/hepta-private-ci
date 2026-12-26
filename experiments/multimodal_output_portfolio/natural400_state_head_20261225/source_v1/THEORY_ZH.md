# 完整状态到四模态 head 的来源域组合：固定十项资格

## 1. 本次修复的边界

原 `natural400_readout` 接受四组 F64 状态：8 个 boundary、320 个 active、64 个 FIFO age、8 个 escape。其质量门允许每槽至少 `-2e-14`，并允许每个 cell 总质量距 1 不超过 `1e-9`。原 head 接口另要求十六个特征绝对值不超过 `1+2e-9`。这两个既有接口的准入域不完全包含：可接受的极少量负质量会把第二组八特征推至原 head 上界之外。

本版本保持旧 readout、head、common 三模块原字，也保持旧 28 和 25 项证据。新 `natural400_composed.forward(owner, state)` 只接受完整 StateWords，并在内部实际调用一次 readout，随后执行原 head 的同一四条 affine/tanh 运算。不接受预计算 features 或调用者提供的 readout tape；不裁剪、重新归一状态或特征，也不增加任意数值容差。

本模块的准入范围是实际 readout 来源、所有保留内容/owner/tape 关联以及有限返回。它并非一个任意外部特征的新 box，也不是秘密认证机制。来源证明由具体调用、全部原字和内容标识构成。对准入谓词不定义导数。

## 2. 固定四个正例

批量大小恒为 2。各 cell 使用相同质量构造，除 boundary 例外各 boundary 为 -0.25。定义精确二进制常数 a=2^-46、ell=17592*2^-44。

- interior：active 第 8 槽为 1，其余质量为 0。
- upper：40 个 active 和 8 个 age 各为 -a，escape 为 1+ell+48a。
- lower：全部 49 个质量先置 -a，再把 active 第 0 槽改为 1-ell+48a。
- boundary：质量全部在 escape；第一行 boundary 为 LOW-2e-14，第二行为 HIGH+2e-14，均采用原 Python/F64 运算生成。

upper 的实数特征为 1+2ell+48a，预期超出旧 head 的 1+2e-9，但处于原 readout 的质量准入域。本次不把此实数推导冒充机器输出；首次资格将保存实际原字、实际 readout 返回和旧接口拒绝后再断言。lower 及 boundary 也只按真实保留的 F64 结果判定。

四个正例均执行完整四 head。interior、lower、boundary 将实际 composed head 的全部 features、raws、outputs 与同一实际 readout 经旧 head 的返回作 C-order 字节相等比较，包括有符号零。总比较 573792 个 F64 坐标。upper 保留旧 head 的实际 ValueError，随后进行一次独立哨兵 VJP 检查。

## 3. 固定线性哨兵与导数

完整 812736 个 head 参数全部保留原形状。四个 weight/bias 块初始均为零；只有 text 展平前 16 行构成 16×16 单位矩阵。image/audio/video 仍实际执行原 affine/tanh，只是固定哨兵的参数为零。

VJP 唯一非零输出 cotangent 是两个样本的 text 展平第 8 项各为 1。令 X 为实际十六维 readout，则目标为 X[0,8]+X[1,8]。不需要调用任何参考 head/readout reverse：

- text weight 第 8 行梯度为 X[0,:]+X[1,:]，其余 weight 梯度为零；
- text bias 第 8 项梯度为 2，其余 bias 梯度为零；
- 每样本 feature cotangent 的第 8 项为 1，其余为零；
- 对第一 cell，active 梯度为 2*ACTIVE_WEIGHTS，age 梯度为 2*AGE_WEIGHTS，escape 梯度为 2；其余 cell 与全部 boundary 梯度为零。

程序保留全部实际与代数参考数组，再检查 813536 个坐标精确数值相等，不使用误差阈值。反向比较允许 +0/-0 的数值相等，但两者原 IEEE 字节均保留。本例只验证这一线性 text 哨兵下的组合链；不是所有 tanh 非零 cotangent 的一般证明，不重跑旧 9 项 FD。原 head 与 readout 逆链各调用一次，新 composed 逆链一次。

## 4. 六个显式拒绝

固定顺序为：features 冒充 StateWords、targets 关键字、被修改的 head 输出、被修改的 readout 输出、内容不同的合法 head owner、把另一个合法 state 的 readout tape 接到当前 head tape。

身份负例均保留具体内容不同的完整原字；不声称相同字节的对象必须因 Python 实例不同被拒。targets=None 只测试 Python 参数绑定拒绝，记录 API 尝试、函数体未进入；不读取监督目标。

组合 validator 不做额外 readout/head forward 或 reverse，只验证已保留内容。对已知拒绝，先写实际异常、请求和事件，再断言预定类型/消息；未匹配的异常停止本版本。

## 5. 完整计数与原件

成功矩阵固定为十行：四正例、六拒绝。upper 行内另有一次旧接口范围拒绝，不能算作零费用。

仪表记录共 28 次 API 尝试、13 个 phase:operation 类别。完整成功时：4 composed forward、4 内部 readout forward、3 旧 head 成功、1 旧 head 失败、1 composed pullback、1 head pullback、1 readout pullback、1 代数参考；setup 另有两个 head owner 和四个 state admission；拒绝阶段有两次 composed forward 尝试及四次 validator 尝试。完整 head 计算为 7 次，即 28 个四模态块、56 个 batch-block 示例。

这些是调用与完整返回计数，不是 FLOPs。验证、复制、hash、代数参考、记录和 I/O 均进入实际 CPU/wall。失败中未完整返回的内部计算量保持未知，不按计划补成实际。

原件以完整结构引用和内容寻址的原始 C-order 字节保存；NPZ 内是 uint8 字节，不把 F64 值重新序列化为十进制。重复内容必须完整读回原字相等才能复用。每次调用仍有独立请求、返回或失败结构，未省略重复调用事实。首错误、部分写入、实际 count prefix、环境前后、完整源快照及 ZIP 成员清单保留。

## 6. 边界与非结论

本资格不调用 QVI、codec、Rust、HIA、foundation encoder、自然 bank、目标质量或参数更新；不重放原 25/28。它只闭合已指出的来源域组合及一条可手算逆链。自然质量、全 21 节点 objective、真实自然训练和样本外泛化仍需要独立固定资格与实验。

完整 SOURCE_MANIFEST 和 EXECUTOR_MANIFEST、实际 Git 发布回执、同一受限进程与原资源门必须先通过；source-only 静态 AST/compile 不作为这十项实际资格的结果。
