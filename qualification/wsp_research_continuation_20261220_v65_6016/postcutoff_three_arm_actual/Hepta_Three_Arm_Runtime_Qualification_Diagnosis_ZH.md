# 三臂运行资格失败：来源级诊断

原运行 FAILED；本诊断目标 import / 新科学调用均为 0。原 source、claim、RESULT、ENTRY 和缺失 OUTPUT_INDEX 不改写。

## 两层失败

第一层：三次 open 的目标均为 /usr/lib/python312.zip；它是冻结允许目录 /usr/lib/python3.12 的相邻文件，原 audit 正确按冻结规则拒绝。run 已完成全部调用计数校验、PROFILE_AFTER 保存和原输入读回，最后在 Runtime.finish 汇总 audit_denials 而失败。

第二层：worker 保存失败 RESULT 后，Evidence.finish 关闭并登记 EVENTS，再比较实际文件集合与 self.files。集合不同触发 unindexed_output，导致原 OUTPUT_INDEX 从未写出。原 ENTRY 的 ending_input_guard=true 只说明输入未变。

原 writer 未保存集合差。退出后留存 35 个 scientific 文件，均对应源中显式产物；没有 tmp 文件。不能根据退出后的树反推失败瞬间多出的路径、数量、内容或 SHA，更不能构造新文件填补旧缺口。

## 正常来源核对

三份源码由正常文件接口完整读取，逐字等于原安装/平台 manifest：

| 来源 | 字节 | SHA256 |
| --- | ---: | --- |
| CPython zipimport.py | 28,132 | 4ac94d92219c2e1c0d67ad3fff3753ec3a3756af62a36a2f696f02cd12d518f0 |
| torch/distributed/nn/jit/instantiator.py | 5,510 | 567d1314ee27ff0b3bd22e7c4d1157246469de25e7a3183d96debe167b193615 |
| torch/distributed/nn/api/remote_module.py | 31,286 | d51779fdbafb1ca1d99d002e6f32cf17bc1fef730a6251e3ef0278d8078bd112 |

zipimport 的 _read_directory 通过 _io.open_code 打开文件，OSError 转为 ZipImportError；invalidate_caches 也会捕获 ZipImportError。因此 audit 的 PermissionError 可沿某些导入路径转换为可处理错误，流程继续。原日志没有调用栈，不能断言三次 open 均由该函数触发。

Torch instantiator 顶层创建 TemporaryDirectory，把路径加入 sys.path，注册退出 cleanup。非 scriptable 模板写 _remote_module_non_scriptable.py 后，执行 invalidate_caches 和 import_module；remote_module 模块顶层直接触发该实例化。原父封套将 TMPDIR 指向 scientific/tmp，因此该依赖行为可产生原 writer 未显式登记的瞬态 Python 文件。

这是来源明确的具体机制，尚不是本次失落瞬态字节的完整归因。没有运行新 import 来重现它。正常只读接口后置读取 /usr/lib/python312.zip 返回 FileNotFoundError，只证明当前不存在；原 audit 在实际读取之前已拒绝，不能证明历史文件存在或内容被读。

## 后继修复的边界

后续应另冻正常导入/登记合同，而不是重训三臂：

- 明确核对 sys.path 中正常来源与存在性；对必要且已绑定路径做窄规则，不为整个父目录放开权限。
- 给任务内临时目录固定容量、件数与单件上限；发生不匹配时先保存集合差及有界失败原件，不能用删文件或忽略 tmp 追认旧运行。
- 若需新功能资格，仅覆盖修订的导入/登记与拒绝路径；不重新 build、Adam 或评分。
- 以已有模型作为新独立研究输入时，绑定原失败 RESULT、ENTRY、模型 SHA、完整归档与后置核验，不改变来源状态。

本稿没有实现或执行这些修复。完整 native 读取回执、已绑定源码、当前 FileNotFound 原件、collection 原件和后置核验已单独保全。

