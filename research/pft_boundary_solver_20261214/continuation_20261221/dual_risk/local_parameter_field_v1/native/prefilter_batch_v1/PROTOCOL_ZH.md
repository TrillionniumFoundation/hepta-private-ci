# gate33 事前固定合成协议

只推进每个query一次真实HIA调用检查1..33中心。PLAN_ZH.md给出后端和数据合同。原prefilter_v1来源80e435e7df427e2bb7b6c55831568fcdcd988deb4645125f0dc4907b2ffeff13及负结果保留；field.py/FIELD/actual不改。无模型、真实33/304面板、语料或新质量样本读取。源与协议先绑定SOURCE_MANIFEST。

## 编译与整数资格

qualify_batch.py核对原独占Hepta checkout的commit5d680b82367d77337b17fabf0f61dec6d2edb057及byte ABI源码SHA，编译gate33.hepta，显式8712B借用区间。使用原direct-machine接口与ld，保存原build receipt、ELF和公共QUALIFICATION。linker限30秒，外层H限90秒；不更新安装入口或原gate128。

stdlib任意精度oracle按记录顺序检查阈值和D<T，覆盖1/2/33中心极值/tie、全部33位置×4坐标×2符号×等阈值/加一、高3字节和超CAP阈值、256组seed20261221随机数据、早期不确定后的未读非法记录。0必须表示全记录合法且全部门外；1可能尚未读后记录，但必回退。另直接检查12项ABI/长度/count边界及只读canary。高word错误不能解释为0。

## F32接入与固定三方比较

run_batch_checks.py使用原ROG venv：Python3.12.3、NumPy2.3.5、SciPy1.17.0；OMP/OPENBLAS/MKL和回读线程均1。先绑定QUALIFICATION完整SHA、同一源清单与新ELF身份；原gate128按既有SHA加载。复用未改v1的字段、输入、舍入、量化、保守阈值、缓存失效及F64回退。新子类仅合并每行调用载荷，metadata仍保存所有原数学阈值，内部dispatch第三参数为count。禁止并发写字段或修改私有缓存。

功能比较原F64、单对、批量三方：1/2/33中心×1/8/64行的全外部、首末中心内部、F32半径相邻点、损坏最后阈值/长度/count、native错误、字段变化、NaN/F64/越界、最大/subnormal范围、64个固定径向/随机比较。只在全部通过后计时。

基准与v1相同：seed20261221，33个unit-axis中心，半径平方0.125，系数2，16行常数5保护向量，64列随机F32 logits。批次1/8/64；模式全部门外和首单元需F64。每方一次预热，3轮每轮10次，三方顺序逐轮循环。记录3样本中位数和真实FFI计数；不使用旧进程时钟作分母，输入SHA可对照v1。

总成本含身份/输入检查、量化、所有打包与native调用、所需F64回退。新记录块构造另列prepare；每次ctypes缓冲区创建仍计入总时间。该比较定位批量化整体效果，不是纯FFI指令因果分解，不作统计显著性、真实词表/模型或训练提速承诺。若仍慢，保留负结果，不挑批次或调规则。

第二阶段内部总限60秒，外层H限90秒。新建输出目录，保存JSON、failure、原日志和request/job身份；未知执行不自动重跑。ELF仅私存ROG不入Git；公开源、哈希、oracle/功能/成本与限制。旧源和原子字段保持不变，不部署冻结实际模型，不增加未来质量样本。
