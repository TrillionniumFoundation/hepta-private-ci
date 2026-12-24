# E96 science owner v2：F1 最小差异独立复核

## 结论

F1 在所审 v2 源码中已闭合：只有 torch.classes 与 torch.ops 两个已固定虚拟别名改走真实 owner/type/name/sentinel/三方对象身份检查，其余模块继续原 strict resolve/path 门。未发现本次差分引入的确定 blocker。此结论是源码级接口修复，不是 Torch 导入、科学、数值或 H 终态通过。

完整读取 v2 的 17 件、102138 B，首末完整 text/bytes/SHA 相等；独立从收到的全文重算 UTF-8 bytes/SHA，并与 SOURCE_MANIFEST 所列各件一致。MF 为 2033 B / 227a329d7da54226cad19b57bf92ee7b7cc6f02c122454010449219258f9f485。本轮未改 v1/v2，0 import、AST、资格、模型/AD、rank/LP、HIA/Native 或 Git。

## 两个真实别名的闭合依据

TORCH_VIRTUAL_SOURCES 只列 classes/_Classes 和 ops/_Ops。virtual_modules() 从各精确 sys.modules 键取 alias 与 owner，要求 Torch 和 owner 为普通 ModuleType、owner 的 __name__ 精确；类型对象必须是 owner 中真实类对象，type/module/name/qualname 全部匹配；模块 __name__、类 __file__ 和实例 __file__ 都必须等于固定值。

同一 alias 必须同时是 sys.modules 对象、vars(torch)[attr] 和 vars(owner)[attr]。这只证明所声明的三个进程内引用相同，没有伪造磁盘文件。真实 owner 的 __file__ 仍 strict resolve，结果严格等于固定 SITE/torch/_classes.py 或 _ops.py。

父 runtime 检查前后完整读取这两件，使用原 Book 的 canonical、O_NOFOLLOW、普通文件、nlink=1、稳定 fstat、完整长度/SHA/关闭门：
- _classes.py：1786 B / 0db3dc302e28fd085065ea2883ce33fa4af406b9fd1439f2a431f053e9a764b9。
- _ops.py：67363 B / 55e4d9a86949d4960649283a43d2a09e20340f7d5fd8e83621646be5806cd72a。

这些新常量与前次独审实际读取的两源及固定 Torch entry（130530 B / bd4a10ff16357ed78f45aaf4b46ce5b771fdc0e8549402206e324d0eb792c672）一致。实际定义是 _Classes/_Ops 普通 ModuleType 子类，相应 sentinel 和 __name__ 与新门相符；Torch entry 将这两个 owner 对象登记到对应 sys.modules 键。新 virtual 分支仅在 science=True 开启；父仍不能导入 NumPy/Torch/model。

普通路径循环只跳过已经完成上述严格检查的两个精确 key；其余 relative/missing/unowned __file__ 不豁免。owner 模块本身与 Torch entry 仍进入普通来源循环。child 的 modules_before/modules_after 位置未改，原 driver 前后都继续检查。

## 精确差异与不变项

独立按 unified patch 的原行、hunk 长度和上下文逐字反构四个改动 Python，全部等于实际 v2 全文：
- gate：+40/-3；source 根改 v2，新增两源常量、runtime 的两件完整读、限定别名检查与两个精确循环分支。
- bootstrap：+1/-1，仅 source 根改 v2。
- child / owner：各 +2/-2，仅 source 根与 bootstrap SHA 更新。bootstrap 仍 2416 B，新 SHA85afbe7dd1f8938f7ef51e795a5b38c74e935aae1e31105b48851576923d84a0 与实际文件相等。
- process / saved 全字节不变；AUTHORIZATION_TEMPLATE 全字节不变。没有额外 helper、runner 或资格。
- SOURCE_CLOSURE 只添加两 alias-owner 源身份与限定范围；既有四 bundle、七 legacy、实际资格与 libc10 修订字段未改。
- REQUESTS 仅入口路径由 science_owner_review_v1 改为 science_owner_review_v2；原尚未执行的 run_root、AUTH 路径、唯一 key 与所有资源字段不变。Root 仍需填 v2 MF 与正常 ref 的真实发布准入，不能消费 v1 源身份。
- runtime 每 pass 从 717 件/526240725 B 改为 719 件/526309874 B；增加69149 B，每次两件；两 pass 共1052619748 B，较 v1 多138298 B。父2GiB/5000次、child256MiB/1000次 cap 不变。
- 1536图、23040 Dense、4608新reverse API、992919552 forward MAC、33输入双pass、旧64逐字比较、所有算术上限、source恢复和原18科学/最终27文件集合均不变。
- 科学1100s、child绝对1160s、父1190s、H1200s/2GiB/CPU100；最终192MiB/64file/16dir及最终两层post-flush门都原字节保留。

## 执行与证据范围

原 v1 保持 SOURCE ONLY 缺陷历史，不改写为实际 H 失败。本次没有新增资格层，也没有运行别名函数、导入 Torch 或执行 driver。Root 可据此完成正常源码发布/实际回读/授权，并唯一派发既定科学请求。真实恢复 H、新 nlink1 与完整原字节必须在准入时实际满足；旧 nlink3 历史仍保留。失败费用继续以 observed_work/原 driver 账为实际，完整计划常量不充当已发生成本。
