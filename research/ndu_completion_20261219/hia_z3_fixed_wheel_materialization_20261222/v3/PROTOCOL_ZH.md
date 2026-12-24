# Z3 4.15.4.0 离线物化修订 v3（SOURCE ONLY）
## 精确改动
保留 v1 原 ZIP51/44 误拒和 v2 原 no_automatic_dependency 误拒。v3只将“Requires-Dist必须完全不存在”改为精确完整声明 `importlib-resources ; python_version < "3.9"`，并绑定实际固定 Python3.14.4：python_version 为整数版本对(3,14)，严格不小于(3,9)，故唯一marker=false。未知/重复/额外声明、其他Python版本仍拒绝；不实现通用resolver、不安装该依赖。
同一已核完整官方wheel29268352B/SHA7e103a6f203f505b8b8b8e5c931cc407c95b61556512d4921c1ddc0b3f41b08e仍位于原v1/run_v1，始终只读；复用原官方release/receipt，两次原GET保持真实历史，新GET=0/HTTPbody=0。审计钩子仍拒绝网络和子进程。
## 来源与完整性
原44文件EXPECTED_MEMBERS逐字不变；全部51条=44regular+7固定空目录、精确目录name/type/mode/CRC/compression/flags、wholewheel首末SHA、每文件SHA和完整RECORD、no-link/canonical/权限/有界读取/最终完整目录与文件回读门不变。
本次只读取得原v2已写METADATA602B/f71f14…、WHEEL144B/c8eac809…、RECORD3463B/b1146230…和top_level3B/5e1b3b…。逐原文核Name/Version、两个Tag、top_level；44条RECORD的43个SHA与size加self空字段已用独立字节表示比较核同未变catalog。这是保存metadata复核，不是v3执行或实际Z3加载通过。
PARENT_INPUTS固定7原件：原v1 wheel/release/receipt/failure/freeze与新增v2 failure/freeze，首末完整SHA。v1首次源码不改；v2 RESULT5810B/0fd37ec6…固定保存passed=false/首错no_automatic_dependency/source与parent首末相等，不能改成v2通过。
## 请求与预算
新source根为/home/qian-qi/.cache/ndu-hia-z3-fixed-wheel-materialization-282018167c22-v3，新输出run_v1必须不存在。只将已发布协议的同一物化工作在独立v3请求执行；180s工作/200s最终/H210s、512MiB内存、CPU100%、512MiB起始空闲、128MiB输出不变。所有失败和partial保留；最终H非0不得依赖较早RESULT采纳。
无wheel代码/导入Z3/solver/probe/Native/HIA/31回归。文件0600/目录0700，不安装.data/data/bin/z3到PATH或系统；官方归档无独立LICENSE文件，原44成员与所有元数据完整保留，不捏造新LICENSE。
Root审阅发布后唯一执行REQUEST.json；作者没有执行候选或新增资格层。成功只说明完整固定site物化；Root随后仍需真实runtime_probe及独立12+4，不能继承旧x230或以31mock代替Native。
