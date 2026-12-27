; benchmark generated from python API
(set-info :status unknown)
(declare-fun magnitude () Int)
(assert
 (>= magnitude 0))
(assert
 (<= magnitude 9223372036854775808))
(assert
 (let ((?x62 (div magnitude 4294967296)))
(let (($x56 (<= ?x62 2147483648)))
(let (($x46 (>= ?x62 0)))
(let (($x57 (and (= magnitude (+ (* ?x62 4294967296) (mod magnitude 4294967296))) (>= (mod magnitude 4294967296) 0) (< (mod magnitude 4294967296) 4294967296) $x46 $x56)))
(not $x57))))))
(check-sat)
