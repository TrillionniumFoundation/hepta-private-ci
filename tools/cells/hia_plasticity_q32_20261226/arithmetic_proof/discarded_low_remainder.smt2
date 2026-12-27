; benchmark generated from python API
(set-info :status unknown)
(declare-fun p00 () Int)
(declare-fun p01 () Int)
(declare-fun p10 () Int)
(declare-fun p11 () Int)
(assert
 (>= p00 0))
(assert
 (<= p00 18446744065119617025))
(assert
 (>= p01 0))
(assert
 (<= p01 9223372034707292160))
(assert
 (>= p10 0))
(assert
 (<= p10 9223372034707292160))
(assert
 (>= p11 0))
(assert
 (<= p11 4611686018427387904))
(assert
 (let ((?x85 (mod p00 4294967296)))
(let ((?x56 (div p00 4294967296)))
(let ((?x40 (mod p10 4294967296)))
(let ((?x51 (mod p01 4294967296)))
(let ((?x54 (+ ?x51 ?x40)))
(let ((?x49 (+ ?x54 ?x56)))
(let ((?x46 (mod ?x49 4294967296)))
(let ((?x17 (div p10 4294967296)))
(let ((?x52 (div p01 4294967296)))
(let ((?x57 (+ p11 ?x52)))
(let ((?x15 (+ ?x57 ?x17)))
(let ((?x66 (+ ?x15 (div ?x49 4294967296))))
(let ((?x24 (+ (+ (* (* p11 4294967296) 4294967296) (* (+ p01 p10) 4294967296)) p00)))
(let (($x74 (= ?x24 (+ (* (+ (* ?x66 4294967296) ?x46) 4294967296) ?x85))))
(not $x74))))))))))))))))
(check-sat)
