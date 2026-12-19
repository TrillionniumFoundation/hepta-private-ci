# 三根视图 worker / parent / 输出与资源独立静审
## 1. 固定身份和结论
- 审阅者：repo_audit_v2。仅正常 Git 原字读取、纯字符串/JSON/base64/哈希及容量算术；0 AST、0 import、0候选/模型/测试运行、0 H、0 tree/commit/ref。
- 绑定完整准备包 97f035d069b357ce2d106a8a46630d618df3d2e3；worker c6eb7f94f5284e50afbe6b667897b784248da82c，534 行 / 29,541 B，SHA256 1fce928c50d41e692592b378ad34dea6364a189c2be7dba09aa992837c45f446。
- parent 59c5d8c12381cae74bdb23868ac022ea3174d96b，490 行 / 31,018 B，SHA256 e6143f4dc58f2b46b865564e8fe029296b53e4e3969ca843c18e434a201af896；model 51e8c4b80df465cacc44ff2edecbdcd6e32762f7 的生成/报告接口为本审关联源。
- 本范围未发现需修改冻结源码的静态阻断。此结论不预填本次资源可行性、提案通过、实际性能或科学收益，不替代 control_theory 对模型/数学的独审。
## 2. 真实阅读和原件核对范围
- 全文读 worker 534、parent 490（其中完整新 inspect_root_repairs 也逐字对照 delta）、materializer 108、原 frozen_phase 111、合同 31、BUDGET 198、RUN 158；完整读 source closure、科学 manifest、请求参数和物化计划。
- model 本轮实读 177–497 的固定参数、F32整数转换、24-view probe、生成器、修正事务和 propose，以及开头 shape/import；没有冒称重做整个497行模型的独立数学审阅。
- 正常取回全部30件 artifact，逐件 UTF-8 bytes/SHA256/Git blob/LF 数均同 DELIVERY。正常另取旧 worker f68d986e…、parent 6cd6bc9f…、model d04a0e35…、materializer 299a4c4c…、RUN d9826b2a…和旧闭包/预算/18输入。
- worker 8、parent 10、model 3、RUN 2 个唯一替换，及 materializer 同一 TASK 字面量10次替换，均在实际前像正向重放等于新原文，逆序反替换逐字恢复原件。
- 独立核九源码/manifest共156,435 B；比旧闭包仅 model、worker、parent、科学manifest四身份变化。codec/tree/严格interval/admission/phase五源原针不变。
- DATA_CHECKS 包含1,367个本审纯数据谓词，不是科学实验或Rust测试数；作者582核仅作为原件保留，不冒领为我的核验。
## 3. worker 的实际计算、选择和失败顺序
- 固定16 packet 顺序和 train/eval 的8+8分离未变；actor仍只接embedding/mask/公共状态。targets进入原训练损失、train-only修正与评分，不作为 actor 或 encoder 输入。没有新增 encoder forward。
- 每轮先原soft proposal，再单次新修正；无额外候选、重试、backoff或eval选参。修正返回后的完整 candidate checkpoint/proposal 先保存，再原完整树评价和 gate，后续评价失败仍保已写前缀。
- 四臂×四轮、224树、28严格interval、4原oracle、17完整checkpoint、128代表媒体不变。三 gated 臂仍取严格CE改善与完整结构/四模态固定μ严格增益的交集；joint_ungated仍明确无条件control。
- 完成计数只在 propose 正常返回后累加。普通Torch/共享deadline/check异常不被泛化为成功fallback；外层原失败出版路径保持。已完成报告不声称重建未返回的在途计算。
- 对已正常返回的局部 solver_cpu_budget / solver_wall_budget / nonfinite_generation 保未改soft候选和已完成计数；它们不构成不可行性或全局最优性结论。
## 4. parent 与具体返回字段的闭合
- 实核 roots 8、views 24、before 24/after 0或24，八固定目标长度与 ID、创新顺序(0,-1,+1)、完整列布局、payload UTF-8/长度/SHA与目标相等位。
- 文本probe的原字payload与已声明SHA可独立复核；private向量/全logits只存SHA，soft完整checkpoint未保存。因此 parent 确认的是固定源报告与内部整数证据的一致性，不能从这些hash独立重算全部margin或repair半径。
- 369组/扫、66,027竞争者/扫、64扫最多23,616组与4,225,728比较；16次上界377,856/67,611,648。先24组各178竞争者、后345组各179，因此 n=369w+t 时比较数为179n−24w−min(24,t)；369个前缀加空前缀已做纯数据逐项核。
- parent 的 slot访问数、更新数、ball/box计数、完成扫数、stop类别以及16份proposal与verification汇总一致门与生成器的实际计数位置匹配；完整扫后的子窗停止仍明确是soft fallback。
- applied=true必须经完整扫、F32盒、全部109,225词联合整数半径、尾部/非文本参数不变、八initial相等以及24实际F32头/原target-free decoder的完整目标比对；随后仍需原完整树接受门。
- 它保存“至少57/73路径根文本保持”的局部范围声明，不能据此推剩16反馈状态、全部四模态收益、共享参数全局最优或部署通过。
## 5. 时间、内存与生命周期
- PROCESS 保 desktop、原固定Python、600秒/1GiB/CPU100/nice15；parent原576秒共享子窗、2秒清理、每进程CPU480/481、4MiB FSIZE、单affinity/cgroup检查均不变。
- parent真实先完整准入再算 CHILD_END−monotonic，仅剩余正值才开唯一 child；原 phase 进程组、日志截限、kill/回收/终态与迟到检查未改。final capture、source/input复核和出版仍消费600秒父截止，不能只把命令阶段算预算。
- 新4CPU/8wall是求解函数内的协作子窗，含setup/循环，不含before/after probes；native操作或检查点可越过局部阈值。16次名义64/128秒是原worker工作子集，不与worker实际CPU再次相加。
- 生成矩阵873,800 B，work+center1,747,600 B只是形状账。clone、临时tensor、Torch及树仍占内存；不据此证明峰RSS≤1GiB。正常实际监督终态仍为必须。
- 不将 SOURCE/normal历史SHA当未来不可变lease；原运行时与外部295银行/来源仍须本次admission和事后复核通过。
## 6. 输出、JSON容量和物化边界
- 独立构造485个固定child路径并逐一核per-file cap；总cap100,104,332 B，加父reserve524,288为100,628,620，距96MiB仅34,676 B。3 phase/log+2 parent使完整490件；无新文件。
- proposal仍32,768 B。完整原16梯度摘要、两checkpoint SHA、48 probe行、8 root、24 view、25 slot及所有互斥返回字段并集，独立紧凑JSON加LF为27,627 B，余5,141 B。
- 实核90字符有符号margin比任意两个有限F32差的85字符界更宽；编辑平方和预留100位大于盒内109,225词的97位静态界。全部固定字符串/整数/布尔和数组长度已核；该并集不是实际发生的科学结果。
- worker与parent对verification/tree/decision/manifest仍有原强cap，实际JSON超过即失败保前缀，未偷偷增配额。有限形状不能代替未来实测每件大小或出版成功。
- materializer INPUT18件310,163 B，其中10新TASK=162,400 B（九源码/manifest加RUN）、8外部原件147,763 B；每条base64正反/bytes/SHA和新源原字全核，8外部条目与旧INPUT原字全同。
- stdin418,489 B保持≤1MiB，总raw≤512KiB、单条≤256KiB。CREATE四字段为母source独立create-only；source108行只有10 TASK替换。原50秒内部/60秒外层/128MiB未改。
- 第九runtime receipt不由materializer重建；完整RUN仍指admission按真实路径读取。现成Colab环境与desktop版本/资源/来源合同不等价，此包没有可派发云请求。
## 7. 审阅工具自身记录与尚未取得的事实
- 本审最初11个“原字相等”谓词把UTF8 Uint8Array序列化为对象、把base64解码Array序列化为数组，错误报不等；当时长度/SHA/base64均已相等。已改为同长逐byte比较，11项均真，全部1,367项通过。
- 初次11项失败及修正原因保存在DATA_CHECKS.reader_correction；未改任何候选、输入或预算，不把该纯数据读器错误归为科学失败。
- 没有在本轮运行候选/AST/模型或查询H，也没有Git树/提交/ref变更。actual start/terminal/resources/accepted_proposals/outputs仍未知；可否正常执行只由ROOT按完整独审与真实环境准入决定。
