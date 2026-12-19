# Route A 实际 CI 后处理差分：互补静态语义审阅
结论：本范围无静态阻断。最终总 patch 含三处测试 clone→move，不能把整个最终差分称为纯格式；postprocessed_content_tested=false 仍须保留。
固定源 fb486b6ae05b0fca18f63914ab0960d9a5977bbf；原作业 50461949445。本审只读 Git 原件和纯文本，不执行候选、formatter、AST、H 或 ref。
完整 ZIP、1,856 成员、CRC/manifest、282 源针、命令及全部 JUnit 的独立收件由 runtime_compute_v2 承担；本审未重做，亦不以其口头计数冒称本人验收。

## 原件
after_fix c484fe0d83f5f820f1357be57c9d2337770a39b2：2,069 B / 31 行，SHA256 781220768107a0d7af31215edb6a2034476ef3a17318f5667ff45fccc7da39c0。
after_fmt（相对原 source 的累计 patch）872546f47e528819a72bc134042792235999eb0a：60,941 B / 1,454 行，SHA256 8e5528c24a98d7d91ee30aaa950a0bb9e8893748b7b5b6b148cd39947814bb99。
两完整原文逐字读取并独算 bytes/SHA/Git 相同。完整变更范围为五个 Neuron 文件、32 hunks；无文件模式或路径变化。核对记录 e80ce5f6b0faa75a940dae8d5caaf5df7bcca249。

## fix 的实际三处变化
唯一文件 f32_word_cell_tests.rs；两处在各自函数最后一次需要 state 时，将 state.clone() 改为移动 state；另一处在重复 candidate 拒绝断言中，将最后一次 profile.stem.clone() 改为移动 profile.stem。
独立正常 fixed-ref 取回原测试 d9f46f38dccd78bffe7b373dfddd95df846bba09，并读取两个完整受影响测试函数；三个精确文本替换重建后的 Git 为实际 patch 声明的 4441ab418c233b4503d36daa25713eaa7f83d05d。
F32WordCellStateV1 原 f7ce561a45552df8f075f8ecb0a55ed13b734f96 的实际字段是 u64 和三个 Option<Vec<u8>>，derive Clone；F32WordStemProfileV1 原 d17d1b8b9fd56cafa92a47bb0c7244530103f4ed 为明确 projector/digest 的派生 Clone。
受影响各处后续没有再使用被移动的原变量；原 bind 返回独立持有的输入，不留下对该 state 的引用。对结果、拒绝条件、恢复请求、dispatch/read 次数和 clock 断言未作删减。
这是测试源的所有权/分配行为简化，可能改变 clone 分配或释放时点；该测试没有观测这些成本，因此不能将其描述为字节级等价或纯 whitespace 改动。

## fmt 的实际范围
f32_word_cell_tests.rs：除上述三处累计 fix 外，仅 import 拆分、换行缩进、合法末尾逗号；全部五个必要测试与断言仍在。
lib.rs：只对原五项 pub use 调整位置，导出名称和指向不变。
route_a_cell.rs：完整九 hunks 只有布局/末尾逗号；enter→Ready→admit/control→decide→commit 的调用顺序、时钟调用位置、request 全等、scalar/native 分支、原 Result 保存与 recovery 门逐项保留。
route_a_cell_tests.rs：import 拆分和排版；77 值状态、head 值、真实 journal 重开、replay、过期 admission、OwnerAfterControl 双结果、缺 queue 不重派断言及各数字/字符串未改变。
sparse.rs：只有 append_route_a_state 的参数、五向量列表和链式条件换行；digest、宽度、范围、activity、eligibility L1 校验的运算符/界值/向量顺序保留。
因此 after_fmt 相对已产生的 after_fix 后像，在本次完整文本审阅范围中没有发现额外逻辑改动。这里没有使用 AST、编译器或重新执行来证明全语义等价。

## 应用与测试边界
最终五后像为 caf4aefdb37a3e5ae97985f5b08c982b67c679b6 / 1d20bb3d86f09d67164b92cec7c121a48b303ab0 / cfe20ae581f7eef1533b01986d00d49fd986af82 / d3bf5a1cff001e15f04aea1e7d458d392e2031fe / 54a07ea7431e20f4d0cc0e573b434d04a375fdd0，顺序对应上述五文件；本审身份来自完整 patch index，全部后像原字与 hunk 重建由 runtime 的完整收件另核。
不能把原 source 的 320 成功测试直接改称这五后像已测；原失败历史也不因此被改写。若 ROOT 应用，须先在当时真实 head 对每个前像作精确检查，再单独提交实际收回字节。
