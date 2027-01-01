# 调用合同：two_moment_stitched_v1

状态：SOURCE_ONLY。6 个生产文件构成唯一新实现，标准库依赖为 dataclasses、contextlib、fractions、hashlib、math；最低采用 Python 3.8 的 isqrt 能力。本包未运行任何 Python 文件。

## 1. 显式公共 API

- freeze_epoch(*, task_id, encoder_id, model_id, objective_id, epoch_id, row_ids, function_ids, alpha, work, checkpoint) → FrozenEpoch。
- empty_state(epoch, *, row_index, function_index, work, checkpoint) → MomentState。
- import_statistics(epoch, *, row_index, function_index, n, s1, s2, last_event_id, work, checkpoint) → MomentState。
- append_observation(epoch, state, *, event_id, u, work, checkpoint) → 新 MomentState。
- enclose_moments(epoch, state, *, work, checkpoint) → MomentBounds。

公共类不能直接构造；内部字段私有、frozen，__init__.py 显式列出导出。每个模块和每个逻辑组少于500行，全部生产源共489行。普通测试在独立 tests 文件，不混入生产模块。
这是 Python 名义类型与不可变合同，不是针对恶意同进程反射的安全能力。私有工厂、object.__setattr__ 或私有字段的外部篡改不受支持，也不授予外部执行权限。

## 2. 冻结声明与完整身份

row_ids、function_ids 必须是确切 tuple，各含1..4096个互不重复的身份；两条轴之间可用相同文本。task_id、encoder_id、model_id、objective_id、epoch_id及每个行/函数身份必须是1..96个ASCII可见非空格字符。拒绝任意迭代器、list、空轴、超长或重复身份。
R、J 是这两个完整 tuple 的实际长度，不接受可与实际目录不一致的另报计数。目录顺序是身份的一部分，不排序后替换调用者的轴。
alpha 必须恰为 Fraction，0<alpha<=1，既约分子及分母都在1..2^64-1。bool、float、不合法分母范围均拒绝。
目录 SHA256 使用逐 payload 的4字节大端长度前缀。payload 顺序为固定 ASCII 域 hepta.two-moment.epoch.v1、epoch_id、R/J各2字节大端、alpha分子/分母各8字节大端、task_id/encoder_id/model_id/objective_id四项声明身份、rows标签、依原顺序全部row名字、functions标签、依原顺序全部function名字。字符串以ASCII编码。
这个摘要只绑定声明内容。它不证明函数源码、模型checkpoint、样本来源、数据前冻结时点或可预测性。完整 epoch.record() 保留全部原始目录和四项上下文声明，state/result也保留这些绑定，摘要不能替代原件。model_id指完整模型/头bundle的版本声明；objective_id须绑定评分尺度、冻结eta及w的角色。模型报告概率融合不等同于真实生成资源动作，其反馈接口需独立声明和验证。
state 绑定同一个 FrozenEpoch 对象及具体索引。哪怕另一个对象的声明和摘要完全相同，也不能直接替代；恢复时须明确重新 freeze 并走 import_statistics，保持导入限定。

## 3. 状态、严格整数与顺序

N、S1、S2、row_index、function_index、event_id、u 都只接受 type(x) is int；bool不通过。索引须在本 epoch 完整轴内。
最大N=2^40，最大S1=2^64，最大S2=2^88，u允许端点2^24，事件编号允许端点2^64-1。没有按N循环、历史扫描或R×J数组。
必要矩检查及N0规则见 METHOD_AND_BOUNDS。正N的末事件还须>=N-1。导入不验证原始序列可实现性，不把缺失历史补成均匀分布或重复观测。
append 要求传入 event_id 严格大于原状态末编号。旧N已经最大或旧末编号耗尽可用事件时，不能通过重置原状态、退款或新标签自动续行。
本状态只保证相对传入前缀的转移；唯一实际流、事件防重放、恢复归属、跨分支/epoch的alpha支出必须由外层真实记录控制，当前 cross_epoch_alpha_total=None。
返回新状态后，旧状态仍可读取。失败不修改任何旧对象；失败前发生的计算、checkpoint和字典写入保留，不声称失败无成本。

## 4. 结果的数值与统计语义

MomentBounds.status、empirical_mean、empirical_second、radius、mean_interval、second_interval 为只读属性；非空经验值/半径/区间端点是 Fraction。record() 给精确十进制整数字符串对，不经float或JSON number舍入。
非空结果保留原N/S1/S2、导入前缀、行/函数/epoch、alpha/R/J、五项统计乘积范围，以及 j、最小ell、首次翻倍左侧、目标、q、Dj、ceil radicand、原半径分子分母和tilt。
N=0 为 UNKNOWN_NO_OBSERVATIONS：经验值、半径、tilt、两条矩区间与stitch均为None。变量的一般范围仍声明为[0,1]，它不是一个伪造经验中心。
区间目标是 VISIT_AVERAGE_CONDITIONAL_MOMENTS，置信解释明确条件于冻结、可预测、真实数据流假设。future_moment_drift=None；不提供未来矩、条件律TV、NDU值、P256结果或全局策略gap。
两条矩区间只是矩矩形。使用已审矩域极值时还须与 mu²<=nu<=mu 相交，并处理子值误差、费用与真实目标的共同事件；这里未执行该层。
改变函数、动作依赖律、encoder或epoch后，不能凭同名身份继续使用旧事件预算。重复查询同一合法时间一致事件不新添统计事件，但每次计算仍有实际工作成本。

## 5. 工作、错误和输出上界

每次调用传入新的确切空dict及同步可调用checkpoint。预检查发现非空work或不可调用checkpoint时拒绝且不清空原dict；其他错误在已建立的work中保留实际前缀。
checkpoint不接收参数，调用者负责真正的共同截止或额度，终止须抛出原始异常对象；回调返回值不作为授权或终止信号。它不得修改work或私有对象；一个work不用于并发、重入或多个调用。回调自身资源及外部附加数据不属于核心上界。
核心捕获BaseException仅为附加two_moment_work后原样重抛，不将域/预算/留存失败改成UNKNOWN或成功。属性附加失败也不替换首错，caller-owned字典仍存在。
result_ready 表示不可变结果已分配；最后checkpoint通过后才设completed=True。末次拒绝不交付成功结果，已完成的统计、stitch和区间字符串投影仍可留存。
计数是明确命名的API/块操作；max_admitted_input_bits不是所有算术中间位宽。外层须累计所有成功和失败尝试，不将新work当作退款，不把这些计数当真实CPU价格。
返回的名义对象不复制完整历史；State仅引用一个epoch，Bounds仅引用一个State。无隐藏注册表、缓存、自动任务、文件、网络、进程或模型访问。
规范紧凑JSON投影使用 ensure_ascii=True 和 separators=(",",":") 时，完整 epoch.record() 小于2MiB，单state小于4KiB，单bounds小于8KiB，核心work小于16KiB；详见 SOURCE_BOUNDS。任意额外空白、外层错误全文或调用者附加数据须另计。
record()是有限只读投影，不是无效对象解析器或新的科学计算。所有原始入参、函数/样本证据、输出投影与work的真实持久化、flush和退出期限由现有外层监督处理，本包不复制一个新runner。

## 6. 测试与发布边界

独立测试文件只有8个固定行为组，含真正追加、拒绝原子性、不可实现导入统计的保守标记、错epoch对象、奇偶分段切换、最大位宽、首/末checkpoint、目录完整性与objective身份变动。
unittest源码不是完整科学原件留存系统，也没有提供实际Wall/CPU/输出收据。所有51个预定public调用及4次整数isqrt尝试当前都尚未执行。
作者只冻结源、测试、推导、有限容量和完整新增补丁；正式独立代码审阅由ROOT完成，具体一次运行、旧入口复用、实际原件留存及发布由Runtime处理。未改任何Git ref。
