# Shared-latent joint law参考候选 v1

本目录是SOURCE_ONLY交付。主证明见THEORY_ZH.md；真实HCSN接口、来源、完整fixture和17090项静态计数见IMPLEMENTATION_CONTRACT_ZH.md；raw logit整段接合见CURVE_BRIDGE_ZH.md。

10个raw head scalar可组成K=2 gate与2个二元decoder分支，定义4原子joint law。link明确为positive-square normalization。既有native前向不改；没有运行或训练这个新模型。

| 文件 | 职责 |
|---|---|
| jet.py | 精确完整parameter 2-jet |
| law.py | joint/posterior/score/log-Hessian/full covariance |
| ndu.py | 正radical符号NDU，无数值sqrt |
| fixtures.py | 预冻结完整encoder/policy/cost参考图 |
| qualify.py、negatives.py | 完整恒等式与16负对照 |
| bounds.py | whole-curve条件算法；当前有限菜单不调用 |
| support.py、run.py | create-only、资源/身份、完整输出 |
| VERIFY_SAVED.py | 不import候选的saved-data算术审计源码 |

MENU先于核代码封immutable并全文回读。SOURCE_PINS在源码完成后生成；正常执行仍需Root接外部包身份、输入、运行与collect，自述manifest不证明执行真实性。

全文审阅并核pins后，经正常资源流程执行：

~~~sh
python3 -B run.py --output /absolute/new_output_directory
~~~

输出目录不存在且在source目录之外。建议120s、CPU100%、1GiB，服从实际profile，不抬gate。失败及部分产物保留，8文件全部collect。

真实产物齐备后可执行已交付的saved-only审计：

~~~sh
python3 -B VERIFY_SAVED.py --input /absolute/saved_artifacts --source-pins /absolute/source/SOURCE_PINS.json --source-pins-sha256 EXTERNAL_PIN_FROM_HANDOFF --output /absolute/new_audit_directory
~~~

guard拒绝、derivative-cut原图执行、正常provider来源等仍有receipt-only子主张。审计不重新执行fixture/native或训练。

作者只做文本/AST/包身份检查。AUTHORING_AST_FAILURE.json保留一次append残留加号的AST错误与完整原文；修复仅删字面加号，不改公式/菜单。这不是科学运行失败，也未被抹掉。

当前实际联合模型结果为0。有限代数通过不能扩大成真实多模态decoder、当前新law的critic资格、全局最优portfolio或全部研究blocker关闭。包中没有真实样本或private control原件。
