# 身份分配回溯：正常验证与已推送修复

递归分配角色时，某一层候选未成功加入 principal 或签名身份集合，原回溯仍可能移除祖先层拥有的元素。修复让每层只撤销自己实际插入的元素，保留完整搜索与失败后的合法回溯。

## 实际完成

- 固定基线：`0b827fdb5ea2a6873b87e044af68d26e912bcf76`，树 `652b357396b68d1964d8dcfe3c8bd61d492903d8`。
- 正常 `just test`：142 通过、1 跳过；两项新增回归均通过。
- 顺序执行 scoped `just fix`、`just fmt`，均正常结束。
- 最终三份源码与受测版本逐字一致；FIX/FMT 后未重跑本地测试。
- 已推送 [PR #8882](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8882)，提交 `5e02e1ff8cec1d2e57f3488574f2fcf697fbc4d6`；尚未合并。
- Git 实际差异为 3 文件、212 行，并已完整回读。

两项回归通过真实签名、SQLite 写入与证据链验证路径，分别覆盖重复 principal 的祖先集合保护，以及签名身份冲突后的合法替代分支。此次工作使用既有密码库验证功能正确性。

## 记录与范围

`SOURCE_ONLY_ORIGINAL.json` 保留最初交付原字节；其中 UNRUN 状态描述交付时点。`ACTUAL_QUALIFICATION.json` 记录随后实际执行及源码身份，不覆盖原记录。

完整原始运行记录、全部日志和私有启动元数据已保存到 Library 的 `Hepta_NDU_R361_Qualification_Actual_282018.private.json`。此处公开文件是字段白名单投影，不能称为原始完整运行包。

正常测试的 `--success-output final` 会在唯一 Summary 后再次显示 PASS 标头；实际执行为 142 项，不将重复显示计作额外测试。日志原件与这次计数修正均保留。

这项修复闭合了该递归状态所有权缺陷及其正常验证，未声称全仓测试通过、PR 已合并或多模态 NDU 效果提升。
