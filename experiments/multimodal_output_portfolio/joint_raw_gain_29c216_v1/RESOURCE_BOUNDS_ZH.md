# 3 GiB / 256 MiB 的源级边界与未测项

本稿把确定的数组/调用计数、可执行硬门和仍需 actual 证明的容量分开。没有运行本候选，也没有借用旧 H2 的 8/12 GiB 或云96MiB合同作为本片成功保证。

## 1. 实际输入、固定参数与缓存

20个既有外部输入/receipt：16 public观察及F32 pair共144846 B，原owner NPZ 6640040 B、原kernel NPZ6668430 B、原58-array checkpoint7039982 B，另public运输receipt18238 B。完整NPZ原文件合计20348452 B。三份是原字固定输入，不是重新下载的foundation模型；不会加载Transformer或做28 encoder forwards。

旧23块为829287个F64词，即6634296 B；kernel32词=256 B。58-array checkpoint的raw descriptor合计7024672 B。原八个generator块16120词=128960 B；drive20与critic115继续冻结。完整58数组读取后只预选已固定shared；不从本资格结果挑owner。

源级预飞只读取NPZ目录，不np.load：要求所用23+2+58个NPY member的未压缩字节合计≤14MiB，并保留原directory大小、CRC和压缩字段。此门补上“仅知ZIP总大小无法约束解压体积”的缺口；不假定压缩比或所有旧文件无尾部。科学入口复用原逐array dtype/shape/rawSHA门。root必须先取得当前host该门的真实结果。

parent缓存保存两个实际暖启动后的400-state、readout/head以及raw/output。后续gain/raw方向共享这份物理cache；四个physical方向端点实际重新组合。缓存不跨不同state偷用，不按owner修改后重新生成warmup。origin/frozen边界与新步条件VJP单列。

## 2. 候选数组与容器的确定小计

四候选一组numeric支持共14912。design/products/partial_sums三份(k,18)数组合计6441984 B；hint/spread/affine/delta/new_raw/tanh六份(k,)合计715776 B。因此7157760 B是**所列数组的小计**，不是完整返回、RSS或CAS的上界。

固定矩阵中numeric候选最多12组不同的 (packet,owner,current-composed) 输入：warmup root2、center parent2、generator±4、physical±4。zero_gain、gain±及raw±仍重算候选；只有完整返回逐词比较通过后，相同值的CAS/graph可复用。12组design/products/partial与四个动态向量的字节为

\[
12\,(3\cdot18+4)\,14912\cdot8=83030016\ {m B}<80\ {m MiB}.
\]

hint/spread和完整anchors归固定stencil图，不能在以上动态小计漏算后声称总返回仅80MiB。text还具有4×94×16的products/partial、affine/scaled与完整text输出；本矩阵14个不同text候选来源的这些词少于6MiB。候选其余完整输出、owner、所有dtype/order/alias也保留。

新flow每row保留6个selected向量，共733824 B；20row为14676480 B。20row完整raw/output各47808词共15298560 B。两者合计29975040 B，小于29MiB。这里不把相等数组是否CAS复用当作必要前提。

旧stencil按实际容器生成：audio常量indices tuple可能共享，保守且严格的新容器下界是每组66560；80 candidate若最后再次合图，仅anchors便至少1331200新容器，超过原1M-node门。因而本实现从不形成80-return总图。六个完整固定stencil独立存档；普通projected graph限32700个container，独立reader的32768 materialize门保持不变。

完整stencil JSONL总量设32MiB独立硬门；其余graph JSONL设16MiB独立硬门，都是实际encode时在写入前计入，不能只靠预估。两门之外还有part descriptors、entry、comparison、INDEX和数组/字节blob，受下面全局门约束。16/32MiB是明确的拒绝条件，不表示尚未运行时已测得对应体积。

## 3. 原件的硬上限是可执行的

| 类别 | 固定上限 | 源级强制点 |
|---|---:|---|
| unique未压缩原blob |232MiB| `Store.blob` 写前检查 |
| typed evidence含blob/entry/comparison/INDEX |240MiB| `Store._write` 写前检查并留8MiB final INDEX空间 |
| run控制原件 |8MiB| 独立 `Writer` 总账 |
| 完整archive report |7MiB| create-only字节门 |
| receipt |1MiB| create-only字节门 |
| 完整原件总量 |256MiB| 240+8+7+1，各子预算不可互相挪用 |
| ZIP_STORED归档 |288MiB| 每member及close后都检查，所有member再次EOF/CRC/SHA |

ZIP不是替代原件的抽样summary；磁盘会同时存在run原件和完整ZIP。1GiB free-space门覆盖两份上限、source及小控制余量；它不保证同盘其他作业不会抢走空间，后续实际write失败必须保留为失败。

针对成功路径的静态核算，输入原档/NPY/全部raw数组约束、80MiB动态numeric、6MiBtext、29MiBflow、固定stencil以及其余current composition/seed/方向占据主要数据。精确实际unique大小取决于原词、别名和JSONL，最终由全部实际blob库存给出。本片不将这些结构小计拼成未经证明的“必定完成”断言；若实际超过232/240/256MiB，正确结果就是固定预算失败，不裁剪tape、不更换retention策略后冒称同一次成功。

## 4. 地址空间与存活期

RLIMIT_AS硬门3GiB；NumPy导入后、任何输入加载前读取实际 `/proc/self/status`，要求VmSize≤1GiB。若环境本身超门，候选尚未进入便拒绝，不能以旧host/RSS代替这次实际检查。

每次只存活当前row的一组四candidate/flow context，center VJP消费后释放；其他行forward返回完整封存后显式release/gc。两原parent常驻，但不常驻20组live candidate。fixed-stencil图留磁盘references；readback按一图一图进行。原GraphView最多两part cache，每part节点4MiB、pool16MiB，offset索引12B/node；普通骨架索引上界392400 B，原stencil图索引另在其独立读取时使用。NPZ成员读取阶段、原58数组owner恢复阶段和候选阶段的数组峰不强行叠成80组。

Python对象头、allocator、BLAS映射和系统库属于实际虚拟空间，不能仅由上述数组小计证明峰值。源明确保留AS失败、实际maxRSS、CPU user/system、wall与全部此前原件。本片提供的是严格有限工作及硬上限，不冒称已证明3GiB足够所有平台；相同环境实际资格才补完成性证据。

## 5. CPU、墙时和记录I/O

固定80候选主乘加分别5794400/6092640；warmup另10候选/32ticks；center反向8candidate PB、2readout PB；其余详见protocol/实际账本。旧head/readout、stencil、validate/seal、所有np primitive与I/O不被这两数代表。

本片480秒数学阶段包含每返回fsync/readback、比较和调度，CPU500/540是独立限制，close绝对最多60秒。不会从portable的wall405.66秒和CPU5.69秒臆测本片算术快慢或分解I/O耗时。若将来优化耐久批量策略，须新版本显式修改合同；本源保持每完整返回ACK前真实durable。

独立readback另有300秒wall/240、270秒CPU/3GiBAS/16MiB输出合同，不重算候选。科学profile只绑定ROG原环境；没有使用Colab公共32MiB或private96MiB artifact额度来冒认288MiB archive可用。
