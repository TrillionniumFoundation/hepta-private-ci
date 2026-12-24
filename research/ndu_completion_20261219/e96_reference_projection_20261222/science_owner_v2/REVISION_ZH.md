# Science owner v2：限定两个固定 Torch 虚拟别名
## 已确认的 v1 源级阻断
v1 未执行，原 14 文件及归档保留。固定 Torch 的 __init__.py 第 2758–2762 行将 _ops.ops 和 _classes.classes 注册到 sys.modules；两类的 __file__ 是 "_ops.py"/"_classes.py" 哨兵。v1 的普通 Path.resolve(strict=True) 会错误地把这两个别名当作 cwd 真实文件。本修订只闭合该确定接口问题，不表示新科学已通过。
## 最小代码变化
- gate 增加两个固定源字节 pin；父 runtime 前后各完整读两件。原十四字节 pin、703 stdlib/RNG、libc10 的实际 H+nlink1 合同不变。
- 对两个精确 alias 键核 type(module) 与真实 owner 中类对象相同，type module/name/qualname、实例 name、类和实例 sentinel 精确相等。
- sys.modules[alias]、torch 对应属性、真实 owner 对应属性必须是同一对象；真实 owner 模块是普通 ModuleType，源路径仍严格等于已固定实际路径。
- modules 返回显式虚拟身份记录；所有其它模块继续原 resolve(strict=True) 与来源门，没有一般相对路径豁免。
- bootstrap/child/owner 的 SOURCE 常量指向新 source 目录；child/owner 的 bootstrap SHA 随唯一来源路径变化同步更新。process/saved 原字节不变。
## 不变的科学与实际请求
原 1536 图、4608 新 reverse、992919552 forward MAC、33 输入双 pass、旧 64 逐行字值、W/hidden 绑定及所有算术上限不变；原 driver/core/60 例源不改，不重跑资格。
v1 未派发任何科学请求，因此本修订保留原科学 run_root、AUTH 路径和唯一 idempotency key；REQUESTS 只将入口源路径改为 science_owner_review_v2。Root 须用 v2 manifest/正常 branch 实际回读签发唯一 AUTH。源码写入 H 不能当作科学 H。
运行 runtime 显式读从 717 文件/526240725 B 每 pass 增至 719 文件/526309874 B；两 pass 增加 138298 B。父 2 GiB/5000 次读 cap、child 256 MiB/1000 次、H 1200 s/2 GiB/CPU100、最终 27 文件与 192 MiB 门均不变。
## 源码审阅与实际执行范围
本次只读实际两源及既有 Torch entry 完整字节，制作 AST 可解析的 source-only 修订和精确 diff；0 import/资格/模型/AD/LP。F1 的限定静审及 Root 发布/授权仍须完成。失败费用依 observed_work，不以完整计划 forward 常量替代失败实际账。
