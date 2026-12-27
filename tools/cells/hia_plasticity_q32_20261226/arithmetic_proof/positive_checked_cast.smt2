; benchmark generated from python API
(set-info :status unknown)
(declare-fun returned_magnitude () Int)
(assert
 (>= returned_magnitude 0))
(assert
 (< returned_magnitude 9223372036854775808))
(assert
 (let (($x82 (< returned_magnitude 9223372036854775808)))
(let (($x6 (>= returned_magnitude (- 9223372036854775808))))
(let (($x80 (and (= (mod returned_magnitude 18446744073709551616) returned_magnitude) $x6 $x82)))
(not $x80)))))
(check-sat)
