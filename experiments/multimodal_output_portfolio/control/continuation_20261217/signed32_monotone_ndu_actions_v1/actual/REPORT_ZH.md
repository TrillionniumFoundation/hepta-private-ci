# Signed32 + monotone NDU：实际完整 crate 验收

## 实际结果

普通 GitHub Actions run **50556593614** / job **155997288084** 正常成功。事件提交77696042899cf0fdbc6d043714536d7ee03b38ce，测试源码固定c55ae4afb97681fba69ea9114c91cb8082e2d5ed，源码树f5fa1649c8139aa319f406461c0ec22b493445f1；history/format base为6c7b8adfd8470c8162ac7da665708b3c2ba331b0。

原始 JUnit：**194项通过，0 failure、0 error、0 skipped**。55个必需叶全部出现且成功，包含原47和新增8个Signed32回归；其中原9个monotone Y/Z回归保留。本次没有以筛选8个新增测试代替整包测试。

| 阶段 | 原命令 | 结果 | 包含构建的wall秒 |
| --- | --- | --- | ---: |
| 测试 | just test --locked -p codex-hepta-ndu | exit0 | 51.74723792076111 |
| scoped fix | just fix -p codex-hepta-ndu | exit0，源码无改动 | 19.318057775497437 |
| 格式化 | just fmt --base 6c7b8adfd8470c8162ac7da665708b3c2ba331b0 | exit0，仅测试文件格式 | 0.2651689052581787 |

原nextest XML记录测试执行时间0.953秒，与上表含编译/启动的测试阶段区分。回收子进程加本进程CPU为69.057042秒，发布前wall76.672133秒；各进程RSS不相加，也不声称本工程门具备科学候选的1CPU/1GiB cgroup合同。

## 全部原件与独立接收

完整ZIP原件2324497B，SHA256 e352baeb56933f87eb70ced7ba7816db034324456fae7125cd3e5215da5c7626，Git blob b389957db0bd52d6aacd68546e2ab5bddbe38d23。共645个唯一文件、展开9116822B。638份manifest正文、七份外层元数据全核；50命令记录及其原stdout/stderr、5×78源快照、80个源/工程身份全对应。

ROOT保存数据审计 **3528项通过**。它只读取原ZIP/JSON/XML/patch并计算字节身份，不重新编译或运行源码。另从正常job日志独立重组5个完整原件、66个base64块，全部逐字等于下载ZIP内对应文件；没有仅靠摘要补正文。

原始日志、命令、所有源前后像和原JUnit均在完整ZIP中。单独附receipt/manifest/JUnit/patch供查看；这些副本保留原字。执行包、数据reader及本次20项固定run适配账亦保留。

## 唯一格式后像

fix没有改源。fmt唯一改变：
codex-rs/hepta-ndu/src/signed32_monotone_step_shadow_tests.rs

前像7376d095dfaff821dc308c2a40681ec45d27c557，12694B/293行；
后像bbf0753042278d8203b6425af4f5583e02741786，13173B/340行。

九个完整hunk经ROOT与独立审阅，双向均复原全部原字，仅断行、空白与一个无新语句的if表达式块，8测试名、字面量、断言及错误期望不变。当前研究分支前像再次逐字核同后才应用这一后像。core和lib未改。

严格保留 **postprocessed_content_tested=false**：194项绑定测试时c55前像；按仓库test→fix→fmt流程，未在格式后重跑测试，也不将本测试结果扩张到之后的新代码。

## 关闭的范围

原physical Q16质量与tilted utility分开、Gamma=0但physical mass正的承诺义务、同公开后继的原continuation/承诺一致性、精确sub-ulp累加、4096 bytes输入界、原native错误优先级及输入不变均有本次实际回归覆盖。

这是固定Q32承诺类型的局部Rust桥接。原32有理质量底线仍需无损表示映射，后继有理接口另行准备；这里不把Q32自动当作任意原有理floor的等价实现。全局Bellman求解、共享神经权重可实现性、真实终端质量/费用来源、默认生产链及四项连续误差仍不由这次工程测试闭合。原DENY_ALL及四None完整保留。
