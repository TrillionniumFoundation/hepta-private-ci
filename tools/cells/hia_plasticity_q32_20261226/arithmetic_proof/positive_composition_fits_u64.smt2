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
 (<= guard_high 2147483647))
(assert
 (let (($x59 (and (>= (* guard_high 4294967296) 0) (< (* guard_high 4294967296) 18446744073709551616) (>= (+ (* guard_high 4294967296) guard_low) 0) (< (+ (* guard_high 4294967296) guard_low) 18446744073709551616))))
(not $x59)))
(check-sat)
