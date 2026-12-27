; benchmark generated from python API
(set-info :status unknown)
(declare-fun signed_input () Int)
(assert
 (>= signed_input (- 9223372036854775808)))
(assert
 (< signed_input 9223372036854775808))
(assert
 (let ((?x7 (mod signed_input 18446744073709551616)))
(let (($x9 (< signed_input 0)))
(let ((?x12 (ite $x9 (mod (- ?x7) 18446744073709551616) ?x7)))
(let (($x22 (and (= ?x12 (ite $x9 (- signed_input) signed_input)) (>= ?x12 0) (<= ?x12 9223372036854775808))))
(not $x22))))))
(check-sat)
