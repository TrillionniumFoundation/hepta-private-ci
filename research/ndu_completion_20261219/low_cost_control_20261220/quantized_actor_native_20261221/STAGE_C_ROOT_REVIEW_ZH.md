# 真实量化 actor 单路径：root 静态审阅

逐行读取 `quantized_path.py`（204 行，SHA256 `95e6765dbffc004c8cbd8d1cec6a76240842117f9ffef9b83f630f543cf56ae1`），并对照冻结 `frozen_generator.py`、`guarded_actor.py` 和 `quantization.py` 的实际运算顺序。本次未导入候选、读取样本或权重数组、运行生成器、编译或调用原生核。在本范围未发现必须修改的确定错误；完整调度与执行资格另行审阅。

## 状态、载荷和随机数

入口在任何 generator Linear 前拒绝 B<5792+576。正式输入要求有限 `[1,128]` 的 observed pixels/mask，第二半区仅为 0/1；checkpoint 的 seed 和 SHA 绑定同一 actor 对应的冻结生成器，加载后的生成器数组设为只读。模型依赖模块还核对其实际文件来源。

初始编码和两头使用 batch-one F64。16 维 h、10 维当前 token、64 维当前 image 构成90维 context，随后加入两个 used 标志、真实账本对应的 remaining 以及三项 confidence。physical 与 virtual18k 分别采用 `(B−spent)/18000` 和 `(18000−spent)/18000`；state/blind 的末三列为零，blind 的前90列为零。每次实际回退支出在下一次构造特征之前写入 spent。

仅被选中的 refiner 执行：T 更新文本 logits 后重新采样；I 更新图像 logits，保留当前 token；两个 refiner 都用过则强制停止。显式 RNG 只在初始文本和真实 T refinement 的 `sample()` 中调用 choice，代码不为 actor greedy 选择抽样。记录首末 RNG 状态和全部采样，终态检查次数恰为 `1+是否出现T`。STOP 分支不生成新载荷，并检查当时 token/image 保持；image 最终取当前 logits 的 sigmoid。

## 费用与失败

实际层形状给出 base=4096+512+160+1024=5792，T=2880+320=3200，I=2880+2048=4928。逐层记录参数布局、batch-one形状、算术类型和MAC。actor 另登记真正完成的288整数MAC与可选288 F64回退MAC；菜单由冻结 liability_menu 在执行前预留当前576及所需后续576。终态要求完整调用之和等于 spent 且不超过B，不把责任预留再次计入实际支出。

异常保留已有层、采样、轨迹、最后完成转移时的 spent、controller失败记录、native最后调用及RNG。中途失败时 spent 不冒充已完成费用总和；必须结合部分层和 attempted/unknown记录解释。持久事件写入失败仍令路径失败；本函数不重试。最终完整stdout/stderr、文件写入和生命周期由尚待冻结的外层负责。

## 原生选择与独立诊断

同一实际 feature/menu 下另外求一次 F64 dot：同时报告旧 softmax argmax 与直接 masked-logit argmax；精确 dyadic oracle 独立给出实数线性选择。发生 native 调用时，另算任意精度整数点积，要求三个分数等于实际输出字节及决策记录。严格动作判据通过时，实际动作必须等于精确实数动作；否则必须等于同状态的旧 F64 fallback。其它旧F64差异保留，不以局部检查声称整个策略分布等价。

额外诊断的F64 MAC、dyadic乘积、整数oracle MAC与真实policy MAC分开计数。feature、choose、纯FFI和诊断窗口各自记录；全路径窗口包含诊断、事件和最终身份核对，排除冷装载及外层导出。嵌套窗口不能相加，该窗口明确不是部署延迟测量。

## 正式运行仍需满足

A/B的实际构建与整数资格、全部源及输入身份、18项固定顺序、1080请求矩阵、舍入和严格阈值边界、前后产物与原件收尾须由后继统一协议闭合。这里只审阅函数源码，没有执行这些请求，也没有新增训练、质量、泛化或速度结果。
