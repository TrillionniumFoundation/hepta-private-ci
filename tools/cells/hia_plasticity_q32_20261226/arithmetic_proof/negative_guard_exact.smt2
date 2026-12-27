; benchmark generated from python API
(set-info :status unknown)
(declare-fun guard_high () Int)
(declare-fun guard_low () Int)
(assert
 (>= guard_high 0))
(assert
 (>= guard_low 0))
(assert
 (< guard_low 4294967296))
(assert
 (let ((?x115 (+ (* guard_high 4294967296) guard_low)))
(let (($x108 (<= ?x115 9223372036854775808)))
(let (($x96 (<= guard_high 2147483648)))
(let (($x74 (and $x96 $x108)))
(let (($x24 (= $x74 $x108)))
(not $x24)))))))
(check-sat)
