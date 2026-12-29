# 固定四点 full20 Torch → HIA 源码交付

状态：SOURCE_ONLY，0 H / Torch import / numerical entry / model / solver / compiler / ordinary ref 写入。数学菜单来自已封 bac66564a7698f5323b3b5d7be20d6917bb009a4，Root已同意其固定范围；此完整实现仍等 Root 审阅。

## 内容与来源

36 件将部署的文件全列于 SOURCE_FREEZE.json。父28件部署源中的25件逐字不变；只修改 CONFIG.json、FIXED_MENU.json 和 source/qualify.py，新增5个 full20 Python模块及3个输入/来源文件。旧数值NodeOwner、TorchSession、autograd、native、runtime/IO和5个ELF均保持原字/原身份。

完整旧 before、16文件32hunk差分、231项源码/保存数据/AST/双向差分核验均在本包；另有149项父真实 RESULT 的保存数据接合，原结果1747610 B / 29580f92ee44d734f79e9bc9781a2a5f09c4fb01532af8e91716aceb9ef34fab。该提取不替代 Root 自己的实际接受记录。

四case各只有1个真实完整forward与1次grad请求。实际目标由q[5,4]、z[4]、alpha[4]构造4个single-atom late及完整8事件outer；原law/target/fee/clock/q不变。共20F/20B、112偏导，0控制优化/参数更新。两组各132比较、全部source JSON paths及唯一labels见 FIXED_MENU.json；alpha只与真实P160比较。root_records[0..3]=late0..3，[4]=outer。

## Root唯一的绑定和执行步骤

1. 核全部 member / SOURCE_FREEZE / SOURCE_DELTA；保留旧实际资格和本次SOURCE_ONLY的范围。
2. Root全文审阅后自行产生真实ROOT_ACCEPTANCE文本与review正文。模板中accepted=false、accepted_by/session/review/parent actual review均未填写；不得把模板当已接受输入。
3. 只在上述真实端口齐备后调用纯 `bind(files, root_acceptance_text, root_review_text)`，函数位于 BIND_REQUEST.py。files是本包filename→完整content字典。返回request只绑定，不派发任何过程。
4. 保持新root `/home/qian-qi/ndu-hia-torch-full20-282018-r344-v1` 和唯一key `ndu-hia-torch-full20-282018-r344-v1-qualify`。完整request先保存，再由Root唯一H派发。未明确终态只观察原job，不隐含重试。
5. 记录完整raw START/status/两流，lossless uint64；成功或失败都按 COLLECTION_PLAN.json 回收真正存在的原件。完整成功为10输出+36部署源+5bootstrap原件，共51件；早失败不伪造缺失的成功件。

## 资源与有限资格范围

实际qualified Python路径在 REQUEST_TEMPLATE.json，H600/CPU100/2GiB/nice15；work500/final550、收口45s；global native1024、200M结构账、guard1M、读512MiB/写16MiB。原每根64更新帽和原失败语义不改。I是真正原Newton更新数，成功原生总数必须为240+3I；cap不足即失败，不能按预计I跳门。

严格P160 membership与有限阈值比较分别保留。membership=false永不被finite_pass覆盖。既不声称Torch超越函数是严格P160包围，也不声称全原生NDU、完整Torch动态库closure或真实生成质量改善。无encoder、无生成器、无训练收益；本菜单验证固定目标的计算图与原数值接合。

## 可审请求预览

UNBOUND_REQUEST.json 是填入 accepted=false 模板后的完整结构预览，不能派发。Root用真实端口绑定后，stdin/request hash自然更新；其余source/root/key/caps固定。REQUEST_IDENTITY.json 给出当前预览和最大接受文本的严格字节上界。

## 仓库交付布局

`ORIGINAL_SOURCE_PACKAGE.json` 保存原 BUNDLE 的完整原文、bytes、SHA256 与原 Git blob；其中 `original.content` 原字恢复为 BUNDLE.json。旁边的可读 Python 文件逐字来自该包。完整36文件部署仍由包内 BIND_REQUEST / BOOTSTRAP 完成；原 SOURCE_FREEZE 的每件内容与身份不变。
