# 保存控制的实数包围：固定四案例 runner

状态为 SOURCE_ONLY。未导入或执行 core、runner、reference、模型或 H；静态 AST 解析不计科学入口。执行与普通 Git ref 均由 Root 唯一负责。

本稿包装 Root 已独审的五个 core Python 文件，不修改它们。依据 `/tmp/ndu_real_enclosure_r343_282018/CORE_REVIEWED_BUNDLE.json`：1683244 B，SHA256 `5357fa35f511d51768802668b154aabdc6cebf0539e4420e2a85b111e91efec0`。原、修订 core bundle 均为 13 成员；修订只改 PROOF 的计量/失败保留一句及其 freeze pin。

固定输入为原成功 multitarget qualification 的 M0、M1、M2、M3 完整 candidate JSON。保留其全部 trace、profile、原 q、原五根、原观察梯度和阈值，不重跑 solver 或选取新控制。每个二进制64输入按其准确 dyadic 实数解释，law 由原八个正整数权重准确归一化。原 F64 值/残差/Γ只作比较资料，不作为实数包围的前提。

正常入口为一次 fresh Python 3.14.4 `-I -B` child，通过一次 runpy 调用 `interval_qualify`。仅使用标准库，不导入 NumPy、SciPy、Torch，不安装依赖。科学菜单为四个 `evaluate_saved` 与四个 `constants.bounds`；附六组独立算术/解析检查和七组拒绝，总计固定 4+13 记录。菜单、精度160、exp degree32、log64项、原阈值和预算均在执行前固定，不按结果调节。

`SOURCE_FREEZE.json` 冻结九个运行源码、四个 core 元数据/证明文件和四个完整输入。owner 将绑定其准确 hash、源包、部署字节与 runtime，再调用唯一入口。正常输出固定七个 JSON；整体结果区分：包围是否完整返回、是否有严格正 μ 下界、每例 Γ 上界是否满足原 binary64 `1e-8` 阈值。满足阈值不是包围成立的同义词；负结果完整保留，整体 `passed` 为 false。

输出包括完整 value/gradient 区间、五个返回的 root records、Γ 上界、L 上界、μ_F 正下界、`sqrt(Γ/(2μ_F))` 控制距离上界、保存 z-gradient 的数值误差与近似 envelope 总界。它不包含神经网络 Jacobian 的舍入误差，也不产生 encoder、媒体或训练收益结论。

失败边界：已返回的 forward 与 state 在计算常数前保留。core 抛错前的局部 root_records 不会随异常返回，本 runner 不能声称已持久保存这些中间根；仅保存阶段、Work 检查点、首错和已返回前缀。输出 I/O 失败终止后继科学案例；不覆盖部分文件、不重试入口。owner 的原输入与失败归档保留原字节。
