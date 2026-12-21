# F46-02：按 URI 语法保留 Git diff 路径身份

## 交付与状态

固定9b849的两个目标已提供完整原件、静态后像和精确最小patch。生产原 Git 06a2cd022e9c71daad1e3d3973ac2fb538255a0f → afa302cd35a8811ae194b5a0f4e6c44781e6e4fb；测试原27af3ff32b9179a673fbf59151a09e5b84a04846 → 79883b31f87bbf6c80e38952522fc73f43033112。335项已执行检查只验证纯文本patch重建、原内容身份代码及100ms diff timeout原字不变。Rust、fmt、测试、Git apply、H与refs执行均为零；实际门由ROOT运行。

## 原问题与消费证据

TurnDiffTracker的输入是已提交且exact的AppliedPatchDelta，按环境和PathUri维护文本版本，再输出给用户的unified diff。它不是模型数值权重的训练delta，也不校验NDU最优性。原render_diff 323–325对包含环境前缀的整个显示字符串替换反斜线，这混淆了Windows目录分隔符、POSIX合法文件名字符和环境标识。

PathUri a4731dfcc7a0ca9f0d93cb018df862039460b306 的225–255以URI自身语法推断路径约定，350–389说明relative_path_from按该约定返回分隔符，与执行主机无关。POSIX `notes\draft.txt` 与 `notes/draft.txt` 是不同组件结构，不能使用执行主机cfg判断，也不能全字符串统一替换。Windows驱动器或UNC URI仍需要Git斜线拼写。

## 最小行为改动

在display_path中先取得原相对/回退目标文本；只有URI推断为Windows才转换该目标部分的分隔符；随后按原规则加入环境标识。render_diff不再做全字符串替换。原private helper的Windows断言从原生反斜线改为Git斜线，是把原有render阶段转换提前到正确作用域；实际Windows差分头的路径语义保持。

Git header需同时表达字面反斜线。新增私有quote_git_path对完整a/或b/标签进行C式引用：反斜线、双引号和ASCII控制字符转义，空白触发引号，普通Unicode保持其原UTF-8字符。diff --git和---/+++共用同一已引用标签；/dev/null仍按原创建/删除语义输出。只修条件替换而继续裸写字面反斜线，会遗漏这一表示层合同。

Git官方文档说明补丁头与core.quotePath的引用规则；本实现还给普通空格加引号，以兼容仓内token解析器。原git-utils/apply.rs 199–322已经支持引号及C式解码，apply/revert的正常消费者是该crate公开的apply_git_patch（42–125、325以后），不是新编写的替代执行器。参考 https://git-scm.com/docs/git-diff#_generating_patch_text_with_p 和 https://git-scm.com/docs/git-config#Documentation/git-config.txt-corequotePath 。

## 正常回归源码

新增3个测试函数、7个有限场景：四个POSIX显示/完整header/既有路径解析场景（相对字面反斜线、目录分隔符、普通内部空格、无显示根的绝对回退）；两个Windows场景（drive/UNC，同时保留opaque环境前缀）；一个Unix真实正常文件往返场景。最后一个使用已有apply_verified_patch生成两个合法普通文件的delta，调用真实TurnDiffTracker，再让既有apply_git_patch在新临时仓应用并撤回，逐件检查内容与文件名。这是候选的正常产品功能回归，未执行原实现错误复现、网络流程或权限变更。

原所有测试保留，包括同内容pure rename不显示diff、缓存、连续更新和large_rewrite原2秒预算。新增Unix fixture只有Unix才会生成合法字面反斜线组件；两个纯URI函数在所有主机验证跨平台语法，未声称已经在Windows实际运行。

## 边界与兼容性

不改变PathUri的原推断启发式，例如drive形状的首段仍按其既有规则识别Windows；没有新增环境权威声明。对于无display root、opaque或非UTF-8 URI，保留原回退策略，不宣称这些绝对/opaque标签可直接应用于任意仓。既有git-utils解码之后的trim等更广filename边界也不由本包全面解决；本包明确验证的是给定的普通组件与相应header身份。

生产只39新增/6删除行，测试163新增/1替换行，总209条增删。公共API、权限、patch exactness、内容版本/cache、纯rename合同、原timeout及内容身份计算代码均保持。无依赖或BUILD数据变化；原core BUILD与根defs的内部.rs编译路径涵盖原测试文件。ROOT应核当前工作树两个preimage，运行原just门并保存真实fmt/fix后像。F44工作树没有编辑，正式全仓覆盖计数未递增。
