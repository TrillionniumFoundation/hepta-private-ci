# Affine v2：实际模型父快照来源修订
## 已完成与保留
新根：/home/qian-qi/.cache/ndu-hia-encoder0-affine-source-282018167c22-v2。18件冻结输入 + 固定请求及交付材料均 create-only；本次没有 H/AST/Core/Native/SMT/reference/模型/资格执行。
v1原 H 1a2a864eab2-d253-1d1b6 实际exit1，0build、0case；RESULT 1319 B / d017ff183f68d30431a5117e5e8ff8675a1ecb27fea04e2dd06eca94347b6549 保持。原失败是来源字段误用，不是数值拒绝。
历史 MODEL_INPUTS.json 29901 B / 87db7e30fa3b714e3d5653d56fb8ed04b55cde0accd790b75345044308cca5d4 的21行布局与原绑定完全相等；full_flat_parent_sha256=null 仍保留，不向历史文档回填实际SHA。
## 最小修改
唯一运行模块变化为 source/qualification_io.py：新增 model_origin 并接入 inputs。原整119864 B SHA及每个role切片SHA门不改；历史layout门改为明确接受其固定null，并要求另5份实际HIA96证据完整对应。
这5件是实际 outer RESULT、完整 OUTPUT_MANIFEST、transaction/RESULT、MODEL_MAPPING、INITIAL_HEAD；总135545 B/遍，两遍271090 B。它们通过原 Bytes 读账与最终recheck，不重新执行HIA96、不重复全564原件。
来源门核 child0、双EOF、真实wait/ECHILD/group不存在、首错/清理为空、13检查、旧source/runtime不变；manifest必须绑定actual child/mapping/head和119864 B父artifact；初始ready head、checkpoint pin、全部21role identity相互相等。
没有扩大lowering_refinement范围、改变原有限算术/helpers/cases/入参、添加新owner或资格层；原28case与全部预算不变。
## 直接执行准备
SOURCE_FREEZE.json：2911 B / 49917ec363e2084eb3483924c63582e7a34c9bdd03fa0b8fa0eddc9bada1302d，schema沿用原入口。
QUALIFICATION_REQUEST.template.json：新唯一key ndu-hia-encoder0-affine-qualification-282018167c22-v2，H1020s/1GiB/CPU100，work900/final1000，最终512files/64MiB，局部读128MiB/写8MiB。
Root可将原 /home/qian-qi/.cache/ndu-hia-encoder0-affine-source-282018167c22-v1/RUNTIME_SELECTION.json 的830 B原字节create-only复制到新根；SHA9e62045268c43542ad56aad938d147798fbbcc36b7b6ab314d87aae50c034390。两槽填实际 /usr/bin/python3.14 和该SHA；本次尚未创建该实际selection或派发。
该已读selection明确使用 /home/qian-qi/.cache/ndu-hia-fixed-compiler-d3-checkout-282018167c22-v1/checkout；固定d3e2c901，不换17a，不重取依赖。Root已有exact d3 H0；v1的依赖计划原字节仅保留历史规划含义，当前以实际selection和原runtime门为准。
源码修订/封存不代表新数值PASS；原库旧165810未继承，机器refinement与外部buffer证明仍未闭合。
## 发布
REVISION_02.patch仅修改5个已存在相对文件，共131新增/删除行；新增交付文件分组见PUBLICATION_GROUPS.json。SOURCE_REUSE_MAP列18输入与原v1的完整SHA对应；15输入逐字不变，Root可复用已发表Git路径，不复制整棵源码。
原v1 SOURCE_MANIFEST/SOURCE_FREEZE、三个被修订原件、实际selection与历史MODEL_INPUTS均已再次完整只读核同。完整字节回读记录只证明本修订保存正确，不充当资格。
