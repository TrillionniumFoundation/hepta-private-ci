# 首次执行前的修订记录

这份记录描述源码阶段的发现及修订，不是测试或实验结果。

## 初稿的实例身份缺口

独立审查发现，最初的 challenge 只绑定 model、request、当前状态和整数输入。两个 owner 对同一模型、同字节请求分别 start，可能产生相同 challenge；owner 类型本身不可 Clone 并不意味着不同实例之间的回复不可复用。初稿中的 cross-owner 单测只改变配置摘要，尚未覆盖同内容的两个实例。

初始草稿未先保存完整逐文件 SHA，因此不把事后描述或重建称作已保留的原稿字节。独立审查原件明确保留这个来源限制。该稿未编译、未运行资格，也没有 Git 发布后的实际结果需要作废。

最终候选添加内部 Linux OS 随机进程 namespace 和有溢出检查的 AtomicU64 counter，并把得到的 session identity 加入 challenge。调用方不能指定这个值。随机源失败或 counter 耗尽在物理初始化前拒绝；session 是公开关联值，不是策略随机数、凭据或恶意宿主认证证明。

第9个新增测试使用完全相同的模型及请求建立两个 pending owner，检查 session/challenge 不同，第二个 owner 拒绝第一个的回复，并保留两个 owner 各自已发生的 init/controller 费用。桥接同时检查一个请求内 session 不变及固定矩阵中176个已发 challenge 的请求身份不重复。

身份合同只覆盖通过 exec 新建的 resident Rust 子进程；不存在 Rust namespace 初始化后的 fork。这里没有证明任意外部宿主 fork 继承 OnceLock/counter 后仍唯一。

独立审查原件 SHA256 为
`0174de82907c3c290e81597348dd4204068941b97e20a0116e6f106dba37f63c`。
它全文审了7个新增 Rust 文件，对 Python 只检查了 session 传播片段，未声称独审整个部署脚本。之后的 Rust 改字仅为 session 模块两个数值参数添加精确参数名注释，分别为 `AtomicU64::new` 的 `v` 和 `checked_add` 的 `rhs`；独立最终绑定另外保存，不改原审查。

## 部署保全核对

publication 和 binary gate 收据按原字节复制，不通过 JSON 重排伪装原件。Git commit 必须为完整40位小写十六进制，测试计数及 binary 长度必须为真实整数；零长度二进制和布尔值冒充计数均拒绝。

输出比较同时检查完整10个 token probability 和64个 image 值的长度。原始172个正向、8个负控、全部原数组和费用不变。

外层在子进程创建失败、等待异常或超时时均保留原计划、stdout/stderr和实际停止状态；如果无法确认进程组停止则明确未知。执行中的 ELF 进入/返回单独 fsync，未返回状态不能补造为成功或零工作。collector 只读已有输出，不重放科学过程。

以上修订没有增加新观察、改变模型或 HIA ELF、改变 cap40 收费、改变比对容差或开始科学执行。完整候选须先审阅和 Git 发布，再执行唯一首次 prepare、9个新测试、new release probe 和180请求矩阵。
