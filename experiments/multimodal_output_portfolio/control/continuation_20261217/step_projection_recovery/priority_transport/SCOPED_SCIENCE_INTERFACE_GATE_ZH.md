# Scoped evidence interface：首次工程门的前瞻协议

本文件只冻结新接口的工程样例。状态：未执行。环境在最终 fixture 源准备期间重新连接，因此最终 fixture 尚未做本地 AST/import/执行；不沿用主审计器已完成的静态AST检查来声称它已通过。

## 冻结对象

- 新 main：`9dfee57483d4b97207d4634ebeb39d74004baf80`。
- 新 evidence support：`09091b537cf3d7fedcfc9c52787d1404d86789f1`。
- 原 metrics逐字副本：`0f2b664d79a049f735883f9dcf130db9068b8dd4`；common原件：`231891c56ecda616bd7601baa145a8c5b1f9e869`。
- 新 fixture：`verify_priority_science_interface.py`，Git blob `6bf854bb4f4f7da62b809bc9b5747561b051099b`。
- 接口总协议：`dfef4e7328f037b5f32c33ef00fa54db03329373`；主源码AST原件：`e7a37b92cda81cb3b3a11c4f86e95446b529e499`。
- 独立静审：theory `f93584230de1fde25f0c042b8e449975800876f9`、repo `28072346afd4e43f309e4986172c29a925f3ac00`。两者未执行 fixture 或科学。

fixture依赖本目录已有 `references/frozen_inventory.json`、`original_base_manifest.json`、`contract_derivation.json`、`sources/source_manifest.json` 与8个原科学source角色。全部12个reference的精确Git blob在fixture内固定，执行前后记录bytes/SHA；4个审计模块有精确SHA256。原source角色只读作字节，绝不import或调用。

## 固定20项

前5项为合法接口样例，其余15项必须拒绝：

1. core四个aliases，仅原JSON报告字段；实际主入口不得给出数值/full evidence成功。
2. primary95原manifest-bound文件的完整逐件字节读取与结束复核。
3. finite131相同字节级覆盖。
4. full167相同字节级覆盖，PT只作为不透明字节。
5. requested primary即使最初report还含PT，metadata-only记录仍不得被标记为该scope已独立重哈希。
6. 少一个primary成员，不能依赖报告里伪造的complete计数通过。
7. 只有primary，requested finite不能自动降级。
8. 只有finite，requested full不能自动降级。
9. transport_tiers完整不能替代original-manifest-bound tiers。
10. 原science complete=false时，实际主入口返回false/异常，不尝试数组、不产生指标。
11. 错误report SHA。
12. 错误provider manifest外部SHA。
13. terminal/job身份与execute/manifest不一致。
14. core包含typed missing placeholder。
15. 实际用过的science文件在结束前改变。
16. report原件在结束前改变。
17. 未下载weights的metadata大小/SHA不符原166manifest。
18. 旧wrapper身份不得作为新transport。
19. 审计支持源SHA不符，必须在compile之前拒绝。
20. 原execute JSON包含重复键。

14项抛错型负例还核对预声明错误消息，不能因其它先行错误而假通过；第10项核对结构化失败报告的具体消息和false flags。每项进度写入verification.json，异常保留traceback并令该项false；所有20项和末尾源复核通过后才可complete=true。

## 样例真实性和适用范围

三provider原件在这里是显式制造的counterfactual fixture，身份使用synthetic标记；不冒充真实execute、terminal、provider receipt，也不满足真实调用时的外部认证前提。固定inventory/科学source/contract身份是真实引用，模拟的NPZ/PT正文则是清楚标记的普通文本字节，不能作为合法数组或真实模型参数。

这组门只验证新增的证据接口和失败语义，不测试新科学数据，不复算18格数值，不把95/131/167 synthetic bytes覆盖写成科学验收。20项不会调用safe_npz读取fake正文，不解pickle，不执行训练代码。NumPy仅因载入审计入口成为依赖；测试结束要求Torch未导入。

主数值算法保持的依据是已实际完成的10函数+finite8statement AST全等及独立静审；本门不会重跑原22项数学或原transport T1–T8。真实科学artifacts到齐后仍须单独运行新审计入口，保持requested scope及真实三锚/reader执行来源。

## 拟议的唯一执行资源

此处是待root审阅的前瞻小门，不是执行授权或已运行回执：primary单CPU，nice15，core dump0，AS1GiB，CPU8/9秒，parent全阶段wall15秒；BLAS/OMP/MKL/NumExpr线程均1，`python -I -B`，optimize=0。AS额度用于NumPy导入的虚拟地址空间，不为科学计算增加预算。外层在科学模块导入前记录actual affinity、nice、rlimits，并核全部固定源/输入前后身份；正常退出也必须证明owned process group消失，超界/残留/日志或最终receipt发布超时一律失败。cleanup最多2秒，只用于回收，不能把超界工作变成功。

fixture源只接受create-only output目录。预计输出是小型synthetic文件树；拟议总artifact上限16MiB，保留源码快照、完整case JSON、stdout/stderr、returncode、timeout和资源原件。依赖缺失、资源不足、断线或失败都保留原身份与partial，不修改阈值/资源后静默重跑。最终supervisor/profile经root审阅冻结后，才有一次首次工程执行。

## 固定监督入口候选

新文件 `run_priority_science_interface_bounded.py`，Git blob `0ab2855213bb6aab69ac68291968d9773a071420`（294 行、16544 bytes），仍未 AST/import/执行。此时只完成 Git 原件保存和 JS 文本方式的 12 个 reference pin 与固定 fixture 的逐项一致检查，不能称 Python 语法或运行已通过。

它固定 17 个输入 Git blob：4 个审计模块、fixture、12 个 references；每个源读取上限256KiB，合计1MiB。先读取并核同一份字节，然后复制到全新普通文件快照；child 仅从该快照运行。执行前后重新核原件、快照与 runner 自身字节。8 个旧科学角色仍只作为 reference 字节，不执行它们。

父级仅使用标准库；它要求 Python3.12.16/-I/-B/optimize0。child 在任何 NumPy/auditor import之前设置并记录单CPU affinity、nice15、RLIMIT_AS1GiB、CPU8/9、CORE0以及固定的7个线程环境变量；父级逐字段核验这些实际记录。NumPy具体版本按真实导入记录，这个纯证据接口门不据版本字符串声称任何数值精度验证，也不安装依赖。

15秒从源码读取之前开始，包含快照、child、结果核验、全部文件清单哈希和receipt首次发布；最后再次观测超界则失败改写并非0。正常leader退出仍检查原进程组；有残留则失败，最多共享2秒用于kill/reap，不重置这个窗口。成功要求所有20条固定行的顺序、结果、前后source记录和零科学/provider/Torch声明均吻合，不能只凭exit0。

所有case目录留存，不额外重复运行原22项数学或T1–T8。父级给完整普通文件生成 `artifact_inventory.json`，receipt再绑定该清单的bytes/SHA；完整文件图不会塞进短receipt。16MiB是最终准入的合计文件字节上限，预留2MiB给清单、128KiB给receipt，不是filesystem配额或逐次写入的硬实时保障。超cap、异常、源变化、import失败或时限失败都不能标通过；保留已有原件，不扩大预算重跑。

唯一首次命令的形状（未执行，最终由root批准和发起）：

`python -I -B run_priority_science_interface_bounded.py --source-root FROZEN_SOURCE_ROOT --out NEW_CREATE_ONLY_RUN_DIRECTORY`

外层调用还须核此runner原Git身份、保存其完整stdout/stderr和实际exitcode。若出现断线，先恢复原执行身份；不再开一个新目录冒充首跑。

## 首跑前的同次源码字节绑定修正

独立静审发现旧 fixture 在 source_snapshot 哈希后用 importlib.exec_module 再读 main，实际执行字节可能经过再次读取或缓存 pyc。此次只把 main 的加载改成：读取一份 raw，与已记录的 source_before 身份及固定 SOURCE_PINS 同时比较，再直接 compile 同一 raw 并 exec 到已创建的 module。支持模块原先的同次字节加载不变。新 fixture 为370行、21381 bytes；runner仅替换它的 Git pin，仍294行、16544 bytes。

20个固定case及其错误消息、统计字段、数学算法、容差、资源上限和新/旧科学协议均未改。纯文本反向替换已经精确恢复旧 fixture 和 runner；这不是 Python AST 或执行验收。最终源码仍未 AST/import/运行，原未执行候选保留为历史，不制造失败实验或重跑记录。
