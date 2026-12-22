# R21 固定 22e9 语义审计：第三批 44 路径

## 固定范围和统计

本批保持 commit 22e9f7df460818ba9aaeadd0e08961ca1e81abda、tree 092e11e2f82905aa9703c3b098e97b69be7d5b0f，不追踪 live main。以前的完整 Merkle 差分、131 个浅树身份和 782 个变化叶子仍适用：778 新增、4 修改、0 删除。本批没有重跑 capped compare，也没有把仅下载或词法扫描算作语义覆盖。

在上一版索引 46c6adf6979a59d514c175e7d3e86163eb47539b 的 3417 路径上，新增 44 个完整语义审阅：35 个可识别执行源码、2 个 Python 模板、4 个 CoreJSON、3 个已保存状态/实际结果。新总数 3461/15206，剩余 11745 路径。15206 仍为既有 14428 叶子基数加已验证 778 新增的链式分母，不冒称重新枚举了未变化子树。

变化集内 156 个可识别源码现覆盖 79 个，尚有 77 个待审；两个模板的源码审阅已完成；四个 CoreJSON 的源码语义已完成，但四个运行时接入义务仍未闭合。完整 44 行记录为 ea161912a55636a6654766a85e497d5a988ca762，包含每个固定路径、Git blob、字节数、具体推理和边界。

新增覆盖不计入 CE01 未入仓后像，不覆盖 553 个仅由公共源清单绑定、未逐一语义审阅的上游文件，也不把相同生成体当成额外模型实验。

## 1. 真实参数与前向调用已经追到；全模态闭环仍缺接入

CoreTab 的 network.py、rounds.py、fixture/program.py 和实际 548 行 wrapper 形成真实的表格网络与评估链。五种预处理、ReLU、单标量输出、五折构建及评分都使用具体数组。fixture 依赖标签和明确特征规则，构造 34 个权重、19 个非零值。它检验固定表格 fixture 的执行和存取，不支持“无信息成本发现权重”或“全模态模型已训练”的外推。

Twig 的 359 行实际 wrapper 检查 51 个参数身份、46 个编辑程序，以及 1,479,938 个 float32 字中的 38,011 个非零改变，包含有符号零和稀疏恢复细节。图与张量仍按不透明数据处理；正确恢复字节没有提供推理质量证据。两个模板及两个 builder 的完整字节、解压上界、清单和剩余预算路径均已审，本代理没有重跑云端 replay。

REA 的 ModelHeaderReader、SafetensorsHeader、ModelArtifactProvider 完整处理流式头部、严格 JSON、bigint 形状/偏移、存储范围和文件身份。Provider 明确记录 tensor_data=not-interpreted，且不验证模型行为或推理兼容性。这些 codec 对接入有用，但没有给出“文字/声音/图片/视频 encoder → 共同初态 → Hepta 共享参数控制器 → 各模态 decoder”的运行证明。

SCAN 的真实 Transformer 是共享参数的 pre-LN、双向注意力、pad-key mask 的 token-row encoder，带逐位置输出头。seqgrad.py 严格加载实际张量、在拟合行上检查 Torch/NumPy parity、求梯度、执行 Adam 并导出 checkpoint；没有用代理数值替代模型。有限拟合行 parity 仍不同于全输入算术等价，该模型也不是已接入的全模态因果生成器。

## 2. 强基线比较的实际范围

已完整审阅 SCAN 目录全部 22 个 Python 源码，包括三个实际生成入口、三个 body、真实上游 seqgrad/scanrefs/scanskill/transformer/identity、准备/冻结/保存/读取/监督链。三个入口的全部字面配置由严格 Python-literal parser 解析；执行后缀逐字节等于已审 body。558 项嵌入源清单与保存的 SOURCE_MANIFEST 完整相等，五个实际 vendor 源文件逐项匹配；两个 body 差分独立精确重放。

原计划为 4 个支持族、每族 2 个学习率 × 4 个 checkpoint。实际缩减协议保留资源失败，改为每条轨迹 10 步、每族 2 个候选。四族为 full、embedding/head、新 token 行、与公开编辑相同的 257 坐标。scanrefs 中还存在 LoRA、LwF、L2-SP、稀疏 19%、规则生成训练实现；当前实验未执行，不能因源码存在就算基线覆盖。

每族选择包含原模型，只按 (training CE, bitwise 改变坐标数, grid 序号) 取最小，不用测试分数选。这显式不同于原 CLI 的 V_check/old_check oracle。原 oracle 的 fixed-minus-broken 计数、最终的新/旧准确率变化之和、训练 CE 又是三个不同目标；都不能直接写成用户所提动态全局 NDU 已完成。

实际 training_process/result.json（e1ab7117a7921f94380866a0c613e2e8aca3891f）明确 completed=false：80 次 optimizer/backward 已开始且完成，90 次 Torch 前向完成；最终 base NumPy 评分只开始一次，因 frozen computation wall signal 超时。不能称完整评分成功，也不能把已花成本记零。

随后独立 same257 读出（70bbe1140486425698b5bcbda1283be1d2a9a1be）completed=true，15 次 child 前向、3568 行、0 次 base 前向和新拟合。新集精确匹配仍 0/2568，旧集仍 0.996，joint exact-match gain 为 0；新集 token 准确率从 0.8759410695742471 降到 0.873791212357217。它只约束这个预先选定的候选，不证明其他参数、学习率、步数或训练方法不可行。

协议明确保留：公开 WSP 用 15195 个 model-probed 行和规则知识，而梯度拟合只有 65 个标签；测试输入有既往暴露；测试集为回顾性；一个 checkpoint/seed；257 支持由公开编辑先发现；编辑范数未匹配。因此全 8 点 dev-selected 基线、等信息/等成本/等编辑幅度、多 seed 及新 holdout 仍有实质差距。

## 3. 新缺陷 SCAN-PUBLISH-01：文件存在不代表完整发布

写端：cloud_body.py 51144107d861e9f915a226ddb2d943ab87afdf1b、cpu_body.py 84956df001310f3e88718b7b41a3fa161624e3cd、reduced_cpu_body.py c4954354fcc63b1741dc6b88e1573189a078e64b，及各自生成入口。读端：parallel_frozen_family_readout.py 56ad0b73628521974bb28c6082bd2e5b8860dcd5。

三个写端 save 先对最终路径 open("xb")，随后才 write/flush/fsync。并发读端第 57–58 行只等 path.is_file()，接着 read_bytes 和 json.loads。存在合法调度：

1. 写端独占创建最终 families/<name>.json，但尚未写入。
2. 读端观察到文件存在，读到空字节或部分 JSON。
3. json.loads 失败，整个独立读出退出。

这是由实际源代码顺序给出的可靠性缺陷。没有声称固定归档运行就是因它失败；保存的原训练失败是评分阶段超时，并发读出的中断另有保留记录。该问题不会自动制造一个虚假高分，但可能无谓耗尽一次读出。

下一次独立运行的最小候选是只替换三个 body 的 save，并按原 freezer 同步生成三个入口；历史归档不改，也不触碰已冻结的 CE01 原生批次。保留“不覆盖最终文件”的核心替换如下：

```python
def save(name, value):
    path = EVIDENCE / name
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name("." + path.name + ".publishing")
    with temporary.open("xb") as stream:
        stream.write(json_bytes(value))
        stream.flush()
        os.fsync(stream.fileno())
    os.link(temporary, path)  # atomic create in the same directory; refuses an existing target
    temporary.unlink()
    return pin(path.read_bytes())
```

这是固定 Linux 私有输出目录的完整发布方案，不是一般跨平台或敌对并发文件系统协议。目录持久化仍由最终证据发布约定负责。既有目标使 link 拒绝且原文件保持；未完成临时件可以保留为失败原件。

后续原生反例应以屏障暂停真实 save 在 open 后、write 前，再运行真实读端等待/解码语句。旧实现必须因指定 JSONDecodeError 失败；新实现暂停时最终路径必须不存在，释放后只能读到完整且身份相同的结果。另验既有 final 不覆盖、三个实际生成体与 body 精确一致。不能用 sleep 碰运气、无关导入失败或重跑模型充当反例。本批交精确候选和反例设计，没有执行这些原生测试，没有标记此问题闭合。

## 4. 四个 CoreJSON 的真实接入边界

四份完整 SSA/CFG 已审。bound 先清洗非法 u32 输入，再算 hinge、转 u64、30 次加倍、加偏置，以 2^53−1 作非法哨兵。odd v1 分别实现 35×loss 和 55×hinge；v2 使用 5×(7×loss+11×hinge)，有效域内非负中间值最大 246415360，严格小于 2^32；v3 显式拆开非法/有效分支，并使用相同数学。

以前已保存的 444 条有限 case BigInt 检查保留，不重复冒充新运行时验证。本批另外将三个 odd 原始 Core 文件 SHA256 与真实回执 proof_binding.subject.base_program.sha256 精确核对，三者相等。它们对应曾提交的具体源，不是同名近似程序；规范 Core 与原始 JSON 字节身份分别记账。

三个真实独立回执为 40969ce46faacd63d32bf55a5b4c69d0b23d62e5、08bfee7a527e8e4ff548ab1e71b5e9a3693ceb0d、6ff10cd13c8e1fe6a76aafc0b80f960ee7ae3da2。五项结果均为 SAT、UNSAT、UNSAT、UNSAT、UNKNOWN。最后 Core 到最终 ELF 的返回/abort/调用者字节等价未证，complete=false。bound 的 context 则是另一种未确认操作终态，不能改写成通过或从未发生。

四个 CoreJSON 因此不再是未读源码，但仍没有合格 native/VM 输出接入。HIA 可承载有界、typed、可检查的风险原子；完整后续分布、共同根 eta、累计费用状态、动作 mask/tie、误差间隔、所有运行时证明门与完整成本仍需保留，才可能服务动态 NDU 策略。

## 5. 编排和资源范围

CoreTab/Twig 模板对固定 payload 有先界后解压/落盘控制，不能代替通用任意子进程输出限制器。SCAN 三个监督器保留真实直接子进程退出和成本，但没有完整进程树所有权、统一单调总 deadline 或预捕获日志上界。缩减监督器还依赖旧协议 mtime 与 wall-clock epoch。这里只记录固定实验边界，不重开已验收 B67 修复，也不把研究脚本作为通用控制器验收。

CE01 四站点提案仍为 3e7c2c5ed0d39bc7a9a0cc11cb37cff15a7cb2d4。首轮原生只到 Rust 链接失败，未执行 old4/old6/after10/fmt；最小单线程 linker 修订 DEL 92b231f296441070c71b22c8dd02a81072f91d58 已另交 ROOT/peer。独立 delta peer 77e0a750dd6fdb0e81d9cb157df37409a54c4936 通过，新原生结果另验。它不改变本快照原始源码覆盖，也不把编译失败算成语义反例。

## 6. 独立复核接口

纯 JavaScript 检查器 803c43ea73a3573e03a66f44127f45a1bd2fc8cb 和结果 81c56b2e1ff83b46f4719c6b60af3667ab99eb73 完成 2105 项身份/结构/配置/已保存结果一致性检查，涉及 51 个完整普通 Git blob。严格字面量 parser 为 2f39f4d0ddaf5ba3faec22715ce4ec4c60d6d499；精确 patch 重放器为 118bd234fe7e51ec5559f4d08123c035af96b70b；两个 body 差分为 3f9f86d6fdaff9d111a08aac947cdb573e81382e。

复核接口为 checkAuditBatch3(readByGitBlob, pinText, parsePythonLiteral, applyOne, reviewedRows, bodyDiffs)。它没有调用 Python、Rust、优化器、模型或 HIA 执行服务。语义结论来自完整逐文件阅读与实际调用关系，检查器只核对应输入绑定和有限结构事实，不能自动证明审阅完备。

本批不动 refs、不派发 H、不安装、不改变历史证据。全仓审计及总体研究目标仍未闭合；下一批继续固定 22e9 的 77 个剩余可识别源码和其他未审路径。
