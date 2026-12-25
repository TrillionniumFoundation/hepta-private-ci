# shared-anonymous V2：有限短读修订与资格

父资格原 H1a2a5709faa-d253-16e2c 已实际1、58B stdout/0stderr、双EOF且完整持久确认。前27例30检查true，第28真实Reference在read_maps的shared_anon_complete_maps_bound失败。
父SOURCE/RESULT/MANIFEST原字节保留。原错误表达式把一次合法短读后的非EOF当失败；没有保存该次read长度，不回填旧读长或旧maps归类结果。

## 唯一生产修订

shared_anonymous.read_maps在同一个fd上循环到os.read真正返回b""。每次request≤65536B、累计数据仍≤8MiB；最多4096次read（含EOF），每次前后检查同一个原deadline。
真实超限或4096次后仍未观察到EOF均失败，不返回截断数据。只有完整EOF后才执行原换行、UTF8、行数≤65536、数字/排序解析门。
finally对已成功打开fd恰一次close；close失败单独拒绝。读取已有首错时把close错误作为note附加，不覆盖首错。
shape/validate/Reference/observe_many及原Linux/device/inode/map_files/权限/区域分类门全部原AST；loaded_closure.py逐字等V1。
有界循环不是原子快照；多次读取期间maps仍可变化，原后继字段稳定性门继续存在。4096-read是另一个明确失败上界，不保证所有低于8MiB的任意短读流都会被接受。

## 资格固定计划

原24pure+3整合+1真实pair全部保留，另8个IO边界例，每例3 named checks；新总36cases/62checks。
IO八例：合法短读到EOF、恰8MiB+EOF、8MiB+1真实超限、空EOF、4096读上界、读与close同时失败、EOF后close单独失败、read返回后deadline超限。
这些IO例仅替换候选模块的os/clock引用，不修改实际stdlib os；调用真正的production read_maps，finally恢复两引用，并逐例核同一fd/精确read次数/close/原异常与恢复。
八例预定mock-read调用5/129/129/1/4096/1/2/1，共4364；0真实文件描述符由mock创建。恰上限fixture是真正8MiB有效单行，不能把缩小上限的桩写成原8MiB门资格。
真实pair仍恰2次owned mmap，2MiB+4KiB=2101248B，保存三raw/metadata并关闭；不新增云/模型/网络，不把标准库初始化称零native。

## 执行与保存

仍CPython3.14.4、-I -S -B -X新空cache，149runtime+3source在首次候选import前和末尾逐字核；freeze本身首末核。
H60s/256MiB/CPU100，内部45s；输出每件≤8MiB、总≤32MiB不变。read buffer与解析内存有界，但不把8MiB数据cap等同进程RSS。
新独立root/key/output；先由根审阅发布完整freeze与source，再唯一派发。当前仅SOURCE ONLY/AST/字节绑定，36/62不是已执行结果。
保持完整失败、partial、实际H/双EOF；incomplete不得改称通过或自动重跑V1/V2。通过本地pair也不等于Colab的旧5行或完整checkpoint来源通过。
完整生产profile等待本V2审阅/发布；仍54roles/46capsule，原30inputs/资源/qiqian既定账户不变，不启动audio。
