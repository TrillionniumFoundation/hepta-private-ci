# A+B 四臂后继：worker、父门与资源独立静审
结论：PASS_STATIC_IN_SCOPE；本范围未发现阻断。该结论不等于训练已执行、实际输出已满足预算或科学改善。
固定包：89840edd4723c23ea34cce53ff6cd0f3a5d5903d；独审者 repo_audit_v2；本审不修改候选源码。
## 1. 实际读取与复核范围
全文读取 worker 0060823f7dfd25f9e9af89a942f0e983f0ba6d45（478 行／24859 B）、parent 1d0b94d670f1298a54bcf49c189746c9a812a351（338 行／19856 B）。
全文读取不变 frozen_phase b6e6ffa8e1fad77d9f23b217582d38409198567e（111 行）和 materializer 0702167b26b52bf5aeff83161dcb9f87f6ce2f13（108 行）；尾段另读补齐，未用截断输出冒称全文。
全文读取最终合同 e52b94b529adc54d12bb1786e21e0be55c67a593（50 行）、物化合同 a169862e7917bb0a2bbe82cf1c327f9226f12e35、RUN、source manifest/closure、预算及正常请求。
23 件包内原件全部从 Git 取回，独算完整 bytes／SHA256／Git blob；18 条 base64 payload 仅作数据解码与逐字身份核对。
tree 本轮只重读 strict_batch／content_summary／content_improvement 等调用相关段；codec/tree 完整数学主体由另一独审负责，不能把本报告扩成该主体完整复审。
不变 admission 51318c39e852753ffb2c5ed098b25cd6d85b5bfb 的既有全文审阅保留，本轮只补核末段来源与后验检查；model91620、严格核e51a的原字身份不变。
本报告自己的 192 项纯文字／JSON／字节检查全部为真，区别于作者 150 项及另一 peer 61 项；没有 AST、import、候选运行或新的模型调用。
## 2. 精确差分与来源链
worker 的 13 处替换正向重建新稿、反向恢复旧 f6e0d6c34c785af1c5bcb9ad8aa2d7ff1f9f60cb，全文逐字相同。
parent 的 9 处替换正反恢复旧 ed4dfe3c96cda35c0fdf011c061f16ffbaa76eab；materializer 仅十处 TASK 字面量替换，反向恢复 eb72189069daa09fa60d19a833b5e06778ae0877。
parent 的 need／ident／read／encoded／put／alarm／resource_state／load_module／output_schedule／inventory_output 十函数原字不变；另十一项 worker 既有定义原字不变。
新 RUN 3d2eaca1f84657798e9819f1dd970b9e2f965553 与旧 cbc3e293930533ef7fd97b086ba9da778941ada6 仅 schema、task_root 两个 JSON 值不同；bank、runtime、producer、origins 和限额保留原值。
九个 stage source 共 125047 B，连 RUN 十件为 130990 B。manifest／closure／parent ADMISSION／PROCESS argv 与外部 RUN SHA 的链逐项吻合。
八个外部 origin 行与旧物化输入原字身份相同；producer 的旧 codec7f2 身份保持，不因本次训练 codec1e6 改为新 encoder 来源。
外部原件真实性仍依原 ROOT 接收与正常来源前提；本次 Git 字节核对不提升为新的 H 来源认证或生产授权。
## 3. worker 接受与拒绝顺序
新 A 改变 decoder／合法菜单／未完成终端定义。四臂在同一新定义比较，不能把新 CE 与旧任务 CE 直接称为同一目标的改善。
固定四臂各四轮；每个提案先保存完整 proposal/checkpoint，再作实际 tree、严格 CE 与固定 μ 内容评估；没有因 hold 而补尝试、改步长或增加轮数。
三个 gated 臂仅在原严格 CE 门与 content 门同时通过时 commit。joint_ungated 保无条件 commit 的对照角色，但不绕过输入、有限值、序列化或资源失败门。
hold 保留原 current、旧 report／content 摘要和 previous checkpoint；后续确定性提案允许重复，不能把重复 hold 删除或换为成功样本。
固定 μ 使用有序的八个 train context ×73 条规范路径，分母584；路径身份和 context 顺序对齐，四个模态实际质量均要求严格提升，候选规范路径必须结构完成。
count=0 路径仍在完整 tree 和 μ 中；严格区间输入只排除零概率质量，不能删正概率失败路径再归一。完整八 context 的正概率总量仍8192。
新 content gate 编码长度须≤4096 B，嵌入原 decision／verification 文件；这不是截断超大记录或提高文件上限。
held-out eval 在全部训练选择之后，used_for_selection=false；代表媒体按实际 count 与源顺序选择，未按质量挑选。
17 份完整权重和代表媒体保留范围明确；17024 次实际生成／decode 的全部反事实 bytes 没有全部保存，不能由 hash 冒称独立重评分已完成。
## 4. 父门真实验证与错误生命周期
父门读取每轮 decision 原件，与 verification 中对应 JSON 值相等后核七个精确 bool、CE∧content、ungated 分支及 hold／commit 的 checkpoint 身份。
只接受固定八个 train IDs；完整 metadata 通过不代表品质、泛化、生产部署或全参数全局最优。
原 child phase 在独立进程组中只执行一次，无重试；stdout／stderr 各32768 B上限，deadline 后终止／回收组并核 group absence。
原输入路径、普通文件／nofollow、前后 stat 与完整字节检查保留。source／bank／origin 后核仍必要，不能只凭前置 SHA 接受后续变化。
普通错误路径保留可得前缀与诊断；硬 kill、最终 alarm、磁盘或发布 I/O 错误可能阻止最后 receipt，未声明所有失败均完整落盘。
外层600 s，START+576 是含准备在内的共享子窗口，cleanup2 s；后处理、清单和发布仍受外层结束边界，不另授无限收尾。
每进程 CPU480／481 s、FSIZE4 MiB、单CPU affinity、1 GiB cgroup 门保留；这不是跨父子总 CPU480 s 的计量承诺，RSS也不是可相加的独占峰值。
新增 UTF8／Fraction 有限循环不能证明实际480 CPU秒、576子窗或1 GiB必足够；真实终态和成本必须另收。
## 5. 固定工作与输出总量
原工作仍为16提案、17完整checkpoint（56244364 B）、224 trees、17024 head emission／decode、2016 policy calls、16352 canonical leaf scores、28 strict batch、4 oracle、128代表媒体。
新增28内容摘要和16内容门嵌入既有文件；65408次逐模态Fraction加法、4256文本输出、最多268128行访问、各68908896有限分数／argmax key检查和6435072文本DP cells只是静态有限计数。
完整 output_schedule 与485条逐路径 cap 核对一致；成功时另加父级5件，共490；failure inventory 上界514保留。
485件cap之和100104332 B，加512 KiB父级预留524288 B，合100628620 B；距96 MiB即100663296 B仅余34676 B。
parent reserve包含 collection 预留131072 B；decision16 KiB／tree128 KiB／verification256 KiB与最大单件4 MiB保持，未新增输出文件或隐增总限额。
这些是静态上限合计，不是本次实际JSON大小。新摘要／门超任一旧文件cap或总cap时拒绝并保已可得前缀，不要求正科学结果才允许报告。
## 6. 普通物化请求
18条输入含十件新source／RUN、八件既有外部原件；完整原字共278753 B，stdin376498 B，逐条身份与任务namespace精确。
单payload≤262144 B、合计≤524288 B、stdin≤1 MiB均满足静态门；PROCESS内完整代码与CREATE原字、base64及stdin SHA均对齐。
materializer仅create-new或核对既有同字节文件，无删除、覆盖、自动retry或科学启动；九个来源中的当前runtime安装仍由原准入从原路径读取，不假装stager恢复环境。
mkdir30 s与materializer60 s／128 MiB／CPU100／nice15是独立准备请求，内部50 s；不计作延长训练600 s窗口。
## 7. 结论与执行界限
未发现本审范围的静态阻断，无需修改冻结 worker／parent。ROOT可结合另一tree peer和既定正常环境准入决定单次执行。
ROOT后续报告已正常完成mkdir／materializer并完整回读十新件；本审未直接接收这些H原件，不据此补写本报告为独立现场验收。
科学 PROCESS 固定19b414992625133d09d168b94bd0860ef0c9206f；本审未派发、取消、重试、修改ref或运行任何候选。
actual训练终态、wall／CPU／RSS、每件实际大小、接受／hold数仍待该固定新作业原始回执；不借旧四臂结果或组件微性质运行代替。
