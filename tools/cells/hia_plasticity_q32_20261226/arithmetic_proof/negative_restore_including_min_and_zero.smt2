; benchmark generated from python API
(set-info :status unknown)
(declare-fun returned_magnitude () Int)
(assert
 (>= returned_magnitude 0))
(assert
 (<= returned_magnitude 9223372036854775808))
(assert
 (let ((?x35 (- returned_magnitude)))
(let ((?x36 (mod ?x35 18446744073709551616)))
(let ((?x84 (ite (< ?x36 9223372036854775808) ?x36 (- ?x36 18446744073709551616))))
(let (($x69 (and (= ?x84 ?x35) (>= ?x84 (- 9223372036854775808)) (< ?x84 9223372036854775808))))
(not $x69))))))
(check-sat)
