# 阶段 A 捕获源码独立窄审

审查协议 SHA 为 `c6055b79fff56cf5afbe214bb8620dff2baab5e1a91ae09197cd04445119dd1e`。只读五个执行模块、输入/方法合同和原 Predictor、terminal、speech decoder 接线；本地 SOURCE_MANIFEST 的 14 项长度与 SHA 全部匹配。未导入被审模块、读取远端私有 CURRENT 或运行模型。当前未发现数学或执行接口阻断。

五源码身份：capture_train `b3efa9468e58100a24b46fd599576a1f21a1ee80270500591c1ea54db3520996`；capture_io `2988956384ade9ab15f6712fa928c385625dbe0cec040693b790be6c4167d66e`；capture_math `93683a57bc368eb189272a68cb2c46c5b42fdaeefdb0b3011f9c83e76fd3f609`；capture_sources `7d39fff457fbac8d231b2f6d50b740fa9fc3a2e1c4cc25c7e8c7b6043e37c1b9`；capture_models `eb7da0cf9ed887927d9f54740b6517c676c2bbb3093146de93462d1a373941c5`。

## 身份、数据与前向

每臂实际 CURRENT 只读取一次，采用 weights_only/CPU；完整 image/speech/context 的 44 或 48 个张量身份、六步已接受状态、最终 generation、原 ARM 和 artifact manifest 都必须相等。没有用旧初始 checkpoint 构造器替换当前模型。image TRAIN Yi 从同 generation 的原摘要恢复，不运行 image 模型，范围和 bytes SHA 另核。

输入是固定原 64 条 TRAIN。原 int16 PCM 经 F32 除 32768 再转 F64，与冻结 normalized bytes 比较；长度来自原 u32，要求 1..4096；padding 目标为零；source row 和 valid count 逐记录绑定。不是新 holdout。

每臂 8 个 batch8 沿原 Predictor 执行。Linear/Tanh hooks 只 clone 且返回 None；Tanh 输入必须是当次 Linear 输出同一对象，Predictor 返回必须是该 Tanh 的同一输出对象，没有额外 Tanh。eval、no_grad、非 inference_mode、参数引用/version/value、输入与 RNG 前后均检查。构造位于 fork_rng 内，完整 CURRENT 本身再次核验。

原 terminal 的 speech `−1/4−MSE/2` 与有效 mask 保留；TRAIN Yi/MSE 最大绝对误差门预先固定为 2e−12，位相同另报。无法由源码预知是否实际通过。

## A64、私有布局与准入边界

A64 是 atanh(1/3) 的 64 项正有理部分和，尾界 `1/(129·3^129·(1−1/9))` 正确。每个有效 binary64 用 as_integer_ratio 和整数交叉乘；仅 |z|≤A64 准入。尾区间和超上界都保留拒绝，不能用舍入 Tanh 输出推定精确域。

私有 raw LE 六字段为 h、z、原 int16 targets、u16 lengths、image_y、speech_y；offset 是 0、32768、2129920、2654208、2654336、2654848，总计 2,655,360 字节/臂。字段及整包各有 SHA，无 torch.save 或新权重。下游必须同时绑定最终成功 RESULT 与 source/input/generation；中途 cache manifest 明确 postcheck pending，不可独立当作完成。

域拒绝按预声明继续剩余纯捕获；baseline/身份/资源错误停止。阶段 B 只可使用域与最终身份均通过的臂，不能因阶段 A exit 0 忽略 `COMPLETED_CAPTURE_WITH_DOMAIN_REJECTION`。

## 资源与未执行状态

合同为 ROG 原环境、单 CPU、nice 15、2 GiB cgroup，内 150 秒/外 180 秒；检查真实 self cgroup、affinity、nice 并记录 peak/events。最多 1,048,576 个有效坐标检查，仅 4 次 CURRENT load、32 次 predictor，无 backward、求根、编辑或候选。

本审查未宣称远端当前 50 项身份门、资源余量或矩阵已经通过。实际完成、误差、域与终态以原执行记录为准。捕获 z 的实函数资格不等于 round(kW)、round(kb) 后实际图的全域资格。
