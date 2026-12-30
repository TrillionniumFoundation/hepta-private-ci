"""Entire fictional workshop. For authoring and direct baselines only."""
# Each canonical label is also valid as an alias. Shared aliases are intentional.
ENTITIES=(
 ('project','Dawn Project','拂晓计划','Dawn','拂晓','Blue','蓝组'),
 ('project','Mint Project','薄荷计划','Mint','薄荷','Blue','蓝组'),
 ('project','Coral Project','珊瑚计划','Coral','珊瑚'),
 ('project','Dune Project','沙丘计划','Dune','沙丘'),
 ('project','Lake Project','镜湖计划','Lake','镜湖'),
 ('project','Fern Project','蕨叶计划','Fern','蕨叶'),
 ('project','Reed Project','芦苇计划','Reed','芦苇'),
 ('project','Orbit Project','星轨计划','Orbit','星轨'),
 ('room','Oak Hall','橡木厅','Oak','橡厅'),
 ('room','Iris Hall','鸢尾厅','Iris','鸢厅'),
 ('room','Pine Hall','松林厅','Pine','松厅'),
 ('room','Lily Hall','百合厅','Lily','百厅'),
 ('terminal','Kite Terminal','风筝终端','Kite','风筝机'),
 ('terminal','Bell Terminal','钟铃终端','Bell','钟铃机'),
 ('terminal','Leaf Terminal','叶片终端','Leaf','叶片机'),
 ('terminal','Wave Terminal','波纹终端','Wave','波纹机'),
 ('card','Circle Card','圆环卡','Circle','圆卡'),
 ('card','Triangle Card','三角卡','Triangle','角卡'),
 ('card','Square Card','方形卡','Square','方卡'),
 ('card','Hexagon Card','六边卡','Hexagon','六角卡'),
)

# Relation number, source entity, target entity. Terminal Wave is initially unknown.
FACTS=((0,0,8),(0,1,8),(0,2,9),(0,3,9),(0,4,10),(0,5,10),(0,6,11),(0,7,11),
       (1,8,12),(1,9,13),(1,10,12),(1,11,15),
       (2,12,16),(2,13,17),(2,14,18))

# Action, operation, relation, source, expected old row support, target.
PLAN=(
 ('insert_wave','insert',2,15,(),19),
 ('correct_kite','replace',2,12,(16,),18),
 ('reroute_oak_same_card','replace',1,8,(12,),14),
 ('correct_leaf','replace',2,14,(18,),17),
 ('conflicting_oak','evidence',1,8,(14,),13),
 ('retract_oak_evidence','revoke',1,8,(13,14),13),
 ('revoke_orbit','revoke',0,7,(11,),11),
 ('restore_orbit','insert',0,7,(),11),
 ('restore_oak','replace',1,8,(14,),12),
 ('restore_leaf','replace',2,14,(17,),18),
 ('restore_kite','replace',2,12,(18,),16),
 ('revoke_wave','revoke',2,15,(19,),19),
)
