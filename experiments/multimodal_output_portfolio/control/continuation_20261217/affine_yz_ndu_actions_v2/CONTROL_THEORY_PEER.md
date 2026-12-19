# 第二次 affine whole-NDU 门：独立窄审

结论：本审阅范围内未见阻止 ROOT 按正常 push 工作流派发的静态问题。候选源码、门限、保护函数均未修改；这不是新 source 的执行通过结论。

## 固定对象

- 准备包7243e54bec50d9b908a104a5ea6155f75cce5446。
- 产品source0a263443d951ba28eb2f989f0dc9767625af5423，tree83d6357c137b7c63753484de8c49229f63d07ef3，直接父65765581b3effd8d5ede08dc45baf936ab9f8e6a。
- FORMAT_BASE / HISTORY_BASE85399b21ad734277bd969a55d9e6491fc4c35b84；正常原Git提交及compare独立重取，ahead7、behind0、188路径，merge-base就是该base。
- helper cdcf495e621c9fd7f9cd064a4c8cae42f84c1051（423行）；workflow28bf1d242fc393406f8fbe0f8eafbbf5661f0297（114行）；RUN c8824a7dedd85065b69b27c0ed8870f5b92dbf68。
- 协议cd4c36bfa43c52d85cd3d6ebc93a08ddb5f9a07f（56行）；差分1681a5230a74469fa32691d28202f57612e2a826；来源c3a3abfbd8c946778ab1f6db5e754eeadc11b5a9；资源785d817a94d5e7c8d77c820ff7b7f20ff5099c4b。

## 完成的独立核对

1. 完整读本版helper/workflow/协议/资源及全部替换，正常取旧ed5f09/c26a7a/f00706原字。15个helper替换、8组workflow替换、13个RUN字段均正反重放，结果与前后像逐字相同。
2. 16辅助函数完整字节保持，含protected_lines、snapshot、run、cleanup、JUnit复制/解析；不是以摘要替代源码审阅。
3. 正常读取固定source的3生产＋5归档，8条完整原字均匹配blob/SHA256/size。两生产格式后像另沿既有全文独审1206dd235031e6d34677c2577b206deac19b3b14；本轮未重复原ZIP或176测试。
4. 重算来源账11棵Git tree/456条entry，核父链接与全部74条pin的mode/size/blob；总1,102,362B。旧RUN仅2份格式后像变化、72针相同，没有冒领74源逐行重审。
5. fresh compare188路径与RUN全等；8Rust恰3live＋5archive且不交。每次snapshot仍拒任一归档存在或为symlink；归档身份不赋写权限。真实formatter只取物化文件，fix许可仍限3live。
6. whole codex-hepta-ndu不筛选，37必需键原字不变，定义来源均有当前pin，实际后像11个affine叶独立重计各1。旧26身份/正文继承既有审阅，不新增CLI构建或省略旧必需叶。
7. test1200→fix600→fmt120，命令共享2040s，清理2s/final90s；45/36min、fetch-depth64、单构建/测试线程、160路径/8MiB单件/64MiB快照不增。6,614,172B只为源＋五份不变快照基数，不是artifact上限。
8. 产品checkout与工程event分开；新RUN路径触发原研究分支push，action commit/工具/read-only contents/always结果/独立v2 artifact/overwrite=false均保持。实际event与结果未知。

## 失败和覆盖边界

旧run50501371957为176测试/37叶通过但gate=false：formatter改变同一DENY_ALL断言的物理行形状。两实际格式后像成为新source；本门没有删断言、规范化保护行或追溯改旧失败，新后像须本次whole测试和原保护门验收。
测试后源/工作树必须不变；fix/fmt仅3live且保护行不变。清理未知阻止后续命令，finally保失败原件。JUnit8MiB是成功解析门，失败完整保留不承诺硬8MiB。
postprocessed_content_tested=false保留；如再产生新patch须另审，不能以测试前通过覆盖新后像。新case总数、资源、exit/gate未预填。

数据记录e760f13c97bff364d8392449eb4fdb3669504d44：275条记录，254个成立检查、21个已解释并纠正的自有reader负记录、0未解决问题。负项是函数尾LF口径和fetch_commit归一接口缺tree/parent；另保SHA1输入类型中止。均未执行候选，已由准确字节边界及正常raw Git commit闭合。

全程正常Git/纯文本JSONhash/Git blob保存；无候选AST/import、Rust/测试、H、科学或ref写。不扩为全仓/仓外caller/一般NDU或owner验证。
