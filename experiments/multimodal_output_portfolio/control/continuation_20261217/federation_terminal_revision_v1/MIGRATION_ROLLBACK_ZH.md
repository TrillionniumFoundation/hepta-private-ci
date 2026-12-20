# 0017 迁移、终止资格与回滚合同

## 前提和成功后像

固定旧链0001–0016，0002保持原blob 6d1ea6616147946a906ff99ce7a15ea311ab9d49。新迁移不会修改任何旧文件或migration checksum。目标是修复 active revision1024 的正常终止，不扩大 identity128、grant1024、31天窗口、scope、owner、generation或CAS语义。

成功后：原两张表名字/列顺序/索引/trigger名字保留；events与heads上限1025；events新增revision<=1024 OR action='revoke'。原记录全都满足新约束；copy不重新生成时间或identity。已有1024 grant可以append1025 revoke；已有1024 revoke仍不可regrant；低修订revoke后符合原条件的regrant保持可用；1025不是新的普通输出空间。

0017本身没有revoke任何现有授权，只给真实后继撤销留出结构空间。是否终止仍由原owner API和当前head合同决定。

## 为什么可以保持 foreign_keys 开启

完整16个迁移只在0002定义federation表；其编译关系是heads→events。新heads先指向新events并复制旧head。旧heads先删除，才删除旧events；因此被删除的旧events没有编译child。SQLite rename 更新新heads对新events的引用；最后回到原名字。三件原索引/trigger重新创建。未加入PRAGMA foreign_keys=OFF、ignore_check_constraints或writable_schema。

这个推理限编译schema，不是假装已经执行过SQLite。ROOT派生器和Rust回归实际检查FK/重命名/完整性。自定义依赖可能使迁移拒绝并回滚；不声称自动支持所有扩展。

## 同表扩展失败保持条件

普通open的required-only oracle并未禁止额外index/trigger，故不允许迁移无声丢掉它们。TEMP guard在任何主表DDL或owner数据写入之前执行；两张目标表的非内部附着对象只准是原两trigger和原consumer index。合法同表扩展会使compatible=1的CHECK失败。

保证依赖于SQLx no_tx=false和caller没有吞掉错误并擅自提交中间事务。仓库vendored apply已按此实现脚本＋ledger一次事务，测试显式校验编译属性。失败后原schema、所有事件/head和_sqlx_migrations需完全相等；TEMPguard必须随rollback消失。测试不会自动DROP用户扩展来继续，也不把失败“修复”为清空扩展。

无关表的额外索引在升级测试中保留。这里的“保持”是持久逻辑状态，SQLite连接初始化仍可能更新WAL/SHM、头字段或文件时间；不作物理字节不变声明。

## rollback 的两种含义

提交前：SQLite事务rollback应恢复DDL和旧数据；本包为此提供有真实三条grant/revoke/regrant历史的显式回滚测试，以及包含1024条旧history的ROOT表层检查。SQLx migration失败也不应提交第17条ledger。没有执行断电故障实验，不能从普通rollback测试推断所有宿主的掉电耐久资格。

提交后：不提供down migration，不修改已提交的0017，不删1025终态，不回退旧16来恢复grant空间。旧binary会因未知ledger或旧decode拒绝新schema/1025，这个失败保持边界应保留。将数据库文件还原成撤销之前的旧备份会丢掉终态，不能当作本修复的回滚方案。需要产品层恢复时仍要求可信host的CURRENT witness和原恢复协议。

升级会改变schema与current cut；旧独立witness不具有新schema资格。不得根据可疑备份自动生成新anchor，亦不得在recovery失败后落回普通open。

## 当前状态

本文件是静态设计和待执行测试合同。源码/SQL未由子代理运行；Python派生器只供ROOT执行；最终oracle一行整合及Rust/SQLx/原CI仍待正常结果。未关闭F16-02总容量与active obligations的终止保留问题。
