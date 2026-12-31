# 独立只读审阅：时间一致校准与受控漂移账本

审阅人：provider_integration。方法：全文读取固定数学原件、两份 Rust、Python reference/control/runner；未执行本批 Python 或 Rust，未修改 root 文件。下文通过仅指静态数学/源码审阅，不是测试终态。

## 来源与修正顺序

数学固定 main63013c416ce53a464de2d071e6891b1d03b87e1d：
adaptive v2 blob33bd58a6e6f8eeea3625d81bde645b558423aa59，SHA d53dddbe3313dd059278afe5e91657583faa1081613bf2d5dbf15ede41ab0f1d；
controlled drift v1 blob45a4b093354290a1392dc539c10ea9b1247471a8，SHA a138312154d80f51ea55dbcc0c473123252a149b46e1d16a288ad94c95c26b68。

初读本地 Rust SHA49063055adb17ee8cf83cb8358665a309b665ee1407cafcdda53123984ce737d、10 tests SHAe4262c3b0b7325a5e52497e361f1afc99e36212d9f174454aeebe20653ddbebd、reference SHA0d7d9fa43440836617906b88e1a98e6fb40f5edd958b11ddf3f0966f07cdfbe4。后续 dda22492fbf09716310c5bd915d485ec9eeb4e22 未改这三份原件。

初读 check SHA2972b7d0bcc0de58253c4d34536fb47ba1364e815ec712c4ba578c02a01c1412；初始 runner SHAf460e6715b292939765ca90dc1d95e31a0c39d3b30289b4edb0ca73c4c02fa2c（从初次完整 cat 工具回执分段保留，不从已变更当前路径冒认）。发现控制依赖 assert 而 child 只有 -B，可继承 PYTHONOPTIMIZE 导致断言消失。未声称此环境问题已实际发生。

向 root 报告后，独立从 dda22492 全文读回：
check SHA80ac3101b301f633952e7526dda06a1c249212d51e0666878043ed263aa54e0d / blob781590456abdf34643cc54db57e1d455b4ac3a1c；
runner SHA75ddd1cd5506b751dc05d4034af1e5e2efdfe967cd5a8b2ee3a8a8785177c9ea / blobead15fd503f35b81ea686173815baa0545a95f72。
新 check 用非 assert 的 if 检查 __debug__ 和 optimize=0；runner 使用 -E -B、前后检查 manifest 与解释器、要求 child JSON status=passed。该具体缺口在后继源码静态闭合。没有把新身份写成原控制已执行。

## 数学核对

1. 自适应行在结果前可测、每行真实条件律固定时，选行指数过程确是超鞅。非空真子集覆盖 TV 的单侧最大值，已经含互补方向，不漏第二尾。
2. 每个 epoch 使用固定 lambda，e=floor(log2 n) 与 m=2^e；lambda=4epsilon 给 crossing 时 log M>2N epsilon²>=L。对全部子集和 epochs 并集，1/[(e+1)(e+2)] 总和为1；随机访问数未被当成预定样本量。
3. 原整数上包的 epoch 项与基本 k 分开，A<2^52、B<2^36、平方搜索<=2^40。不能把 k+epoch 当旧接口合法 k。此审阅没有重新运行整数半径模块。
4. 漂移稿以本次 q_(j,s) 中心化，得到经验律对“被访问真实条件律的路径平均”的覆盖；不能换成当前版本条件律。
5. 新样本来自更新前 q_(j,t)，对旧目标的新增距离是0。全部现有 N 条样本再向更新后律移动，每条增加至多 eta，故 U_new=min(N_new,U_old+N_new eta)。即使未采样也要加该行变化；饱和不会删除原历史。
6. 候选与代理差只进入临时比较半径，不能写入已经发生的历史漂移。随机漂移证书必须另有全部行/时刻共同事件，失败预算加到统计 alpha；新版本不能重置原全局预算。
7. CTMC Duhamel 公式和最大行 l1 范数界成立，前提是共同状态语义、固定时长、两者确为合法生成元。发射项须为完整联合概率核。拟合生成元的参数差不是自然真实过程的漂移证据。
8. 任意停止的覆盖是联合事件上的结论。若可能不停止，只能说“停止且界失败”的概率上包，不能换为“已停止条件下”的同 alpha。跨外部时间漂移不能把局部获益累加成固定全局目标单调。

## Rust 与 Python 的实质核对

- 非采样行仍更新；row registry 与 updates 等长同序，id/precision/count/domain 都在结果构造前校验；旧 inputs 不可变。全批最多一行计数增加1。
- N<=10^9、Q<=2^20 下 NQ<2^50，更新和<2^51；increments<=4096。代码中的乘/加不会在合法域内溢出 u64。
- ceil(u/N) 用商加余数非零；只在 N>0 求除法。统计/候选/代理/漂移各<=Q，和<=4Q<=2^22。返回半径向上取整后截断Q。
- singleton 与无样本快捷返回之前仍核 scope 和输入上界；singleton 的0来自完整结果集只有一项，不代表观测或权限凭证。
- 10个 Rust tests 包含27/88→3/8手算、未采样行、饱和后稀释、最大域、后段非法导致整批拒绝及多行同步采样拒绝。55,550 个前缀来自5个初始二点律、每步10个采样/新律选择、深4；比较实际历史 law 到当前 law 的 TV 距离和，不只是再次计算同一递推式。
- Python 还显式演示“漏更新未采样行”给假小界；refusal 与 caller-supplied law 枚举是确定算术控制，不是新的独立统计样本。

## 未闭合范围

公开 Row 是一个值，不是有历史来源的 opaque owner。API 只匹配“调用者提交的 registry”内部 id/outcomes/n/precision；不能检测调用者整个模型中漏了哪些行、语义/版本被重贴、此前 U 被回滚，或真实 eta 未被上包。statistical_numerator 也不是由此模块独立认证的时间一致统计事件。

因此本源码闭合的是有限算术接口与给定假设下的不变量；真实 owner、版本/全局时钟、来源授权、完整行集、持久提交、真实费用和统计预算接线仍需工程证据。runner 资源限制与输出长度事后检查不等于本审阅证明了任意后代树的硬资源上界。

结论：数学与两份 Rust/参考算法未发现阻塞的算术错误；断言环境风险已由后继精确源码修正。实际执行是否通过只由 root 的后续原始回执决定。本独审新增执行数为0。
