# 根线程实际入口与剩余准入

## 1. 现成完整来源

科学源根固定为：

`/home/qian-qi/HeptaRuntimeTasks/ndu-shared-W-iterative-J-29c21622-v1/source_package`

唯一新输出为同root的`first_iterative_v1`，key为`ndu-shared-W-iterative-J-29c21622-v1`。不复用旧job/key，不自动重试。

父733成员source来自实际已安装：

`/home/qian-qi/HeptaRuntimeTasks/ndu-shared-projection-ndu-only-29c21622-v1r1/source_package`

其MF=d7ab7363c420fdd1b3528bdd850ef9759552f770cb5dee63ff3c037b9956974e。安装只读此源，完整逐字复制进新包的`dependencies/accepted_parent`。其余新增文件由delivery的INSTALL_PACKET提供。INSTALL_SOURCE实际脚本在source_package/controls/，delivery也保存同字副本；不从一个不存在的猜测路径启动。

## 2. 根实际步骤

1. 全读新源和独立peer；核delivery中MF/ZIP/packet/安装脚本及≤1MiB stdin。使用固定INSTALL_NORMAL_REQUEST一次source-only安装。它不导入候选。
2. 读完整INSTALL_RESULT、normal四件及最终全源MF/AST。若父namespace多出文件，停止并观察，不能自动忽略或删除。
3. 本地或远端运行纯stdlib BUILD_METADATA生成新目录草稿。示例（路径按本次真实文件填写）：

```text
python3 -I -B controls/BUILD_METADATA.py
  --source <完整本包source_package>
  --installed-source /home/qian-qi/HeptaRuntimeTasks/ndu-shared-W-iterative-J-29c21622-v1/source_package
  --output <新的本地metadata草稿目录>
  --remote-output /home/qian-qi/HeptaRuntimeTasks/ndu-shared-W-iterative-J-29c21622-v1/metadata_actual_v1
```

4. 根核真实资源、旧accepted PROJECT/TRIAL/独立reader、两F/full caches、58b6原件、旧worker资格、current环境和新key尝试历史。仅根填写八个review flags；global_first_run_assertion仍null，new_targets/external_adoption仍false。将实际小原件描述写入actual_origin_records（1..96件、单件≤16MiB、合计≤64MiB）。没有“所有host从未跑过”的不存在断言。
5. 用另一个新本地输出目录、同一个remote-output及`--review <根填好的完整review>`调用同一builder。它产生ROOT_REVIEW、ROOT_BINDING、NORMAL_REQUEST；只写元数据，不派进程。绑定以root_review之外内容的canonical SHA锁定输入，防止审阅与运行之间换数据。
6. 将三件完整原字create-only送至指定remote metadata目录。最终NORMAL_REQUEST使用原V4真实venv的python，`-I -B -u`和显式源bootstrap；argv包括完整sourceMF、bindingSHA及唯一output。
7. 根唯一启动该科学normal。结束后保全四normal、RECEIPT/PROCESS/RESULT及全档。按独立readback计划再派冻结reader；不以内部passed替代全链准入。

## 3. 科学入口的固定命令形状

```text
<实际V4venv>/bin/python -I -B -u <新source>/source/run_once.py
  --root <新source> --source-sha <本包完整MF SHA256>
  --binding <新metadata>/ROOT_BINDING.json --binding-sha <完整binding SHA256>
  --output <新root>/first_iterative_v1
```

normal固定20100秒、memory_max16GiB、quota100%、nice15。自设work18000/close1800/absolute19800、AS16GiB。未确认现场足够资源就不启动；参数不能为了让来源门通过临时放大或改换。

## 4. 需要继续存在的真实文件

完整路径/pin已逐项在BINDING模板，无新输入待发明：

- accepted W与两cached tickets：原NDU-only的project_once_v1/run/candidate。
- baseline binding/result/index和六个selected typed图：原58b6 first_same_point_v1r1/run/evidence。
- 两成功V5 F的完整journal/typed tape：从baseline实际point的row_column_tickets精确取得，不猜F路径。
- V5完整source、V6完整source及精确13项cache转移原件；准备绑定逐字固定V4实际成功档。
- 原8件observed、B2 checkpoint、native single-link binary与R2资格原件、CURRENT_ENVIRONMENT。
- 原三份已曝光target/terminal export，严格在每个新的72seal后才读取body。

这些引用不意味着本包作者再次全读所有远端大档。根必须按真实完整来源准入。缺失、路径/sha变化、再次环境漂移均停止；不得虚构成功或偷偷换原件。

## 5. 结果读取顺序

首先normal/RECEIPT，再完整archive。run/RESULT给最终选中owner和全部尝试；decisions/00.json、01.json及owners/*SELECTION.json是每次完整选择证据。scopes的完整INDEX/retention和actual output/target/native原件可独立接回。原件只表明此开发profile的有限结果，没有安装外部模型。
