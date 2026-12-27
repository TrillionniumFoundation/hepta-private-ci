# 四模态真实 actuator 核心：独立源码审阅

## 结论和范围

对冻结的 11 个新 Python 模块作了全文静读，并核对 text_block、原 heads、learned composed、media、actor/trace 和 C0/CE 三个 helper 的相关接口。新核心 manifest 为 `2c8a8e6c8377b9957b4f0c41983c7bd716d475731c2390372fd6598fe8150fbe`。在这份限定范围内未发现确定阻断，不要求改动已冻结核心。20 个继承模块逐字核同，但本审不宣称重新证明全部旧物理、native 和 codec 实现。

本审没有导入候选、运行数值或资格、读取新目标、启动 h 作业或修改 Git。它也不代表完整执行器已经完成。

## 真实前向和反向接线

新的 paid 动作确实把 16 次 q.step 的末状态送入 learned readout 与原四头，再通过被选模态的同一 actuator 生成采用的输出。其余模态继承 common static。这个路径消除了旧视频修复完全不使用物理细化状态的结构缺口，但是否有正收益仍需实际完整表与强 Direct 对照。

局部反向保留所有未采用词的 previous-output carry；数值分支先对新 raw expression 求 tanh 导数，直接进入原 head 的线性条，避免再次经过原 numeric heads.pullback 而重复乘导数。共享 slot 的梯度相加。四个 root actuator 的 feature 条和原输出 carry 先汇总，再恰一次 learned readout 反向。paid 端各有自己真实末读出；q.pullback 返回父状态，不偷偷重复 initial/input 反向。

这里仍是固定 mask、slot 与事件支持下的连续表达式局部 VJP。硬 codec、argmax、质量函数的导数不由此获得。未来完整 reverse 还须合并 critic、event law、C0 preference、兄弟 physical carry，最后统一进入 initial/input。

## C0、费用和对照

新 adapter 明确限定 root 的 1..4 动作，完整绑定 actuator、critic、资源价格和共同输出身份。四个 drive 与 actuator 分开，事件 law 诚实复用两个旧模板。native 使用实际 raw weights 和 increments 求 population moment，不强设 covariance 为 1。原 `_step_record` 的 StateStep/scalar ABI 相符。

终端费先进入 child 值；当前细化费在 C0 之后扣除；dynamic root 和 critic 费位于声明的外层位置。不使用 cubic 的现金平移性。原 action CE 与 context CE 的接口相符；保存 logword 的实数质量和不必恰为 1，但同质量 CE 仍单调、平移等变且在 sup 范数下 1-Lipschitz。

16 个静态子集来自同一 root 上四个实际 actuator 返回，使用同一参数和可见信息、不执行 paid ticks。它们是强的有限模块对照，却不是独立优化过的全部 Direct 网络最优值。入口判据明确支付 critic/entry，回退 Stop 也不能抹除已经发生的 critic 成本。

## 静态计数

两行合计 18 个物理状态、48 bundles、192 payloads、256 q.step、8 fresh LINEARIZE、0 native VJP。新增参数为 T 6392、三个 numeric actuator 9728、drive 20、critic 115，总新词 16255；原 829287 词保持，总 845542 词 / 34 块。

命名调用的逐项求和为 `2*(16+184+314+216)+1+12+18=1491`。显式新循环的乘法为 `1700278+4794*(k0+k1)`，加法为 `1789830+4794*(k0+k1)`。原 text_block 每个位置确实各有 1598 次乘法和加法，最后包括 residual 对原 logit 的加法。它们不是整机指令计数；旧算子、验证、哈希、复制、stencil 和 native/target IO 另有真实成本。

## 下一闭包必须保持的边界

1. 当前 Recorder 的 request/return receipt 要求实际 durable。group Store 的 append 返回不能直接标成 durable；外层须落实 flush/readback，或另立明确的新缓冲语义版本。
2. 真实 target reader 只能在整个 48/192 与 typed graph 全部封闭并读回后接通。字典身份检查不能自行构成宿主权限或来源准入。
3. 原 owner/cohort/environment、旧费用精确映射与新增 normative 价格、原件归档和 normal 成功门仍须独立闭合。价格入口允许的广范围不保证 child 全在 native box 内。
4. 全图 VJP 和部署 sampler 尚未完成；本片是深度一有限离散控制核心，不是连续四模态资源 alpha。
5. 新 owner 必须重生成全部输出并 fresh C0。有限表误差、训练 MSE 和局部梯度不推出全域 critic error；数据曝光史仍按开发材料保留。

原冻结目录未修改。本审各文件精确身份、已读依赖与完整判断见 INDEPENDENT_REVIEW.json 和 IDENTITY_CHECKS.json。
