"""Fixed author-supplied requests and independent, hand-calculated expected results.
Only the first column is passed to the planner. No string expression evaluation.
"""
CASES=(
    ("Add 2 and 3",5,None),
    ("Subtract 4 from 13",9,None),
    ("Multiply 12 by 3",36,None),
    ("Divide 84 by 7",12,None),
    ("9 减去 23",-14,None),
    ("把 16 和 27 相加",43,None),
    ("8 乘以 9",72,None),
    ("144 除以 12",12,None),
    ("Add 3 and 4 then multiply by 5",35,None),
    ("Subtract 3 from 19 then multiply by 2",32,None),
    ("8 加上 6 然后乘以 4",56,None),
    ("21 减去 9 再乘以 3",36,None),
    ("Add 12 and 7, if the result is at least 19, add 6 otherwise subtract 2",25,True),
    ("Multiply 3 by 4, if the result is at least 13, add 8 otherwise subtract 5",7,False),
    ("Subtract 5 from 32, if the result is at least 20, multiply by 3 otherwise add 9",81,True),
    ("Divide 72 by 9, if the result is at least 10, subtract 6 otherwise add 4",12,False),
    ("17 加上 8，如果结果至少 24，则减去 9，否则加上 6",16,True),
    ("9 乘以 6，如果结果至少 60，则加上 3，否则减去 14",40,False),
    ("44 减去 14，如果结果至少 30，则乘以 2，否则减去 8",60,True),
    ("63 除以 7，如果结果至少 10，则减去 2，否则加上 17",26,False),
)
REJECT=("Add 2 or subtract 3","Divide 8 by 0","Never add 2 and 3",
        "55 除以 2","9 乘以 2 加 3","Add 1 and 2 and 3","Launch another program","4000 加 1")
