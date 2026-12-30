# NDU 时间尺度：一次冻结有理数实验

状态 ACTUAL_SAVED，36 个案例、230 条检查、0 条失败。
这是纯数学有限转移核的精确算术执行，不是神经模型训练、原生 HIA 性能评测或扩散收敛实证。

菜单在执行前以 Git blob 82921af73a155499ccdb56adafa1d6c408e42e80 冻结并全文读回。
实际执行源码为 e1e509b5cd86bac6ce0f4449f9fc895b6f5848cf，7033 字节，SHA256 14745e759bed7bde88776224e0c140ff30bd200090fea38d57e17e43d8c6ee72。
完整原结果为 674d09888ce7eea0e96ce4ee2ebac86c1fdf34bd，54517 字节，SHA256 1d0188e3ea780d95a01b42be021d87d996e51df448f90f268d5a99886c2fa104；已全文读回。
一次请求在工具派发前被到达消息中断，没有执行；其后实际执行一次，没有重跑科学菜单。

24 个 affine 案例检查完整二点概率矩、风险权重和离散生成元的精确误差公式。
6 个两动作案例在 dt=1/4,1/16,1/64,1/256,1/1024,1/4096 上确认：
risk scale=dt 时唯一选择 B，risk scale=1 时唯一选择 A，且共同 beta W 不超过1。
后者用两边非负的精确平方比较判断，不数值求平方根。
6 个 fixed-h 案例确认不按 dt 缩放 h 会产生 -1/(3dt) 的发散生成元；正常缩放的生成元趋向 -1/2。

固定的 Pythagorean 平方根由平方恒等式验证，不调用 root solver。
计数为 36 次闭式缩放 backup、6 个固定 h 对照值；模型/native/数值求根/backward/训练更新均为0。
所有判定使用 BigInt 有理数，display 仅显示十进制近似。检查源码和执行环境为标准 JS 工具运行时，没有请求 Colab/Kaggle 计算分配。

SCALING_ACTUAL.jsonl 包含1个 header、36个完整 row、230个 check；未省略失败行或精确分子分母。
将每行 JSON 按 type 分组可恢复原 header、rows、checks。
EXACT_TIME_SCALING.js 导出形式为两个普通函数声明，调用 runTimeScaling(JSON.parse(menuText), exactSavedNumbers())。
它不会在文件加载时自动执行；未来重算是新一次执行，应单独记录。
该实验只检验冻结算例，不能替代完整论文推导、全空间一致性或真实联合语义控制任务。
