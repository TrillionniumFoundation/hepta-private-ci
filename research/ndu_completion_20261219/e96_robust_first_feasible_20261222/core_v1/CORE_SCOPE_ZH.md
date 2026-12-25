# 鲁棒 first-feasible 最小核心（SOURCE ONLY，尚非完整可执行入口）

## 固定选择规则

仍是三个 seed、每 seed 八个已保存 F64 槽，顺序为 k-major 再 seed 升序。512 个原训练 context、96 维位移、η=5、ε=1/512 和全部原始候选字保持不变。固定污染集合是 (511/512)·uniform512+(1/512)·simplex512，不是一般 TV 球。原五门记录与原 mean-cheap→CE 顺序保持；新四门独立增加同权重 root 严格增益、质量非降、像素误差非升、路径 MAC 非升。root 比率须对两端使用同一 context 权重。原 Armijo 仍是均匀根实际增益相对原96维 p/4，不扩张为逐 context Armijo。

旧10个已闭合槽必须在各自原位置消费原五门与已实际保存的 ε 诊断。七个原 cheap 拒绝的 CE 仍是 None，不补算或填0；原 cheap 已 false 足够使九门合取拒绝。三个原均值接受点保留其原接受事实，在新协议内因鲁棒 pixel 门失败而拒绝。只有原五门与新四门均 true 才停止该 seed；区间 unresolved 不当作通过，未完成、来源失败、清理失败和预算耗尽也不是数学拒绝。

## 最小代码面

robust_staged_root.py 只继承原 StagedAcceptance：在原 add 接收同一实际 Fraction 便宜差值，在原 _ce_row 返回后接收同一160位向外区间；调用未改 saved_error_math.robust。无新 exp/log、AD、浮点输入转换、模型或 q+ 编译。原 SUMMARY 字段不变，额外鲁棒字段由新父端独立重折叠。
robust_decision.py 保留完整原五门记录，另返回九门合取，不覆盖旧 DECISION。
robust_search.py 复用原24槽资格检查；当前物理调用只能落在原14个未运行槽，旧10不重新发起。新第一可行选择不同于历史 first-five。
robust_work.py 保留原 hit 的物理、原始 proof、可选 CE 与部分失败计数；外部历史 origin 不记为本轮新 forward。新精确算术使用原 saved_error_budget 上限，不增加该上限；其成本与原物理 MAC 分列。

## 尚待本包后继闭合

四核本身不是完整科学入口。外部已闭合 baseline 的源/语义状态/26数组/全部512行、旧 H 与新实际诊断 H、父端独立重折叠、原 owner 与新 contract/freeze、有限状态资格仍须准确接线。旧缓存 key 含旧 SOURCE_FREEZE 与 RNG；不得修改旧 key 冒充本轮来源。本协议没有自动采用、USPS、生产模型写入或新的预算授权。原3000秒/2400秒、2GiB、4GiB门不延长。
