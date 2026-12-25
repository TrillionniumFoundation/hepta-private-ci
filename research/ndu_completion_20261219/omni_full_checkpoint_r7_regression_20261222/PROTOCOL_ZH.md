# R7 V2：保存计划和官方所属元数据的16例有限回归

源码阶段只做AST和字节身份检查，不import候选、解包运行fixture或执行回归。具体冻结源码发布并核对后，唯一离线CPU子进程运行下面16例；预期5接受、11按指定原因拒绝。任一不符、超时、IO错误或输入变化整体失败，保存并停止，不改阈值重跑。

## 固定输入与范围

直接读取R6原DEPENDENCY_REQUIREMENTS_PLAN.json，359176字节/SHA256 `3eb71d0ee269601508fc9e9435531c8376aaf758afeabcae28675d2b1f6e23ea`，不探测原provider。它含88分发、77上下文、1219要求、26根，以及setuptools的两项实际错误。原error type/message按保存值重放，非选中FunASR的七个缺失元数据观察仍保留；不能把这些未提升的项目级要求改称官方optional。

只解包已固定的packaging26.4官方wheel（140049字节/81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2）与setuptools77.0.3官方wheel（1255678字节/67122e78221da5cf550ddd04cf8742c8fe12094483749a792d56cd669d6cf58c），无pip安装、网络或provider查询。77.0.3只作组件fixture，不是实际provider版本断言；科学WHEELS仍为原十包且不含setuptools。仅导入packaging解析器和被测纯元数据模块，不导入setuptools、pkg_resources、_distutils_hack、Torch、RapidFuzz或NumPy。audit额外锁存禁止的import/network/process事件，零调用声明在退出前检查。

实际解释器为ROG已固定CPython3.14.4；requirements marker环境使用原计划保存的CPython3.13.18/Linux值。二者分开记录，不能把离线解析成功当实际Colab环境健康。manual sys.path插入不执行wheel中的.pth，不替换setuptools真实运行时行为。

## 全部预声明案例

|序号|案例|预期|
|---|---|---|
|1|setuptools整wheel SHA错误，packaging尚未import|拒绝|
|2|两个官方fixture整wheel/所属METADATA与packaging解析器原成员门|接受|
|3|读取所属顶层Name/Version、51条Requires-Dist、9个extras；记录本隔离进程未验证的空预载观察|接受|
|4|逐字段重放原R6完整metadata计划，保存两项实际错误|拒绝|
|5|仅替换原setuptools错误观察为官方77.0.3；原26个精确根不变|接受|
|6|合成把该版本改为77.0.1，原Torch active >=77.0.3要求仍拒绝|拒绝|
|7|在该观察追加一个缺失的active传递要求|拒绝|
|8|只有nested METADATA，没有顶层owner|拒绝|
|9|有两个顶层METADATA|拒绝|
|10|顶层owner name错误|拒绝|
|11|顶层owner version错误|拒绝|
|12|真实完整wheel streamed RECORD选择；独立csv/SHA核514成员、17组元数据|接受|
|13|实际LoadedClosure.distribution方法检查全部513 hashed成员|接受|
|14|只修改新fixture里的vendor Python文件|拒绝|
|15|只修改新fixture里的vendor METADATA文件|拒绝|
|16|只删去新fixture里的一个嵌套vendor RECORD|拒绝|

第5例预声明计数是88分发/77上下文/1270要求/26根，新增51条均是未请求extras的inactive要求。这是保存快照上的目标检查，不是已观察结果或下一provider的保证。第3例的空路径表由-I/-S启动限定，official_sources_verified=false、modules_removed_or_replaced=false；不能据此推断实际provider启动时没有预载模块。第4例除了本机parser路径identity外，原plan所有字段、顺序、错误和null均须相等；不重写原件。第6/7例明确标synthetic_override，不能冒充官方METADATA。

第12例的参考独立用stdlib csv和SHA核每个原wheel成员，不用候选parse_record构造参考。第13至16例调用真实distribution方法，但只传已验证cache及必要对象状态、fetch=False，且expected_base不对setuptools加精确版本根。它们核此fixture的513成员，不执行完整LoadedClosure初始化、preimport_native、网络/Torch/native链，不能称为实际provider路径或ABI/模型资格。所有变更只在create-only解包fixture，finally恢复原字节；原wheel和R6计划首末不变。

每例完整结果单独写入并fsync（<=4MiB）；首失败保留已完成例、异常与actual计数。Child RESULT、原stdout/stderr、Owner实际wait/ECHILD、源和输入首末身份、无自包含manifest由独立collector保存。原R6的27例与provider失败均不重跑或覆盖；R7真实全checkpoint/四请求仍须另一次正常资源合同，不能由这16例代替。
