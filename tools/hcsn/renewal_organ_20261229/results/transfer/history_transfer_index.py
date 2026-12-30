"""Recompute aggregate membership across historical R, P, C and T objects. No raw record paths are emitted."""
from pathlib import Path
import argparse,hashlib,json
ROOT=Path(__file__).resolve().parent
P=[[251,274],[1291,1308],[1696,1804],[1910,2116],[2278,2296],[2299,2319],[2351,2351]]
CAUSAL=[[449,453],[2786,2822],[2825,2826],[2831,2834],[2849,2877],[2885,2885],[2893,2897],[2900,2906],[2919,2920],[2924,2927],[2931,2934],[2938,2947]]
PROBE=[[419,448],[458,477],[480,816],[829,978],[1311,1410],[2949,2949],[10074,10116]]

CHECKS=[7,93,193,235,265,282,291,489,931,1090,1387,1514,1518,1824,2200,2462,2556,2923,3300,3492,3496,3510,3647,3789,3900,3934,4031,4336,4599,4880,4929,5097,5351,5816,5947,6188,6241,7062,7208,7243,7440,7446,8058,8075,8147,8169,8210,8519,8592,8604,8876,8903,9097,9098,9216,9419,9606,10091,10172,10223,10309,10382,10671,10679,10697,10775,11181,11406,11612,11692,11977,12028,12075,12211,12267,12355,12439,12440,12491,12621,13061,13102,13476,13667,14189,14297,14446,14509,14614,14620,14970,15109,15664,15760,16019,16104,16200,16211,16814,16815,17009,17246,17269,17533,17550,17676,17761,18107,18108,18145,18210,18224,18667,18746,18769,18835,18943,19480,19483,19590,19822,19953,19989,20041,20047,20092,20341,20351,20357,20399,20400,20439,20528,20566,20906,20969,21227,21556,21824,21979,22034,22195,22246,22518,22716,22846,23530,23533,23679,23804,23944,24392,24417,24426,24435,24648,25220,25274,25311,25361,25593,26297,26370,26468,26498,26875,27042,27114,27124,27174,27180,27535,27820,27987,28229,28789,28842,29619,29925,30049,30097,30637,30767,30833,30917,31044,31231,31380,31427,31435,31563,31593,31710,31779,32168,32597,32835,32858,33200,33455,33459,33809,34196,34286,34343,34382,34702,34918,35179,35313,35391,35451,35555,35561,35590,35764,35803,35924,36256,36568,37060,37341,37479,38048,38663,39026,39192,39437,39552,39611,39626,39777,39788,39961,40061,40273,40576,40742,40872,41007,41179,41245,41366,41508,41509,41587,41607,41901,42248,42389,42751,42888,42963,43110,43144,43227,43230,43388,43416,43455,43668,43687,43792,43984,44372,44397]
TABLES=[439,494,980,1097,1191,1200,1243,1322,1345,1370,1674,1870,2047,2499,2677,2776,2810,3011,3061,3125,3560,3587,3707,3780,3967,4291,4324,4353,4427,4512,4569,4606,5393,5406,5553,5601,6199,6394,6398,6450,6489,6627,6987,7281,7759,7771,7998,8046,8111,8121,8216,8517,8566,8720,9282,9331,9387,9720,9722,9772,10136,10370,10840,11132,11270,11434,11735,11767,11912,12138,12206,12896,13581,13844,13920,13924,13977,14089,14395,14424,14486,14530,14577,14851,14981,15026,15299,15550,15592,16204,16217,16258,16289,16335,16591,16792,16891,16940,16966,17161,17214,17438,17586,18383,18618,18716,18876,18963,19322,19790,19875,19934,20114,20165,20451,20474,20505,20593,20957,21039,21376,21416,21941,22010,22368,22458,22567,22633,22940,22997,23029,23191,23611,23726,23791,24099,24170,24317,24561,24624,24700,24776,25201,25245,26011,26103,26178,26382,26569,26919,27152,27392,27454,27589,28236,28267,28274,28316,28469,28603,28936,29123,29389,29431,29447,29829,30261,30396,30484,30500,30620,30865,31072,31222,31243,31356,31621,31700,31928,31929,32277,32436,32451,32587,32784,32806,33074,33151,33367,33492,33582,33873,33950,33984,34081,34667,34752,35289,35335,36564,36565,36595,36923,36995,37384,37442,37517,37544,37569,37585,37670,37709,37837,37858,37860,38011,38108,38135,38323,38539,38559,38589,38636,38761,38840,39023,39374,39539,40063,40087,40183,40432,40674,40722,40988,41256,41257,41273,42151,42200,42221,42282,42483,42510,42814,42900,42943,42970,43141,43489,43495,43517,43862,44207,44638,44738]
def need(v):
    if not v:raise ValueError("identity")
def pack(v):return json.dumps(v,separators=(',',':')).encode()
def sha(v):return hashlib.sha256(v).hexdigest()
def main(a):
    raw=a.ledger.read_bytes()
    need(sha(raw)=='c90044b7c51fed47dbf7dffe66aa9287e669e73ce5aa0d2376f94ce10656aa7a')
    ordered=sorted(map(json.loads,raw.splitlines()),key=lambda t:t[0])
    need(len(ordered)==44762)
    checks={}
    for i in CHECKS:
        b,c,g,j,s,p,t=ordered[i]
        need(g not in ('P','R') and c=='checksum' and s=='unverified')
        checks['C'+str(i)]=b
    need(sha(pack(checks))=='4fa37b9ec3ac3cd40d69824d11d4f60e92b799ffd10993c083c8344ba98875f4')
    numeric=json.loads((ROOT/'history_numeric109.json').read_bytes())
    prior=set(map(int,numeric['payload_rank_to_git_oid_and_bytes']))
    ranks=prior|{n for left,right in P+PROBE+CAUSAL for n in range(left,right+1)}
    by={i:b for b,c,g,i,s,p,t in ordered if s=='unverified' and g=='P'}
    payloads={'P'+str(i):by[i]for i in sorted(ranks)}
    need(sha(pack(payloads))=='02d5849abab95c99beece1bb49f1d38aca9051794fc567656ece06d664f0d643')
    need(len(payloads)==1299 and len(checks)==266 and len(set(payloads.values())|set(checks.values()))==1565)
    tables={}
    for i in TABLES:
        b,c,g,j,s,p,t=ordered[i]
        need(g not in ('P','R') and c=='tabular_media' and s=='unverified')
        tables['T'+str(i)]=b
    need(sha(pack(tables))=='2b90719b4d14f71bc7ecd411e2b80bb84fe1b6d35fe27ed39828435d86bb9814')
    need(len(tables)==256)
    checked=json.loads((ROOT/'history_checksum_replay.json').read_bytes())
    tabular=json.loads((ROOT/'history_tables.json').read_bytes())
    need([x[0] for x in checked['row_data']]==CHECKS)
    need([x[0] for x in tabular['rows']]==TABLES)
    need(sum(x[1] for x in tabular['rows'])==3016251)
    need(sum(x[1] for x in checked['row_data'])==400601)
    extra=json.loads((ROOT/'history_task_value.json').read_bytes())['source_ranks']
    clock=json.loads((ROOT/'history_clock_replay.json').read_bytes())
    need(clock['R']==13096 and clock['bytes']==3937265)
    extra[str(clock['R'])]=clock['git']
    rmap={i:b for b,c,g,i,s,p,t in ordered if g=='R' and s=='unverified'}
    need(set(map(int,extra))=={13096,17809,17818,17826})
    need(all(rmap[int(i)]==b for i,b in extra.items()))
    m=json.loads(a.machine.read_bytes())
    need(m['baseline']==22184 and m['new_payloads']==109 and m['ledger']==sha(raw))
    bits=int(m['new_machine_bits'],16)
    seen={i for i in rmap if bits>>(i-1)&1}
    need(len(seen)==bits.bit_count()==m['machine']['total'])
    prior={b for b,c,g,j,s,p,t in ordered if s!='unverified'}
    new_r={rmap[i] for i in seen}|set(extra.values())
    need(len(prior)==22184 and len(rmap)==10175 and len(by)==9946)
    rest_R=len(rmap)-len(new_r)
    rest_P=len(by)-len(payloads)
    unranked=2457-len(tables)-len(checks)
    used=prior|new_r|set(tables.values())|set(checks.values())|set(payloads.values())
    need(len(used)+rest_P+rest_R+unranked==44762)
    fits={'P'+str(i):by[i] for i in [828]+list(range(2951,3007))}
    need(sha(pack(fits))=='dcb1855c0131bdcd01cfb1e102f0ae5e37705d7f8f88f98d62e9991d22aa00b2')
    need(len(set(fits.values())-used)==57)
    used|=set(fits.values())
    rest_P-=len(fits)
    need(len(used)+rest_P+rest_R+unranked==44762)
    prior_records={i:b for b,c,g,i,s,p,t in ordered if g=='R' and s!='unverified'}
    sample={'P'+str(i):by[i] for i in range(8507,8676)}
    need(len(set(sample.values())-used)==169)
    used|=set(sample.values())
    rest_P-=169
    sample.update({'R'+str(i):prior_records[i] for i in (337,341,344,346,357)})
    need(sha(pack(sample))=='9df1ad59a73e070b9e1b83e7f127640e940ac1399dfd09dc485f50f52ef48933')
    sample={'P'+str(i):by[i] for i in [22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63,64,65,66,67,68,69,70,71,72,73,74,75,76,77,78,79,80,81,82,83,84,85,86,87,88,89,90,91,92,93,94,95,96,97,98,99,100,101,102,103,104,105,106,107,108,109,110,111,112,113,114,115,116,117,118,119,120,121,122,123,124,125,126,127,128,129,130,131,132,133,134,135,136,137,138,139,140,141,142,143,144,145,146,147,148,149,150,151,152,153,154,155,156,157,158,159,160,161,162,163,164,165,166,167,168,169,170,171,172,173,174,175,176,177,178,179,180,181,182,183,184,185,186,187,188,189,190,191,192,193,194,195,196,197,198,199,200,201,202,203,204,205,206,207,208,209,210,211,212,213,214,215,216,217,218,219,220,221,222,223,224,225,226,227,228,229,230,231,232,233,234,235,236,237,238,239,240,241,242,243,244,245,246,247,248,249,1417,1418,1419,1421,1422,1423,1424,1425,1426,1427,1428,1429,1430,1431,1432,1433,1434,1435,1441,1442,1443,1444,1445,1446,1447,1448,1449,1450,1451,1452,1453,1454,1455,1458,1459,1460,1461,1462,1463,1464,1465,1466,1467,1468,1469,1470,1471,1472,1477,1478,1479,1480,1481,1482,1483,1484,1485,1487,1488,1489,1490,1491,1492,1493,1494,1495,1499,1500,1501,1502,1503,1504,1505,1506,1507,1508,1509,1510,1511,1512,1513,1514,1515,1516,1519,1520,1521,1522,1523,1524,1525,1526,1527,1528,1529,1530,1531,1532,1533,1534,1535,1536,1537,1538,1539,1540,1541,1542,1543,1544,1545,1546,1547,1548,1549,1550,1551,1552,1553,1554,1556,1557,1558,1559,1560,1561,1562,1563,1564,1569,1570,1571,1572,1573,1574,1575,1576,1577,1578,1579,1580,1581,1582,1583,1584,1585,1586,1587,1588,1589,1590,1591,1592,1593,1594,1595,1605,1606,1607,1608,1609,1610,1611,1613,1614,1615,1616,1617,1618,1620,1621,1622,1623,1624,1625,1626,1627,1628,1629,1631,1632,1633,1634,1635,1637,1638,1639,1641,1642,1643,1644,1645,1646,1647,1649,1650,1651,1652,1653,1654,1655,1656,1657,1658,1659,1660,1661,1662,1663,1664,1665,1666,1668,1669,1670,1671,1672,1673,1675,1676,1677,1678,1679,1680,1681,1682,1683,1684,1685,1687,1688]}
    need(len(set(sample.values())-used)==459)
    used|=set(sample.values())
    rest_P-=459
    ranks=[2057,2060,2066,2068,2069,2072,2075,2078,2081,2084,2087,2090,2093,2096,2099,2107,2108,2110,2111,2112,2120,2121,2123,2124,2125,2132,2133,2135,2136,2137,2144,2145,2147,2148,2149,2156,2157,2159,2160,2161,2169,2170,2172,2173,2174,2182,2183,2185,2186,2187,2194,2195,2197,2198,2199,2206,2207,2209,2210,2211,2218,2219,2221,2222,2223,2244,2245,2247,2248,2249,2257,2258,2260,2261,2262,2269,2270,2272,2273,2274,2282,2283,2285,2286,2287,2295,2296,2298,2299,2300,2307,2308,2310,2311,2312,2320,2321,2323,2324,2325,2333,2334,2336,2337,2338,2345,2346,2348,2349,2350,2357,2358,2360,2361,2362,2369,2370,2372,2373,2374,2381,2382,2384,2385,2386,2394,2395,2397,2398,2399,2407,2408,2410,2411,2412,2419,2420,2422,2423,2424,2431,2432,2434,2435,2436,2443,2444,2446,2447,2448,2455,2456,2458,2459,2460,2467,2468,2470,2471,2472,2479,2480,2482,2483,2484,2491,2492,2494,2495,2496,2503,2504,2506,2507,2508,2515,2516,2518,2519,2520,2527,2528,2530,2531,2532,2540,2541,2543,2544,2545,2553,2554,2556,2557,2558,2565,2566,2568,2569,2570,2578,2579,2581,2582,2583,2591,2592,2594,2595,2596,2603,2604,2606,2607,2608,2616,2617,2619,2620,2621,2628,2629,2631,2632,2633,2640,2641,2643,2644,2645,2653,2654,2656,2657,2658,2665,2666,2668,2669,2670,2677,2678,2680,2681,2682,2690,2691,2693,2694,2695,2703,2704,2706,2707,2708,2715,2716,2718,2719,2720,2726,2731,2736,2741,2746,2752,2757,2762,2767,2772,2779,2784,2789,2796,2801,2806,2813,2818,2823,2829,2834,2839,2846,2851,2856,2862,2867,2872,2878,2883,2888,2894,2899,2904,2910,2915,2920,2927,2932,2937,2944,2949,2954,2961,2966,2971,2978,2983,2988,2995,3000,3005]
    sample.update({'R'+str(i):prior_records[i] for i in ranks})
    need(sha(pack(sample))=='8035912e8740bdbe62feca8ca749efa77a5ce91bb39909614095b49eb98c3757')
    need(len(used)+rest_P+rest_R+unranked==44762)
    study={'P'+str(i):by[i] for i in range(2430,2484)}
    need(len(set(study.values())-used)==54)
    used|=set(study.values())
    rest_P-=54
    cases=[9986,9987,9991,9992,9995,9996,9999,10000,10003,10004,10007,10008,10011,10012,10015,10016,10019,10020,10023,10024,10027,10028,10031,10032,10035,10036,10039,10040,10043,10044,10047,10048,10052,10053,10056,10057,10060,10061,10064,10065,10068,10069,10072,10073,10076,10077,10080,10081,10084,10085,10088,10089,10092,10093,10096,10097]
    study.update({'R'+str(i):rmap[i] for i in cases})
    need(sha(pack(study))=='215fa98c9c307989ac0972a4bb8ecab379f5f079db0d254a0253d6a40c5dfdae')
    from_billion={rmap[i] for i in cases}
    prior_r=len(new_r)
    new_r|=from_billion
    used|=from_billion
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    rls={'P'+str(i):by[i] for i in [2706,2707,2708,2709,2710,2711,8431,8440,8449]}
    need(len(set(rls.values())-used)==9)
    used|=set(rls.values())
    rest_P-=9
    rls.update({'R'+str(i):rmap[i]for i in (10503,10506)})
    need(sha(pack(rls))=='e5efc85d41a7d8d29ed27d7d30a8e243b6fc798482d17844f3fe27ec9dd19ca1')
    linked={rmap[10503],rmap[10506]}
    new_r|=linked
    used|=linked
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [8762,8763,8764,8765,8766,8767,8768,8769,8770,8771,10462,10601]}
    need(len(set(sample.values())-used)==12)
    used|=set(sample.values())
    rest_P-=12
    exp=(10984,11002,11020,11022)
    sample.update({'R'+str(i):rmap[i] for i in exp})
    need(sha(pack(sample))=='18c423fa9c4814c60aeeb120a683c025595ff3ab2c8d726b59ab0cd419d934a3')
    added={rmap[i] for i in exp}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [2484,2485,2486,2487,2488,2489,2490,2491,2492,2493,2494,2495,2496,2497,2498,2499,2500,2501,2502,2503,2563,2565,2567,2569,2571,2573,2575,2577,2579,2581,2583,2585,2587,2589,2591,2593,2595,2597,2599,2601,2603,2605,2607,2609,2611,2612,2613,2614,2615,2616,2617,2618,2619,2620,2621,2622,2623,2624,2625,2626,2627,2628,2629,2630,2631,2632,2633,2634,2635,2636,2637,2638,2640,2642,2644,2646,2648,2650,2652,2654,2656,2658,2660,2662]}
    need(len(set(sample.values())-used)==84)
    used|=set(sample.values())
    rest_P-=84
    exp=[10105,10106,10107,10108,10109,10110,10113,10116,10119,10122,10191,10192,10193,10194,10197]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='c87d28dcab2d956af2d44f48c4a43e70b24ef4e6dabb943733cefe1fe1102e83')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [2668,2669,2670,2671,2672,2673,2674,2675,2676,2677,2678,2679,2680,2681,2682,2683,2684,2685,2686,2687,2688,2689,2690,2691,2692,2693,2694,2695,2696,2697,2698,2699,2700,2701,2702,2703,2704]}
    need(len(set(sample.values())-used)==37)
    used|=set(sample.values())
    rest_P-=37
    exp=[10299,10300,10301,10302,10303,10304,10305,10306,10307,10308,10309,10310,10311,10312,10313,10314,10315,10316,10317,10318,10319,10320,10321,10322,10323,10324,10325,10326,10327,10328,10329,10330,10331,10332,10333,10334,10335,10336,10337,10338,10339,10340]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='e8c8e535ea60db3739def183b0cdb767c20b6eeeac38409d38410457079ddb6d')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [2173,2174,2175,2176,2177,2178,2179,2180,2181,2182,2183,2184,2185,2186,2187,2188,2189,2190,2191,2192,2193,2194,2195,2196,2197,2198,2199,2356,2357,2358,2359,2360,2361,2362,2363,2364,2365,2366,2367,2368,2369,2370,2371,2372,2373,2375,2376,2377,2378,2379,2380,2381,2382,2383,2384,2385,2386,2387,2388,2389,2390,2716,2717,2718,2719,2720,2721,2722,2723,2724,2725,2726,2727,2728,2729]}
    need(len(set(sample.values())-used)==75)
    used|=set(sample.values())
    rest_P-=75
    exp=[6300,6302,6303,6305,6306,6310,6312,9626,9627,9631,9634,9635,9639,10732,10734]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='f029d6f43fe789a0f3b437bda26694ba8c7f57204dc3480a9add4d166ce8c241')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [2297,2298,2320,2321,2322,2323,2324,2325,2326,2327,2328,2329,2330,2331,2332,2333,2334,2397,2398,2399,2400,2401,2402,2403,2404,2405,2406,2407,2408,2409,2410,2411,2412,2413,2414,2415,2416,2417,2418,2419,2420,2421,2422,2423,2424,2425,2426,2427,2428,2429]}
    need(len(set(sample.values())-used)==50)
    used|=set(sample.values())
    rest_P-=50
    exp=[9144,9145,9330,9699,9716,9755]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='bba0b875b78702fa938f19aa584b3ec3fb5514948498d3ae9026c30012f210e3')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    need(by[2296]=='b31685244d30162af3ec78b609d70db5d31cfdf8' and by[2296] in used)
    sample={'P'+str(i):by[i] for i in [275,389,390,391,416,417,2117,2161,2162,2163,2164,2165,2166,2167,2168,2169,2170,2171,2172,2200,2201,2202,2203,2204,2205,2216,2355,2504,2505,2506,2507,2508,2665,2666,2705,2745,2746,2747,2756,2757,2763,2765,2766,2767,2768,2769,2770,2771,2772]}
    need(len(set(sample.values())-used)==49)
    used|=set(sample.values())
    rest_P-=49
    exp=[566,6282,6288,6290,6326,6327,6332,9455,12186,12187,12192,12201,12206]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='8707dc8e6a89f0f060af6594965700bf9b518ad45d1a628735cacfa6a3a3d029')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    oldclock={'P'+str(i):by[i] for i in range(2118,2161)}
    need(sha(pack(oldclock))=='45e7a2dd7c58d698c8690c75ac064c7758d3b73f39eedd2f54de28436c11b71b' and not(set(oldclock.values())-used))
    sample.update(oldclock)
    workflows={}
    for i in [244,297,695,711,764,1257,1786,2013,2068,2149,2194,2257,2373,2668,2710,2893,2914,2919,2997,3762,4052,4175,4387,4402,4484,4621,5558,5619,5634,5694,5832,6133,6240,6448,7314,7803,7949,8140,8533,8747,8763,9014,9562,9580,9639,9677,9860,10314,10335,11077,11106,11183,11273,11411,11702,11825,11915,12148,12296,13403,13410,13625,14158,14162,14601,14858,15151,15197,15835,16044,16115,16177,16362,16469,16977,18168,18351,18433,18686,18712,18743,18974,19041,19390,19608,19727,19946,20167,20304,20387,20577,20991,21002,21034,21257,21899,22139,22566,22898,23538,24323,25043,25528,25546,26057,26676,26928,27196,27263,27560,27829,28295,28440,28455,28698,28906,28917,29263,30435,30450,30475,30895,30926,31402,31686,31736,32099,32209,32377,32641,32740,32750,32822,32960,33186,33297,33522,33864,34195,34259,34354,34519,34568,34889,35153,35162,35263,35395,35458,35505,36029,36518,36681,36884,37101,37602,37730,38055,38562,38671,40009,40426,40641,40779,41072,41592,42029,42222,42467,42529,42935,43296,43484,43712,44278,44535]:
        b,c,g,j,s,p,t=ordered[i]
        need(c=='workflow_config' and g not in ('R','P') and s=='unverified')
        workflows['W'+str(i)]=b
    need(sha(pack(workflows))=='17d634ddbcf4c69f502bc657dcea2aa3bc3983dab2ed2dfeca4efcfd1d1904ab')
    need(len(set(workflows.values())-used)==176)
    used|=set(workflows.values())
    unranked-=176
    need(len(used)+rest_P+rest_R+unranked==44762)
    fixtures={}
    for i in [1420,1939,1946,2650,2954,4552,4768,6167,7809,9339,9903,10649,10757,12529,12690,12823,13916,14015,15071,16255,16310,18502,19020,19917,19957,19960,20967,21151,21373,21678,21888,22134,23317,23589,24003,24674,25490,25746,26025,26075,26293,28420,28655,29007,29215,30074,31159,31555,31924,32156,32413,32621,32732,33407,33795,33954,34122,34147,34692,34789,35310,35537,36429,36665,36764,36905,37699,38019,39334,40243,40922,42780,43770,44196,44645]:
        b,c,g,j,s,p,t=ordered[i]
        need(c in ('workflow_config','documents','other','text') and g not in ('P','R') and s=='unverified')
        kind='pdf' if p.endswith('.pdf') else 'toml' if p.endswith('.toml') else 'requirements' if Path(p).name.startswith('requirements') else 'rust' if p.endswith('.rs.txt') else 'python'
        fixtures['U'+str(i)]=[b,kind]
    need(sha(pack(fixtures))=='b7053c838dfbd1f449c1c36bd17d370156230e9e73e8a6d271b94c2d3a4196dd')
    fixture_ids={b for b,_ in fixtures.values()}
    need(len(fixture_ids-used)==75)
    used|=fixture_ids
    unranked-=75
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [1107,1108,1109,1110,1111,1112,1113,1114,1115,1116,1117,1118,1119,1120,1121,1122,1123,1124,1125,1126,1127,1128,1129,1130,1131,1132,1133,1134,1135,1136,1137,1138,1139,1140,1141,1142,1143,1144,1145,1146,1147,1148,1149,1150,1151,1152,1153,1154,1155,1156,1157,1158,1159,1160,1161,1162,1163,1164,1165,1166,1167,1168,1169,1170,1171,1172,1173,1174,1175,1176,1177,1178,1179,1180,1181,1182,1183,1184,1185,1186,1187,1188,1189,1190,1191,1192,1193,1194,1195,1196,1197]}
    need(len(set(sample.values())-used)==91)
    used|=set(sample.values())
    rest_P-=91
    exp=[4177,4179,4181,4183,4184,4187,4193,4195]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='7dc1f3d376b6b1846c333ce28ef60630884d8085b585edd1d8aaa39784f75060')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    previous={'P'+str(i):by[i] for i in (8431,8440,8449)}
    need(sha(pack(previous))=='44a5fd4e6689edbf8db06bebeda25d1aff10c139dd55adc68b64cecf17f84616' and not(set(previous.values())-used))
    sample.update(previous)
    sample={'P'+str(i):by[i] for i in [1245]}
    need(len(set(sample.values())-used)==1)
    used|=set(sample.values())
    rest_P-=1
    exp=[1179,1180,1181,1182,1183,1194]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='966b63571b611bff18136de1b1113182a8a7b9db3980f6bcd7e8864888c75184')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [7,8,9,10,11,12,13,14,15,16,17,18,19,20,21]}
    need(len(set(sample.values())-used)==15)
    used|=set(sample.values())
    rest_P-=15
    exp=[15034,15035,15036,15038,15165,15166,15167,15168,15169,15170,15171,15172,15173,15178,15179,15180,15181,1299]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='f4c5c17eca030f01d6626da26a45be448d7cca74ab8037f7f53b64a2e690e073')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [8896,8897,8898,8899,8900,8901]}
    need(len(set(sample.values())-used)==6)
    used|=set(sample.values())
    rest_P-=6
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='f937b710ebc4f6d5cde06b6a82cd0e6f406f1505457578efbacbc0d974ae7c7a')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [9698,9699,9700,9701,9702,9703,9704,9705,9706,9707,9708,9709,9710,9711,9712,9713,9714,9715,9716,9717,9718,9719,9720,9721,9722,9723,9724,9725,9726,9727,9728,9729,9730,9731,9732,9733,9734,9735,9736,9737,9738,9739,9740,9741,9742,9743,9744,9745,9746,9747,9748,9749,9750,9751,9752,9753,9754,9755,9756,9757,9758,9759,9760,9761,9762,9763,9764,9765,9766,9767,9768,9769,9770,9834,9835,9836,9837,9838,9839,9840,9841,9842,9843,9844,9845,9846,9847,9848,9849,9850,9851,9852,9853,9854,9855,9856,9857,9858,9859,9860,9861,9862,9863,9864,9865,9866,9867,9868,9869,9870,9871,9872,9873,9874,9875,9876,9877,9878,9879,9880,9881,9882,9883,9884,9885,9886,9887,9888,9889,9890,9891,9892,9893,9894,9895,9896,9897,9898,9899,9900,9901,9902,9903,9904,9905,9906,9907,9908,9909,9910,9911,9912,9913,9914,9915,9916,9917,9918,9919,9920,9921,9922,9923,9924,9925,9926]}
    need(len(set(sample.values())-used)==166)
    used|=set(sample.values())
    rest_P-=166
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='5e553a87ace9e715181f549670f433759a4e390b7f6bfa620370a2bdcb3db92b')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [9811,9813,9816,9822,9824,9827,9833]}
    need(len(set(sample.values())-used)==7)
    used|=set(sample.values())
    rest_P-=7
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='39ce523cbaaffe07e4d95175635a682b686cb70526a267449c822564e97d4ba2')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [1103,1104,1105,1221,1238,1216,1219,1220,1199,1200,1201]}
    need(len(set(sample.values())-used)==11)
    used|=set(sample.values())
    rest_P-=11
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='5970876f92c0c5040e6b160c18c70605e53950f0ffcaf37f1ba8a70a24193070')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [3342,3343,3344,3345,3346,3347,3348,3349,3350,3351,3352,3353,3354,3355,3356,3357,3358,3359,3360,3361,3362,3363,3364,3365,3366,3367,3368,3369,3370,3371,3372,3373,3374,3375,3376,3377,3378,3379,3380,3381,3382,3383,3384,3385,3386,3387,3388,3389,3390,3391,3392,3393,3394,3395,3396,3397,3398,3399,3400,3401,3402,3403,3404,3405,3406,3407,3408,3409,3410,3411,3412,3413,3414,3415,3416,3417,3418,3419,3420,3421,3422,3423,3424,8911,8912,8913,8914,8915,8916,8917,8918,8930,8931,8932,8933,8934,8935,8936,8937,9445,9446,9447,9448,9449,9450,9451,9452,9453,9454,9455,9456,9457,9458,9459,9460,9461,9462,9463,9464,9465,9466,9467,9468,9469,9470,9471]}
    need(len(set(sample.values())-used)==126)
    used|=set(sample.values())
    rest_P-=126
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='325e26c185acfac4d4b4080a2ef07beccdb6b0f48878ccc1d418a097706a9991')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [1269,1270,1271,1272,1273,1274,1285,1286,1287,1288,1289,1290,9960,9992,9993,9994,9995,9996,9997,9998,9999,10000,10001,10007,10008,10009,10010,10011,10039,10040,10056,10057,10058,10059,10060,10061,10062,10063,10064,10065,10066,10067,10068,10069,10070,10071,10073]}
    need(len(set(sample.values())-used)==47)
    used|=set(sample.values())
    rest_P-=47
    exp=[9136,9427]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='e651f28212035fd3a20fae45abe6f5c82f9dba7800c30bb1b40c766d0c9a1762')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [8774,8819,8862,8863,8872,8873,8874,8875,8877,8878,2730,2731,2732,2733,2734,2735,2736,2737,2738,2739,2740,2750,2751,2752,2753,2754]}
    need(len(set(sample.values())-used)==26)
    used|=set(sample.values())
    rest_P-=26
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='6899041e3d8392f6c842c2e5d6d687f9d5ac22af5eb8794551cea050781c3709')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [1246,8858,8859,9167,9168,9169,9170,9171,9172,9173,9174,9175,9176,9177,9178,9179,9180,9181,9596,9597,9598]}
    need(len(set(sample.values())-used)==21)
    used|=set(sample.values())
    rest_P-=21
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='574cfa59ab517cd5f09c6b853fe1af1770473551fa7b1add45ae2a976a89340c')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [8187,8188,8189,8190,8191,8192,8193,8194,8195,8196,8197,8198,8199,8200,8201,8202,8203,8204,8205,8206,8207,8208,8209,8210,3964,3965,3966,3967,3968,3969,3970,3971,3972,3973,3974,3975,3976,3977,3978]}
    need(len(set(sample.values())-used)==39)
    used|=set(sample.values())
    rest_P-=39
    exp=[57,58,60,9955,9956,9958,9963,9966]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='6c8e7a837269db9640ffb44fbc2a3183419af8a17f4e65ada8cc476368f515a4')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample.update(previous)
    sample={'P'+str(i):by[i] for i in [8891,8902]}
    need(len(set(sample.values())-used)==2)
    used|=set(sample.values())
    rest_P-=2
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='16e4383c9b92448565bd991b73a89fae6fc661acdec3dc95136806b2d3fa223e')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [9130,9131,9132,9133,9134,9135,9136,9137,9138,9139,9140,9144,9145,9146]}
    need(len(set(sample.values())-used)==14)
    used|=set(sample.values())
    rest_P-=14
    exp=[14759,14760,14761,14762,14764,15020,15051,15301,15302,15303,15304,15305]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='870c57b7f7a00b1479f8b6d43fd89bdce172f57704624522c7a77e25efbd4df7')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [5297,5298,5299,5300,5301,5302,5303,5304,5305,5306,5307,5308]}
    need(len(set(sample.values())-used)==12)
    used|=set(sample.values())
    rest_P-=12
    exp=[9040,9042,9044,9045]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='c641ebd8c408c89cd089fe4a134404eaff8c15d3ac801b54d944ad2681921205')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [8919,8920,8921,8922,8923,8924,8925,8926,8927,8928,8929,8939,8940,8941,8942,8943,8944,8945,8946,8947,8948,8949,8950,8951,8952,8953,8954]}
    need(len(set(sample.values())-used)==27)
    used|=set(sample.values())
    rest_P-=27
    exp=[14457,14459,14463,14465,14466,14468,14471,14473,14479,14535]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='e602cacd917637aeb9a5db22209410e51d7bb70b47eeba6213aacdb58037fff7')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [8883,8886,8887]}
    need(len(set(sample.values())-used)==3)
    used|=set(sample.values())
    rest_P-=3
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='c438fdc787a96cef9c12c4fa355b225cb8243ce04fbeba682a5a95d607bf4ff3')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [8854,8855]}
    need(len(set(sample.values())-used)==2)
    used|=set(sample.values())
    rest_P-=2
    exp=[576,577,579,582,584,586,587,592,594,604,12752,12753,12754,12417,12419,12424,12427,12739,12743,12744]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='90505c0807e0714a06d5cd65a1c1331c1248c089e5f5f144211d4adb635880d4')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [1240]}
    need(len(set(sample.values())-used)==1)
    used|=set(sample.values())
    rest_P-=1
    exp=[615,617,619]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='417c523330d5416878424380509c7fa41b2752ec6b5ab99f5d9240ca198e7eb4')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [8094,8095,8096,8097,8098,8099,8100,8101,8102,8103,8104,8105,8106,8107,8108,8109,8110,8111,8112,8113,8114,8115,8116,8117,8118,8119,8120,8121,8122,8123,8124,8125,8126,8127,8128,8129,8130,8131,8132,8133,8134,8135,8136,8137,8138,8139,8140,8141,8142,8143,8144,8145,8146,8147,8148,8149,8150,8151,8152,8153,8154,8155,8156,8157,8158,8159,8160,8161,8162,8163,8164,8165]}
    need(len(set(sample.values())-used)==72)
    used|=set(sample.values())
    rest_P-=72
    exp=[9841,9836,9883,9884,9885,9886,9839]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='5f40bced0ec245c30b99c3f4902919261366f93aacd6b2705a5afdd80e55f18e')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [7594,7595,7596,7597,7598,7599,7600,7601,7602,7603,7604,7605,7606,7607,7608,7609,7610,7611,7612]}
    need(len(set(sample.values())-used)==19)
    used|=set(sample.values())
    rest_P-=19
    exp=[9289,9291,9292,9293,9294,9284,9285,9286,9287]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='3e0702c88a4d800ee5f49acac5eab5d8b655426b9213839720020506a7f7124b')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [5282,5283,5284,5285,5286,5287,5288,5289,5290,5291,5292,5293,5294,5295,5296]}
    need(len(set(sample.values())-used)==15)
    used|=set(sample.values())
    rest_P-=15
    exp=[9034,9038,9033,9035,9036]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='87a6845788cec87273e7b5c8df7079b6965e8e3478b3ba2c653aad12b309c9f2')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [2276,2277]}
    need(len(set(sample.values())-used)==2)
    used|=set(sample.values())
    rest_P-=2
    exp=[9080,9084]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='ca0ef83a60f38b54813a4970a38e91b40eaabd63d68ab0deaac8d791d296faa8')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [2391,2392,10269,10270,10271,10272,10273,10274,10275,10290,10291,10292,10293,10294,10295,10296,10297,10298,10299,10300,10301,10302,10303,10304,10305,10306,10307,10308,10309,10310,10311,10312,10313,10276,10277,10278,10279,10280,10281,10282,10283,10284,10285,10286,10287,10288,10289]}
    need(len(set(sample.values())-used)==47)
    used|=set(sample.values())
    rest_P-=47
    exp=[291,292,293,294,297,298,301,295,296,299,300,278,279,280,281,282,283,284,285,286,288,289]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='29701da08ac46f32b8cc82629cca9a66fb0317799666447a8d8be16eb5e008a0')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [5373, 5374, 5375, 5376, 5377, 5378, 5379, 5380, 5381, 5382, 5383, 5384, 5385, 5386, 5387, 5388, 5389, 5390, 5391, 5392, 5393, 5394, 5395, 5396, 5397, 5398, 5399, 5400, 5401, 5402, 5403, 5404, 5405, 5406, 5407, 5408, 5409, 5410, 5411, 5412, 5413, 5414, 5415, 5416, 5417, 5418, 5419, 5420, 5421, 5422, 5423, 5424, 5425, 5426, 5427, 5428, 5429, 5430, 5431, 5432, 5433, 5434, 5435, 5436, 5437, 5438, 5439, 5440, 5441, 5442, 5443, 5444, 5445, 5446, 5447, 5448, 5449, 5450, 5451, 5452, 5453, 5454, 5455, 5456, 5457, 5458, 5459, 5460, 5461, 5462, 5463, 5464, 5465, 5466, 5467, 5468, 5469, 5470, 5471, 5472, 5473, 5474, 5475, 5476, 5477, 5478, 5479, 5480, 5481, 5482, 5483, 5484, 5485, 5486, 5487, 5488, 5489, 5490, 5491, 5492, 5493, 5494]}
    need(len(set(sample.values())-used)==122)
    used|=set(sample.values())
    rest_P-=122
    exp=[9129, 9130, 9131, 9132, 9133, 9134, 9135, 9136, 9137, 9138, 9139]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='3a4cc48678ee889611d8c3fd309863198bb60f83133a1b1580978d7324e2e3b6')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [7461, 7462, 7463, 7464, 7465, 7466, 7467, 7468, 7469, 7470, 7471, 7472, 7473, 7474, 7475, 7476, 7477, 7478, 7479, 7480, 7481, 7482, 7483, 7484, 7486, 7487, 7488, 7489, 7490, 7491, 7492, 7493, 7494, 7495, 7496, 7497, 7498, 7499, 7500, 7501, 7502, 7503, 7504, 7505, 7506, 7507, 7508, 7509, 7510, 7511, 7512, 7513, 7514, 7515, 7516, 7517, 7518, 7519, 7520, 7521, 7522, 7523, 7524, 7525, 7526, 7527, 7528, 7529, 7530, 7531, 7532, 7533, 7534, 7535, 7536, 7537, 7538, 7539, 7540, 7541, 7542, 7543, 7544, 7545, 7546, 7547, 7548, 7549, 7550, 7551, 7552, 7553, 7554, 7555, 7556, 7557, 7558, 7559, 7560, 7561, 7562, 7563, 7564, 7565, 7566, 7567, 7568, 7569, 7570, 7571, 7572, 7573, 7574, 7575, 7576, 7577, 7578, 7579, 7580, 7581, 7582, 7583]}
    need(len(set(sample.values())-used)==122)
    used|=set(sample.values())
    rest_P-=122
    exp=[9179, 9180, 9181, 9182, 9183, 9184, 9185, 9186, 9187, 9188, 9189]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='1939b1baab485f93133db6e2ce7212c83ae87f80275d784e471dbb3784d10e48')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [4989, 4990, 4991, 4992, 4993, 4994, 4995, 4996, 4997, 4998, 4999, 5000, 5001, 5002, 5003, 5004, 5005, 5006, 5007, 5008, 5009, 5010, 5011, 5012, 5013, 5014, 5015, 5016, 5017, 5018, 5019, 5020, 5021, 5022, 5023, 5024, 5025, 5026, 5027, 5028, 5029, 5030, 5031, 5032, 5033, 5034, 5035, 5036, 5037, 5038, 5039, 5040, 5041, 5042, 5043, 5044, 5045, 5046, 5047, 5048, 5049, 5050, 5051, 5052, 5053, 5054, 5055, 5056, 5057, 5058, 5059, 5060, 5061, 5062, 5063, 5064, 5065, 5066, 5067, 5068, 5069, 5070, 5071, 5072, 5073, 5074, 5075, 5076, 5077, 5078, 5079, 5080, 5081, 5082, 5083, 5084, 5085, 5086, 5087, 5088, 5089, 5090, 5091, 5092, 5093, 5094, 5095, 5096, 5097, 5098]}
    need(len(set(sample.values())-used)==110)
    used|=set(sample.values())
    rest_P-=110
    exp=[8476, 8477, 8481, 8482, 8483, 8484, 8493]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='daf9b64176a9a479ba3ef67374ee4aa473b5d8bff2a4b3ec47c0aff6d8d79fea')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [1902, 1903, 1904, 1905, 1906, 1907, 2208, 2215, 2219, 2220, 2221, 2222, 2223, 2224, 2225, 2226, 2227, 2228, 2229, 2230, 2231, 2232, 2233, 2234, 2235, 2239, 2240, 2241, 2242, 2249, 2250, 2251, 2252, 2254, 2255, 2256, 2257, 2258, 2259, 2260, 2261, 2267, 2268, 2272, 2273, 2274, 2275, 2335, 2336, 2337, 2338, 2339, 2340, 2341, 2342, 2343, 2344, 2345, 2346, 2347, 2349, 2350, 2352, 2354, 2393, 2394, 2395, 2396, 2664, 2748, 2749, 2755]}
    need(len(set(sample.values())-used)==72)
    used|=set(sample.values())
    rest_P-=72
    exp=[9078, 9341, 9423, 9432, 9435, 9437, 9441, 9076]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='1c7c7543fcdc3978f33acb8758dac5f7cd1b12a490fb50c7341b3d027b13504b')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [5111, 5112, 5113, 5114, 5115, 5116, 5117, 5118, 5119, 5120, 5121, 5122, 5123, 5124, 5125, 5126, 5127, 5128, 5129, 5130, 5131, 5132, 5133, 5134, 5135, 5136, 5137, 5138, 5139, 5140, 5141, 5142, 5143, 5144, 5145, 5146, 5147, 5148, 5149, 5150, 5151, 5152, 5153, 5154, 5155, 5156, 5157, 5158, 5159, 5160, 5161, 5162, 5163, 5164, 5165, 5166, 5167, 5168, 5169, 5170, 5171, 5172, 7741, 7742, 7743, 7744, 7745, 7746, 7747, 7748, 7749, 7750, 7751, 7752, 7753, 7754, 7755, 7756, 7757, 7758, 7759, 7760, 7761, 7762, 7763, 7764, 7765, 7766, 7767, 7768, 7769, 7770]}
    need(len(set(sample.values())-used)==92)
    used|=set(sample.values())
    rest_P-=92
    exp=[8517, 8519, 8520, 8521, 8522, 8537, 9812, 9813, 9814]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='3cf3627c981e87efc915c3a8003eb1f83d057ef83e5bce6f59c509f36e0e5022')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [7771, 7772, 7773, 7774, 7775, 7776, 7777, 7778, 7779, 7780, 7781, 7782, 7783, 7784, 7785, 7786, 7787, 7788, 7789, 7790, 7791, 7792, 7793, 7794, 7795, 7796, 7797, 7798, 7799, 7800, 7801, 7802, 7803, 7804, 7805, 7806, 7807, 7808, 7809, 7810, 7811, 7812, 7813, 7814, 7815, 7816, 7817, 7818, 7819, 7820, 7821, 7822, 7823, 7824, 7825, 7826, 7827, 7828, 7829, 7830, 7831, 7832, 7833, 7834, 7835, 7836, 7837, 7838, 7839, 7840, 7841, 7842, 7843, 7844, 7845, 7846, 7847, 7848, 7849, 7850, 7851, 7852, 7853, 7854, 7855, 7856, 7857, 7858, 7859, 7860, 7861, 7862, 7863, 7864, 7865, 7866, 7867, 7868, 7869, 7870, 7871, 7872, 7873, 7874, 7875]}
    need(len(set(sample.values())-used)==105)
    used|=set(sample.values())
    rest_P-=105
    exp=[9812, 9813, 9814, 9818]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='168b0d983ea070dad387182217b40f737616d666cf2960c24d855acfecac93f5')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [7876, 7877, 7878, 7879, 7880, 7881, 7882, 7883, 7884, 7885, 7886, 7887, 7888, 7889, 7890, 7891, 7892, 7893, 7894, 7895, 7896, 7897, 7898, 7899, 7900, 7901, 7902, 7903, 7904, 7905, 7906, 7907, 7908, 7909, 7910, 7911, 7912, 7913, 7914, 7915, 7916, 7917, 7918, 7919, 7920, 7921, 7922, 7923, 7924, 7925, 7926, 7927, 7928, 7929, 7930, 7931, 7932, 7933, 7934, 7935, 7936, 7937, 7938, 7939, 7940, 7941, 7942, 7943, 7944, 7945, 7946, 7947, 7948, 7949, 7950, 7951, 7952, 7953, 7954, 7955, 7956, 7957, 7958, 7959, 7960, 7961, 7962, 7963, 7964, 7965, 7966, 7967, 7968, 7969, 7970, 7971, 7972, 7973, 7974, 7975, 7976, 7977, 7978, 7979, 7980, 7981, 7982, 7983, 7984, 7985, 7986, 7987, 7988, 7989, 7990, 7991, 7992, 7993, 7994, 7995, 7996, 7997, 7998, 7999, 8000, 8001, 8002, 8003, 8004, 8005, 8006, 8007, 8008, 8009, 8010, 8011, 8012, 8013, 8014, 8015, 8016, 8017, 8018, 8019, 8020, 8021, 8022, 8023, 8024, 8025, 8026, 8027, 8028, 8029, 8030, 8031, 8032, 8033, 8034, 8035, 8036, 8037, 8038, 8039, 8040, 8041, 8042, 8043, 8044, 8045, 8046, 8047, 8048, 8049, 8050, 8051, 8052, 8053, 8054, 8055]}
    need(len(set(sample.values())-used)==180)
    used|=set(sample.values())
    rest_P-=180
    exp=[9813, 9817, 9818, 9819, 9820]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='8b390c6e550b00545af1e973e63ecf6f1fbafe69588d1915940999aab39a2e31')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [2348, 2353, 7659, 7660, 7661, 7662, 7663, 7664, 7665, 7666, 7667, 7668, 7669, 7670, 7671, 7672, 7673, 7674, 7675, 7676, 7677, 7678, 7679, 7680, 7693, 7694, 7695, 7696, 7697, 7698, 7699, 7700, 7701, 7702, 7703, 7704, 7705, 7706, 7707, 7708, 7709, 7710]}
    need(len(set(sample.values())-used)==42)
    used|=set(sample.values())
    rest_P-=42
    exp=[9438, 9441, 9443, 9450, 9473, 9510, 9511, 9515, 9517, 9549, 9551, 9597]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='ca383031ab8f95b4c87f36d19be4cbcfb177d603123e260addc2cd41ee2cbd72')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [7593, 7613, 7614, 7615, 7616, 7617, 7618, 7619, 7620, 7621, 7622, 7623, 7624, 7625, 7626, 7627, 7628, 7629, 7630, 7631, 7632, 7633]}
    need(len(set(sample.values())-used)==22)
    used|=set(sample.values())
    rest_P-=22
    exp=[9283, 9549]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='41b05f7121086ae39447de75d2653b96111f652b3cc8cd7d5c1eaa2d204a06b8')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [7634, 7640, 7641, 7642, 7643, 7644, 7645]}
    need(len(set(sample.values())-used)==7)
    used|=set(sample.values())
    rest_P-=7
    exp=[9295, 9296, 9305, 9306, 9311]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='24f9871c0d9b3bad5b48639753c6fcfb703e78eb730531562b98391ccb4a69d9')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [8431, 8434, 8435, 8436, 8437, 8440, 8443, 8444, 8445, 8446, 8449, 8452, 8453, 8454, 8455, 8461, 8462, 8465, 8466, 8469, 8470]}
    need(len(set(sample.values())-used)==18)
    used|=set(sample.values())
    rest_P-=18
    exp=[10495, 10498, 10499, 10500, 10501, 10507, 10502]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='3b25d76811cecfb0be1c59707032a62d83f0368bf290816df6e7545c3e198107')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [4974, 4975, 4976, 4977, 4978, 4979, 4980, 4981, 4982, 4983, 4984, 4985, 4986, 4987, 4988, 5081, 5082, 5083, 5084, 5085, 5086, 5087, 5088, 5089, 5090, 5091, 5092, 5093, 5094, 5095, 5096, 5097, 5098, 5099, 5100, 5101, 5102, 5103, 5104, 5105, 5106]}
    need(len(set(sample.values())-used)==23)
    used|=set(sample.values())
    rest_P-=23
    exp=[8477, 8480, 8489, 8483, 8484]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='bb986c28eab60a29a7dbf66afe65243f9311d41c5e1b71d6049e8e38280b404b')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [1241, 1243]}
    need(len(set(sample.values())-used)==2)
    used|=set(sample.values())
    rest_P-=2
    exp=[612, 613, 616, 617, 619, 620]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='6ebc1b524882513863246c6e374e8f8929015f983589ceb7e1541afcfc1a6fac')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    known_p={i:b for b,c,g,i,s,p,t in ordered if g=='P'}
    sample={'P'+str(i):known_p[i] for i in [10347, 10348, 10349, 1908, 1909, 2759, 2760, 2761, 2762, 4635, 4636, 4637, 4638, 4639, 4640, 4641, 4642, 4643]}
    need(len(set(sample.values())-used)==13)
    used|=set(sample.values())
    rest_P-=13
    exp=[100, 101, 103, 105, 106, 108, 109, 117, 120, 557, 559, 560, 561, 562, 81, 98, 99]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='19fdb63e7434a47c8d1023371f0455e6a1b9d97c03a58e3b9b0ccd1464915583')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [5194, 5195, 5196, 5197, 5368, 5369, 5370, 5371]}
    need(len(set(sample.values())-used)==8)
    used|=set(sample.values())
    rest_P-=8
    exp=[8835, 8836, 8841, 8844, 8845, 8848, 8849, 9104, 9108, 9117]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='afa6f751ab5c7dee4cde23c4f265e33553bbbd240b631edcc7c99922a444f365')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [8892, 8893, 8894]}
    need(len(set(sample.values())-used)==3)
    used|=set(sample.values())
    rest_P-=3
    exp=[1207, 1219, 1227, 1228, 1229, 1230]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='bcc4745fcb2a0d554bd6d7824c84dad36081e9a2972bb864696bee4649e61a39')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in []}
    need(len(set(sample.values())-used)==0)
    used|=set(sample.values())
    rest_P-=0
    exp=[12837, 12841, 12842, 12843, 12848, 12850, 12851, 12852, 12853]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='d41005cd4271b022c669ffd4c457a19790112db325b2ececa651a01bd5c6b0a4')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [5879, 5880, 5881, 5882, 5883, 5884, 5885, 5886, 5887, 5888, 5889, 5890, 5891, 5892, 5893, 5894, 5895, 5896, 5897, 5898, 5899, 5900, 5901, 5902, 5903, 5904, 5905, 5906, 5907, 5908, 5909, 5910, 5911, 5912, 5913, 5914, 5915, 5916, 5917, 5918, 5919, 5920, 5921, 5922, 5923, 5924, 5925, 5926, 5927, 5928, 5929, 5930, 5931, 5932, 5933, 5934, 5935, 5936, 5937, 5938, 5939, 5940, 5941, 5942, 5943, 5944, 5945, 5946, 5947, 5948, 5949, 5950, 5951, 5952, 5953, 5954, 5955, 5956, 5957, 5958, 5959, 5960, 5961, 5962, 5963, 5964, 5965, 5966, 5967, 5968, 5969, 5970, 5971, 5972, 5973, 5974, 5975, 5976]}
    need(len(set(sample.values())-used)==98)
    used|=set(sample.values())
    rest_P-=98
    exp=[9174, 9166, 9167, 9169]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='ef00bdb87601d4471fa48c05cb93ac220f306d2287b38747a3daa7c03dbc0bd1')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [8866, 8870, 8865, 8864, 8867, 8869, 8868, 1244, 8871]}
    need(len(set(sample.values())-used)==9)
    used|=set(sample.values())
    rest_P-=9
    exp=[13171, 13172, 13173, 13174]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='6a810f1acc1ed15d33f50e0eec6bf690e5c364a43a760bc7359ccb98c7d3812b')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i] for i in [5495, 5496, 5497, 5498, 5499, 5500, 5501, 5502, 5503, 5504, 5505, 5506, 5507, 5508, 5509, 5510, 5511, 5512, 5513, 5514, 5515, 5516, 5517, 5518, 5519, 5520, 5521, 5522, 5523, 5524, 5525, 5526, 5527, 5528, 5529, 5530, 5531, 5532, 5533, 5534, 5535, 5536, 5537, 5538, 5539, 5540, 5541, 5542, 5543, 5544, 5545, 5546, 5547, 5548, 5549, 5550, 5551, 5552, 5553, 5554, 5555, 5556, 5557, 5558, 5559, 5560, 5561, 5562, 5563, 5564, 5565, 5566, 5567, 5568, 5569, 5570, 5571, 5572, 5573, 5574, 5575, 5576, 5577, 5578, 5579, 5580, 5581, 5582, 5583, 5584, 5585, 5586, 5587, 5588, 5589, 5590, 5591, 5592, 5593, 5594, 5595, 5596, 5597, 5598, 5599, 5600, 5601, 5602, 5603, 5604, 5605, 5606, 5607, 5608, 5609, 5610, 5611, 5612, 5613, 5614, 5615, 5616, 5617, 5618, 5619, 5620, 5621, 5622, 5623, 5624, 5625, 5626, 5627, 5628, 5629, 5630, 5631, 5632, 5633, 5634, 5635, 5636, 5637, 5638, 5639, 5640, 5641, 5642, 5643, 5644, 5645, 5646, 5647, 5648, 5649, 5650, 5651, 5652, 5653, 5654, 5655, 5656, 5657, 5658, 5659, 5660, 5661, 5662, 5663, 5664, 5665, 5666, 5667, 5668, 5669, 5670, 5671, 5672, 5673, 5674, 5675, 5676, 5677, 5678, 5679, 5680, 5681]}
    need(len(set(sample.values())-used)==187)
    used|=set(sample.values())
    rest_P-=187
    exp=[9147, 9148, 9149, 9150, 9151]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='8436e172b51368f33be5e4fb18fc4186f3a855fe1a2a4cfc348b3699c1535139')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    known_p={i:b for b,c,g,i,s,p,t in ordered if g=='P'}
    sample={'P'+str(i):known_p[i] for i in [398, 2776, 2777, 2778, 2779, 2780, 8788, 8789, 8841, 8854, 8855, 8858, 8884, 10141, 10142, 10143, 10144, 10145, 10146, 10147, 10148, 10149, 10150, 10151, 10152, 10153, 10154, 10155, 10156, 10157, 10158, 10159, 10160, 10161, 10162, 10163, 10164, 10165, 10166, 10167, 10168, 10169]}
    need(len(set(sample.values())-used)==33)
    used|=set(sample.values())
    rest_P-=33
    exp=[579, 582, 584, 586, 592, 594, 4176, 11361, 11367, 12753]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i] for i in exp})
    need(sha(pack(sample))=='af0a99e6667b0d68aaea6187b6c1e110f0cae7c3415cc09c2225d030c53b881e')
    added={rmap[i] for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    known_p={i:b for b,c,g,i,s,p,t in ordered if g=='P'}
    sample={'P'+str(i):known_p[i]for i in [10417, 10418, 10512]}
    need(len(set(sample.values())-used)==3)
    used|=set(sample.values())
    rest_P-=3
    exp=[10540, 10541, 10542, 10543, 10544]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    sources={'S0': '50549aaa7538efebec121013c3d9b18ca50197ea', 'S1': '1532a6bbd4850acb37c0a0264036b419bac3d3bb', 'S2': 'ac98857e9d1fa445d60df5b349fa0e4c5aba20f8', 'S3': '8c422d2d5aaeb7ddb6404b16933e2c8cad5570b8', 'S4': 'b040d3eba90b438cf6203923f4c6fdca9b40a345', 'S5': '7291be70c817930877abcb1d21211b70f99b0b95', 'S6': '67507e06b8226e772829e11b8017d7a46c901092', 'S7': '119cd1af2a37345d3b124d295419bab91e316215', 'S8': 'a13db86526d395af7ca8db3b32ca39d5f3d15577'}
    need(set(sources.values())<=used)
    sample.update(sources)
    need(sha(pack(sample))=='63919cd92b68663301e857ace346e04559b7faa50b29ecbc5b85bc9d1c09cfac')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [5682, 5683, 5684, 5685, 5686, 5687, 5688, 5689, 5690, 5691, 5692, 5693, 5694, 5695, 5696, 5697, 5698, 5699, 5700, 5701, 5702, 5703, 5704, 5705, 5706, 5707, 5708, 5709, 5710, 5711, 5712, 5713, 5714, 5715, 5716, 5717, 5718, 5719, 5720, 5721, 5722, 5723, 5724, 5725, 5726, 5727, 5728, 5729, 5730, 5731, 5732, 5733, 5734, 5735, 5736, 5737, 5738, 5739, 5740, 5741, 5742, 5743, 5744, 5745, 5746, 5747, 5748, 5749, 5750, 5751, 5752, 5753, 5754, 5755, 5756, 5757, 5758, 5759, 5760, 5761, 5762, 5763, 5764, 5765, 5766, 5767, 5768, 5769, 5770, 5771, 5772, 5773, 5774, 5775, 5776, 5777, 5778, 5779, 5780, 5781, 5782, 5783, 5784, 5785, 5786, 5787, 5788, 5789, 5790, 5791, 5792, 5793, 5794, 5795, 5796, 5797, 5798, 5799, 5800, 5801, 5802, 5803, 5804, 5805, 5806, 5807, 5808, 5809, 5810, 5811, 5812, 5813, 5814, 5815, 5816, 5817, 5818, 5819, 5820, 5821, 5822, 5823, 5824, 5825, 5826, 5827, 5828, 5829, 5830, 5831, 5832, 5833, 5834, 5835, 5836, 5837, 5838, 5839, 5840, 5841, 5842, 5843, 5844, 5845, 5846, 5847, 5848, 5849, 5850, 5851, 5852, 5853, 5854, 5855, 5856, 5857, 5858, 5859, 5860, 5861, 5862, 5863, 5864, 5865, 5866, 5867, 5868, 5869, 5870, 5871, 5872, 5873, 5874, 5875, 5876, 5877, 5878, 6862, 6863, 6864, 6865, 6866, 6867, 6868, 6869, 6870, 6871, 6872, 6873, 6874, 6875, 6876, 6877, 6878, 6879, 6880, 6881, 6882, 6883, 6884, 6885, 6886, 6887, 6888, 6889, 6890, 6891, 6892, 6893, 6894, 6895, 6896, 6897, 6898, 6899, 6900, 6901, 6902, 6903, 6904, 6905, 6906, 6907, 6908, 6909, 6910, 6911, 6912, 6913, 6914, 6915, 6916, 6917, 6918, 6919, 6920, 6921, 6922, 6923, 6924, 6925, 6926, 6927, 6928, 6929, 6930, 6931, 6932, 6933, 6934, 6935, 6936, 6937, 6938, 6939, 6940, 6941, 6942, 6943, 6944, 6945, 6946, 6947, 6948, 6949, 6950, 6951, 6952, 6953, 6954, 6955, 6956, 6957, 6958, 6959, 6960, 6961, 6962, 6963, 6964, 6965, 6966, 6967, 6968, 6969, 6970, 6971, 6972, 6973, 6974, 6975, 6976, 6977, 6978, 6979, 6980, 6981, 6982, 6983, 6984, 6985, 6986, 6987, 6988, 6989, 6990, 6991, 6992, 6993, 6994, 6995, 6996, 6997, 6998, 6999, 7000, 7001, 7002, 7003, 7004, 7005, 7006, 7007, 7008, 7009, 7010, 7011, 7012, 7013, 7014, 7015, 7016, 7017, 7018, 7019, 7020, 7021, 7022, 7023, 7024, 7025, 7026, 7027, 7028, 7029, 7030, 7031, 7032, 7033, 7034, 7035, 7036, 7037, 7038, 7039, 7040, 7041, 7042, 7043, 7044, 7045, 7046, 7047, 7048, 7049, 7050, 7051, 7052, 7053, 7054, 7055, 7056, 7057, 7058, 7059, 7060]}
    need(len(set(sample.values())-used)==396)
    used|=set(sample.values())
    rest_P-=396
    exp=[9161, 9162, 9163, 9164, 9166, 9167, 9169, 9170]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='1a55c9d31c3ecff93027c790063f2eceebf327f2a38ac3310830f7ea01f08c3d')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [8843, 8856]}
    need(len(set(sample.values())-used)==2)
    used|=set(sample.values())
    rest_P-=2
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='06a66682cbff3491820a08d0c09391421842dbc5b4ce432882323e912b3879c6')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [10471, 10512]}
    need(len(set(sample.values())-used)==1)
    used|=set(sample.values())
    rest_P-=1
    exp=[10536]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='e7802fc0365f6ed5544c54dcece2f689df7a10ed217b64ee4a862a3f67c853d7')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [1805, 2269, 2270, 2271, 2741, 2744, 2781, 2782, 2783, 2785]}
    need(len(set(sample.values())-used)==10)
    used|=set(sample.values())
    rest_P-=10
    exp=[9972, 11048, 12077, 14050, 14211, 17384, 17571]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='09cc682aa55d1709acd42570f954c4a7931866d414fff0895e06665449ab0a0d')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [5977, 5978, 5979, 5980, 5981, 5982, 5983, 5984, 5985, 5986, 5987, 5988, 5989, 5990, 5991, 5992, 5993, 5994, 5995, 5996, 5997, 5998, 5999, 6000, 6001, 6002, 6003, 6004, 6005, 6006, 6007, 6008, 6009, 6010, 6011, 6012, 6013, 6014, 6015, 6016, 6017, 6018, 6019, 6020, 6021, 6022, 6023, 6024, 6025, 6026, 6027, 6028, 6029, 6030, 6031, 6032, 6033, 6034, 6035, 6036, 6037, 6038, 6039, 6040, 6041, 6042, 6043, 6044, 6045, 6046, 6047, 6048, 6049, 6050, 6051, 6052, 6053, 6054, 6055, 6056, 6057, 6058, 6059, 6060, 6061, 6062, 6063, 6064, 6065, 6066, 6067, 6068, 6069, 6070, 6071, 6072, 6073, 6074, 6075, 6076, 6077, 6078, 6079, 6080, 6081, 6082, 6083, 6084, 6085, 6086, 6087, 6088, 6089, 6090, 6091, 6092, 6093, 6094, 6095, 6096, 6097, 6098, 6099, 6100, 6101, 6102, 6103, 6104, 6105, 6106, 6107, 6108, 6109, 6110, 6111, 6112, 6113, 6114, 6115, 6116, 6117, 6118, 6119, 6120, 6121, 6122, 6123, 6124, 6125, 6126, 6127, 6128, 6129, 6130, 6131, 6132, 6133, 6134, 6135, 6136, 6137, 6138, 6139, 6140, 6141, 6142, 6143, 6144, 6145, 6146, 6147, 6148, 6149, 6150, 6151, 6152, 6153, 6154, 6155, 6156, 6157, 6158, 6159, 6160, 6161, 6162, 6163, 6164, 6165, 6166, 6167, 6168, 6169, 6170, 6171, 6172, 6173, 6174, 6175, 6176, 6177, 6178, 6179, 6180, 6181, 6182, 6183, 6184, 6185, 6186, 6187, 6188, 6189, 6190, 6191, 6192, 6193, 6194, 6195, 6196, 6197, 6198, 6199, 6200, 6201, 6202, 6203, 6204, 6205, 6206, 6207, 6208, 6209, 6210, 6211, 6212, 6213, 6214, 6215, 6216, 6217, 6218, 6219, 6220, 6221, 6222, 6223, 6224, 6225, 6226, 6227, 6228, 6229, 6230, 6231, 6232, 6233, 6234, 6235, 6236, 6237, 6238, 6239, 6240, 6241, 6242, 6243, 6244, 6245, 6246, 6247, 6248, 6249, 6250, 6251, 6252, 6253, 6254, 6255, 6256, 6257, 6258, 6259, 6260, 6261, 6262, 6263, 6264, 6265, 6266, 6267, 6268, 6269, 6270, 6271, 6272, 6273, 6274, 6275, 6276, 6277, 6278, 6279, 6280, 6281, 6282, 6283, 6284, 6285, 6286, 6287, 6288, 6289, 6290, 6291, 6292, 6293, 6294, 6295, 6296, 6297, 6298, 6299, 6300, 6301, 6302, 6303, 6304, 6305, 6306, 6307, 6308, 6309, 6310, 6311, 6312, 6313, 6314, 6315, 6316, 6317, 6318, 6319, 6320, 6321, 6322, 6323, 6324, 6325, 6326, 6327, 6328, 6329, 6330, 6331, 6332, 6333, 6334, 6335, 6336, 6337, 6338, 6339, 6340, 6341, 6342, 6343, 6344, 6345, 6346, 6347, 6348, 6349, 6350, 6351, 6352, 6353, 6354, 6355, 6356, 6357, 6358, 6359, 6360, 6361, 6362, 6363, 6364, 6365, 6366, 6367, 6368, 6369, 6370, 6371, 6372, 6373, 6374, 6375, 6376, 6377, 6378, 6379, 6380, 6381, 6382, 6383, 6384, 6385, 6386, 6387, 6388, 6389, 6390, 6391, 6392, 6393, 6394, 6395, 6396, 6397, 6398, 6399, 6400, 6401, 6402, 6403, 6404, 6405, 6406, 6407, 6408, 6409, 6410, 6411, 6412, 6413, 6414, 6415, 6416, 6417, 6418, 6419, 6420, 6421, 6422, 6423, 6424, 6425, 6426, 6427, 6428, 6429, 6430, 6431, 6432, 6433, 6434, 6435, 6436, 6437, 6438, 6439, 6440, 6441, 6442, 6443, 6444, 6445, 6446, 6447, 6448, 6449, 6450, 6451, 6452, 6453, 6454, 6455, 6456, 6457, 6458, 6459, 6460, 6461, 6462, 6463, 6464, 6465, 6466, 6467, 6468, 6469, 6470, 6471, 6472, 6473, 6474, 6475, 6476, 6477, 6478, 6479, 6480, 6481, 6482, 6483, 6484, 6485, 6486, 6487, 6488, 6489, 6490, 6491, 6492, 6493, 6494, 6495, 6496, 6497, 6498, 6499, 6500, 6501, 6502, 6503, 6504, 6505, 6506, 6507, 6508, 6509, 6510, 6511, 6512, 6513, 6514, 6515, 6516, 6517, 6518, 6519, 6520, 6521, 6522, 6523, 6524, 6525, 6526, 6527, 6528, 6529, 6530, 6531, 6532, 6533, 6534, 6535, 6536, 6537, 6538, 6539, 6540, 6541, 6542, 6543, 6544, 6545, 6546, 6547, 6548, 6549, 6550, 6551, 6552, 6553, 6554, 6555, 6556, 6557, 6558, 6559, 6560, 6561, 6562, 6563, 6564, 6565, 6566, 6567, 6568, 6569, 6570, 6571, 6572, 6573, 6574, 6575, 6576, 6577, 6578, 6579, 6580, 6581, 6582, 6583, 6584, 6585, 6586, 6587, 6588, 6589, 6590, 6591, 6592, 6593, 6594, 6595, 6596, 6597, 6598, 6599, 6600, 6601, 6602, 6603, 6604, 6605, 6606, 6607, 6608, 6609, 6610, 6611, 6612, 6613, 6614, 6615, 6616, 6617, 6618, 6619, 6620, 6621, 6622, 6623, 6624, 6625, 6626, 6627, 6628, 6629, 6630, 6631, 6632, 6633, 6634, 6635, 6636, 6637, 6638, 6639, 6640, 6641, 6642, 6643, 6644, 6645, 6646, 6647, 6648, 6649, 6650, 6651, 6652, 6653, 6654, 6655, 6656, 6657, 6658, 6659, 6660, 6661, 6662, 6663, 6664, 6665, 6666, 6667, 6668, 6669, 6670, 6671, 6672, 6673, 6674, 6675, 6676, 6677, 6678, 6679, 6680, 6681, 6682, 6683, 6684, 6685, 6686, 6687, 6688, 6689, 6690, 6691, 6692, 6693, 6694, 6695, 6696, 6697, 6698, 6699, 6700, 6701, 6702, 6703, 6704, 6705, 6706, 6707, 6708, 6709, 6710, 6711, 6712, 6713, 6714, 6715, 6716, 6717, 6718, 6719, 6720, 6721, 6722, 6723, 6724, 6725, 6726, 6727, 6728, 6729, 6730, 6731, 6732, 6733, 6734, 6735, 6736, 6737, 6738, 6739, 6740, 6741, 6742, 6743, 6744, 6745, 6746, 6747, 6748, 6749, 6750, 6751, 6752, 6753, 6754, 6755, 6756, 6757, 6758, 6759, 6760, 6761, 6762, 6763, 6764, 6765, 6766, 6767, 6768, 6769, 6770, 6771, 6772, 6773, 6774, 6775, 6776, 6777, 6778, 6779, 6780, 6781, 6782, 6783, 6784, 6785, 6786, 6787, 6788, 6789, 6790, 6791, 6792, 6793, 6794, 6795, 6796, 6797, 6798, 6799, 6800, 6801, 6802, 6803, 6804, 6805, 6806, 6807, 6808, 6809, 6810, 6811, 6812, 6813, 6814, 6815, 6816, 6817, 6818, 6819, 6820, 6821, 6822, 6823, 6824, 6825, 6826, 6827, 6828, 6829, 6830, 6831, 6832, 6833, 6834, 6835, 6836, 6837, 6838, 6839, 6840, 6841, 6842, 6843, 6844, 6845, 6846, 6847, 6848, 6849, 6850, 6851, 6852, 6853, 6854, 6855, 6856, 6857, 6858, 6859, 6860, 6861, 7061, 7062, 7063, 7064, 7065, 7066, 7067, 7068, 7069, 7070, 7071, 7072, 7073, 7074, 7075, 7076, 7077, 7078, 7079, 7080, 7081, 7082, 7083, 7084, 7085, 7086, 7087, 7088, 7089, 7090, 7091, 7092, 7093, 7094, 7095, 7096, 7097, 7098, 7099, 7100, 7101, 7102, 7103, 7104, 7105, 7106, 7107, 7108, 7109, 7110, 7111, 7112, 7113, 7114, 7115, 7116, 7117, 7118, 7119, 7120, 7121, 7122, 7123, 7124, 7125, 7126, 7127, 7128, 7129, 7130, 7131, 7132, 7133, 7134, 7135, 7136, 7137, 7138, 7139, 7140, 7141, 7142, 7143, 7144, 7145, 7146, 7147, 7148, 7149, 7150, 7151, 7152, 7153, 7154, 7155, 7156, 7157, 7158, 7159, 7160, 7161, 7162, 7163, 7164, 7165, 7166, 7167, 7168, 7169, 7170, 7171, 7172, 7173, 7174, 7175, 7176, 7177, 7178, 7179, 7180, 7181, 7182, 7183, 7184, 7185, 7186, 7187, 7188, 7189, 7190, 7191, 7192, 7193, 7194, 7195, 7196, 7197, 7198, 7199, 7200, 7201, 7202, 7203, 7204, 7205, 7206, 7207, 7208, 7209, 7210, 7211, 7212, 7213, 7214, 7215, 7216, 7217, 7218, 7219, 7220, 7221, 7222, 7223, 7224, 7225, 7226, 7227, 7228, 7229, 7230, 7231, 7232, 7233, 7234, 7235, 7236, 7237, 7238, 7239, 7240, 7241, 7242, 7243, 7244, 7245, 7246, 7247, 7248, 7249, 7250, 7251, 7252, 7253, 7254, 7255, 7256, 7257, 7258, 7259, 7260, 7261, 7262, 7263, 7264, 7265, 7266, 7267, 7268, 7269, 7270, 7271, 7272, 7273, 7274, 7275, 7276, 7277, 7278, 7279, 7280, 7281, 7282, 7283, 7284, 7285, 7286, 7287, 7288, 7289, 7290, 7291, 7292, 7293, 7294, 7295, 7296, 7297, 7298, 7299, 7300, 7301, 7302, 7303, 7304, 7305, 7306, 7307, 7308, 7309, 7310, 7311, 7312, 7313, 7314, 7315, 7316, 7317, 7318, 7319, 7320, 7321, 7322, 7323, 7324, 7325, 7326, 7327, 7328, 7329, 7330, 7331, 7332, 7333, 7334, 7335, 7336, 7337, 7338, 7339, 7340, 7341, 7342, 7343, 7344, 7345, 7346, 7347, 7348, 7349, 7350, 7351, 7352, 7353, 7354, 7355, 7356, 7357, 7358, 7359, 7360, 7361, 7362, 7363, 7364, 7365, 7366, 7367, 7368, 7369, 7370, 7371, 7372, 7373, 7374, 7375, 7376, 7377, 7378, 7379, 7380, 7381, 7382, 7383, 7384, 7385, 7386, 7387, 7388, 7389, 7390, 7391, 7392, 7393, 7394, 7395, 7396, 7397, 7398, 7399, 7400, 7401, 7402, 7403, 7404, 7405, 7406, 7407, 7408, 7409, 7410, 7411, 7412, 7413, 7414, 7415, 7416, 7417, 7418, 7419, 7420, 7421, 7422, 7423, 7424, 7425, 7426, 7427, 7428, 7429, 7430, 7431, 7432, 7433, 7434, 7435, 7436, 7437, 7438, 7439, 7440, 7441, 7442, 7443, 7444, 7445, 7446, 7447, 7448, 7449, 7450, 7451, 7452, 7453, 7454, 7455, 7456, 7457, 7458, 7459, 7460]}
    need(len(set(sample.values())-used)==1285)
    used|=set(sample.values())
    rest_P-=1285
    exp=[9175, 9176, 9177]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='73aba8946af7ba87cfb760a4189b1f4dcde5b8fa66c0ed1eb5c965226bc499e2')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [250, 478, 479]}
    need(len(set(sample.values())-used)==3)
    used|=set(sample.values())
    rest_P-=3
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='9d07c7ea694bdd8b39c5a1671c4cb079b88dd240238690aba46290d91643d6cb')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [1222, 1223, 1224, 1225, 1226, 1227, 1228, 1229, 1230, 1231, 1232, 1233, 1234, 1235, 1236, 1237, 1242, 8412, 8413]}
    need(len(set(sample.values())-used)==19)
    used|=set(sample.values())
    rest_P-=19
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='d074be103c299b259fc0c6e66a68b675bab7407da60e1c92fe4fa9b1006cf09f')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [981, 982, 983, 984, 985, 986, 987, 988, 989, 990, 991, 992, 993, 994, 995, 996, 997, 998, 999, 1000, 1001, 1002, 1003, 1004, 1005, 1006, 1007, 1008, 1009, 1010, 1011, 1012, 1013, 1014, 1015, 1016, 1017, 1018, 1019, 1020, 1021, 1022, 1023, 1024, 1025, 1026, 1027, 1028, 1029, 1030, 1031, 1032, 1033, 1034, 1035, 1036, 1037, 1038, 1039, 1040, 1041, 1042, 1043, 1044, 1045, 1046, 1047, 1048, 1049, 1050, 1051, 1052, 1053, 1054, 1055, 1056, 1057, 1058, 1059, 1060, 1061, 1062, 1063, 1064, 1065, 1066, 1067, 1068, 1069, 1070, 1071, 1072, 1073, 1074, 1075, 1076, 1077, 1078, 1079, 1080, 1081, 1082, 1083, 1084, 1085, 1086, 1087, 1088, 1089, 1090, 1091, 1092, 1093, 1094, 1095, 1096, 1097, 1098, 1099, 1100, 1101, 1102, 1206, 1207, 1208, 1209, 1210, 1211, 1212, 1213, 1214, 1215, 1249, 1250, 1251, 1252, 1253, 1254, 1255, 1256, 1257, 1258, 1259, 1260, 1261, 1262, 1263, 1264, 1265, 1266, 1267, 1268, 1275, 1276, 1277, 1278, 1279, 1280, 1281, 1282, 1283, 1284, 3426, 3427, 3428, 3429, 3430, 3431, 3432, 3433, 3434, 3435, 3436, 3437, 3438, 3439, 3440, 3441, 3442, 3443, 3444, 3445, 3446, 3447, 3448, 3449, 3450, 3451, 3452, 3453, 3454, 3455, 3456, 3457, 3458, 3459, 3460, 3461, 3462, 3463, 3464, 3465, 3466, 3467, 3468, 3469, 3470, 3471, 3472, 3473, 3474, 3475, 3476, 3477, 3478, 3479, 3480, 3481, 3482, 3483, 3484, 3485, 3486, 3487, 3488, 3489, 3490, 3491, 3492, 3493, 3494, 3495, 3496, 3497, 3498, 3499, 3500, 3501, 3502, 3503, 3504, 3505, 3506, 3507, 3508, 3509, 3510, 3511, 3512, 3513, 3514, 3515, 3516, 3517, 3518, 3519, 3520, 3521, 3522, 3523, 3524, 3525, 3526, 3529, 3530, 3531, 3532, 3533, 3534, 3535, 3536, 3537, 3538, 3539, 3540, 3541, 3542, 3543, 3544, 3545, 3546, 3547, 3548, 3549, 3550, 3551, 3552, 3553, 3554, 3555, 3556, 3557, 3558, 3559, 3560, 3561, 3562, 3563, 3564, 3565, 3566, 3567, 3568, 3569, 3570, 3571, 3572, 3573, 3574, 3575, 3576, 3577, 3578, 3579, 3580, 3581, 3582, 3583, 3584, 3585, 3586, 3587, 3588, 3589, 3590, 3591, 3592, 3593, 3594, 3595, 3596, 3597, 3598, 3599, 3600, 3601, 3602, 3603, 3604, 3605, 3606, 3607, 3608, 3609, 3610, 3611, 3612, 3613, 3614, 3615, 3616, 3617, 3618, 3619, 3620, 3621, 3622, 3623, 3624, 3625, 3626, 3627, 3628, 3629, 3630, 3631, 3632, 3633, 3634, 3635, 3636, 3637, 3638, 3639, 3640, 3641, 3642, 3643, 3644, 3645, 3646, 3647, 3648, 3649, 3650, 3651, 3652, 3653, 3654, 3655, 3656, 3657, 3658, 3659, 3660, 3661, 3662, 3663, 3664, 3665, 3666, 3667, 3668, 3669, 3670, 3671, 3672, 3673, 3674, 3675, 3676, 3677, 3678, 3679, 3680, 3681, 3682, 3683, 3684, 3685, 3686, 3687, 3688, 3689, 3690, 3691, 3692, 3693, 3694, 3695, 3696, 3697, 3698, 3699, 3700, 3701, 3702, 3703, 3704, 3705, 3706, 3707, 3708, 3709, 3710, 3711, 3712, 3713, 3714, 3715, 3716, 3717, 3718, 3719, 3720, 3721, 3722, 3723, 3724, 3725, 3726, 3727, 3728, 3729, 3730, 3731, 3732, 3733, 3734, 3735, 3736, 3737, 3738, 3739, 3740, 3741, 3742, 3743, 3744, 3745, 3746, 3747, 3748, 3749, 3750, 3751, 3752, 3753, 3754, 3755, 3756, 3757, 3758, 3759, 3760, 3761, 3762, 3763, 3764, 3765, 3766, 3767, 3768, 3769, 3770, 3771, 3772, 3773, 3774, 3775, 3776, 3777, 3778, 3779, 3780, 3781, 3782, 3783, 3784, 3785, 3786, 3787, 3788, 3789, 3790, 3791, 3792, 3793, 3794, 3795, 3796, 3797, 3798, 3799, 3800, 3801, 3802, 3803, 3804, 3805, 3806, 3807, 3808, 3809, 3810, 3811, 3812, 3813, 3814, 3815, 3816, 3817, 3818, 3819, 3820, 3821, 3822, 3823, 3824, 3825, 3826, 3827, 3828, 3829, 3830, 3831, 3832, 3833, 3834, 3835, 3836, 8694, 8695, 8696, 8697, 8698, 8699, 8700, 8701, 8702, 8703, 8704, 8705, 8706, 8707, 8708, 8709, 8710, 8711, 8712, 8713, 8714, 8715, 8716, 8717, 8718, 8719, 8720, 8721, 8722, 8723, 8724, 8725, 8726, 8727, 8728, 8729, 8730, 8731, 8732, 8733, 8734, 8735, 8736, 8737, 8738, 8739, 8740, 8741, 8742, 8743, 8744]}
    need(len(set(sample.values())-used)==622)
    used|=set(sample.values())
    rest_P-=622
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='7cb205bffcd0de03e60d5b8ba9b43858b883be1595cebdd4d7e80e9829c194a6')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [276, 277, 278, 279, 280, 281, 282, 283, 284, 285, 286, 287, 288, 289, 290, 291, 292, 293, 294, 295, 296, 297, 298, 299, 300, 301, 302, 303, 304, 305, 306, 307, 308, 309, 310, 311, 312, 313, 314, 315, 316, 317, 318, 319, 320, 321, 322, 323, 324, 325, 326, 327, 328, 329, 330, 331, 332, 333, 334, 335, 336, 337, 338, 339, 340, 341, 342, 343, 344, 345, 346, 347, 348, 349, 350, 351, 352, 353, 354, 355, 356, 357, 358, 359, 360, 361, 362, 363, 364, 365, 366, 367, 368, 369, 370, 371, 372, 373, 374, 375, 376, 377, 378, 1806, 1807, 1808, 1809, 1810, 1811, 1812, 1813, 1814, 1815, 1816, 1817, 1818, 1819, 1820, 1821, 1822, 1823, 1824, 1825, 1826, 1827, 1828, 1829, 1830, 1831, 1832, 1833, 1834, 1835, 1836, 1837, 1838, 1839, 1840, 1841, 1842, 1843, 1844, 1845, 1846, 1847, 1848, 1849, 1850, 1851, 1852, 1853, 1854, 1855, 1856, 1857, 1858, 1859, 1860, 1861, 1862, 1863, 1864, 1865, 1866, 1867, 1868, 1869, 1870, 1871, 1872, 1873, 1874, 1875, 1876, 1877, 1878, 1879, 1880, 1881, 1882, 1883, 1884, 1885, 1886, 1887, 1888, 1889, 1890, 1891, 1892, 1893, 1894, 1895, 1896]}
    need(len(set(sample.values())-used)==194)
    used|=set(sample.values())
    rest_P-=194
    exp=[10342, 10343, 10344, 10345, 10346, 10347, 10348, 10349, 10350, 10351, 10352, 10353, 10354, 10355, 10356, 10357, 10358, 10359, 10360, 10361, 10362, 10363, 10364, 10365, 10366, 10367, 10368, 10369, 10370, 10371, 10372, 10373, 10374, 10375, 10376, 10377]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='0d41981c65b60efda1f3a06299b8afce08bcf7794d500178395fe2ccc7b7f394')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [1309, 1310, 2236, 2237, 2238, 2564, 2566, 2568, 2570, 2572, 2574, 2576, 2578, 2580, 2582, 2584, 2586, 2588, 2590, 2592, 2594, 2596, 2598, 2600, 2602, 2604, 2606, 2608, 2610, 2641, 2643, 2645, 2647, 2649, 2651, 2653, 2655, 2657, 2659, 2661, 2663]}
    need(len(set(sample.values())-used)==41)
    used|=set(sample.values())
    rest_P-=41
    exp=[10191, 10192, 10193, 12169]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='c55dc58a5541aa3a62d91b7236baa316ef7bec3b50fa61366581162d426e4bcb')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [3010, 3011, 3012, 3013, 3014, 3015, 3016, 3017, 3018, 3019, 3020, 3021, 3022, 3023, 3024, 3025, 3026, 3027, 3028, 3029, 3030, 3031, 3032, 3033, 3034, 3035, 3036, 3037, 3038, 3039, 3040, 3041, 3042, 3043, 3044, 3045, 3046, 3047, 3048, 3049, 3050, 3051, 3052, 3053, 3054, 3055, 3056, 3057, 3058, 3059, 3060, 3061, 3062, 3063, 3064, 3065, 3066, 3067, 3068, 3069, 3070, 3071, 3072, 3073, 3074, 3075, 3076, 3077, 3078, 3079, 3080, 3081, 3082, 3083, 3084, 3085, 3086, 3087, 3088, 3089, 3090, 3091, 3092, 3093, 3094, 3095, 3096, 3097, 3098, 3099, 3100, 3101, 3102, 3103, 3104, 3105, 3106, 3107, 3108, 3109, 3110, 3111, 3112, 3113, 3114, 3115, 3116, 3117, 3118, 3119, 3120, 3121, 3122, 3123, 3124, 3125, 3126, 3127, 3128, 3129, 3130, 3131, 3132, 3133, 3134, 3135, 3136, 3137, 3138, 3139, 3140, 3141, 3142, 3143, 3144, 3145, 3146, 3147, 3148, 3149, 3150, 3151, 3152, 3153, 3154, 3155, 3156, 3233, 3234, 3235, 3236, 3237, 3238, 3239, 3240, 3241, 3242, 3243, 3244, 3245, 3246, 3247, 3248, 3249, 3250, 3251, 3252, 3253, 3254, 3255, 3256, 3257, 3258, 3259, 3260, 3261, 3262, 3263, 3264, 3265, 3266, 3267, 3268, 3269, 3270, 3271, 3272, 3273, 3274, 3275, 3276, 3277, 3278, 3279, 3280, 3281, 3282, 3283, 3284, 3285, 3286, 3287, 3288, 3289, 3290, 3291, 3292, 3293, 3294, 3295, 3296, 3297, 3298, 3299, 3300, 3301, 3302, 3303, 3304, 3305, 3306, 3307, 3308, 3309, 3310, 3311, 3312, 3313, 3314, 3315, 3316, 3317, 3318, 3319, 3320, 3321, 3322, 3323, 3324, 3325, 3326, 3327, 3328, 3329, 3330, 3331, 3332, 3333, 3334, 3335, 3336, 3337, 3338, 3339, 3861, 3862, 3863, 3864, 3865, 3866, 3867, 3868, 3869, 3870, 3871, 3872, 3873, 3874, 3875, 3876, 3877, 3878, 3879, 3880, 3881, 3882, 3883, 3884, 3885, 3886, 3887, 3888, 3889, 3890, 3891, 3892, 3893, 3894, 3895, 3896, 3897, 3898, 3899, 3900, 3901, 3902, 3903, 3904, 3905, 3906, 3907, 3908, 3909, 3910, 3911, 3912, 3913, 3914, 3915, 3916, 3917, 3918, 3919, 3983, 3984, 3985, 3986, 3987, 3988, 3989, 3990, 3991, 3992, 3993, 3994, 3995, 3996, 3997, 3998, 3999, 4000, 4001, 4002, 4003, 4004, 4005, 4006, 4007, 4008, 4009, 4010, 4011, 4012, 4013, 4014, 4015, 4016, 4017, 4106, 4107, 4108, 4109, 4110, 4111, 4112, 4113, 4114, 4115, 4116, 4117, 4118, 4119, 4120, 4121, 4122, 4123, 4124, 4125, 4126, 4127, 4128, 4129, 4130, 4131, 4132, 4133, 4134, 4135, 4136, 4137, 4138, 4139, 4140, 4141, 4142, 4143, 4144, 4145, 4146, 4147, 4148, 4149, 4150, 4151, 4152, 4153, 4154, 4155, 4156, 4157, 4158, 4159, 4160, 4161, 4162, 5238, 5239, 5240, 5241, 5242, 5243, 5244, 5245, 5246, 5247, 5248, 5249, 5250, 5251, 5252, 5253, 5254, 5255, 5256, 5257, 5258, 5259, 5260, 5261, 5262, 5263, 5264, 5265, 5266, 5267, 5268, 5269, 5270, 5271, 5272, 5273, 5274, 5275, 5276, 5277, 5278, 5279, 5280, 5281, 5311, 5313, 5314, 5315, 5316, 5317, 5318, 5319, 5320, 5321, 5322, 5323, 5324, 5325, 5326, 5327, 5328, 5329, 5330, 5331, 5332, 5333, 5334, 5335, 5336, 5337, 5338, 5339, 5340, 5341, 5342, 5343, 5344, 5345, 5346, 5348, 5349, 5350, 5351, 5352, 5353, 5354, 5355, 5356, 5357, 5358, 5359, 5360, 5361, 5362, 5363, 5364, 5365, 5366, 5367, 7723, 7724, 7725, 7726, 7727, 7728, 7729, 7730, 7731, 7732, 7733, 7734, 7735, 7736, 7737, 7738, 7739, 7740, 8237, 8238, 8239, 8240, 8241, 8242, 8243, 8244, 8245, 8246, 8247, 8248, 8249, 8250, 8251, 8252, 8253, 8254, 8255, 8256, 8257, 8258, 8259, 8260, 8261, 8262, 8263, 8264, 8265, 8266, 8267, 8268, 8269, 8270, 8271, 8272, 8273, 8274, 8275, 8276, 8277, 8278, 8279, 8280, 8281, 8282, 8283, 8284, 8285, 8286, 8287, 8288, 8289, 8290, 8291, 8292, 8293, 8294, 8295, 8296, 8297, 8298, 8299, 8300, 8301, 8302, 8303, 8304, 8305, 8306, 8307, 8308, 8309, 8310, 8311, 8312, 8313, 8314, 8315, 8316, 8317, 8318, 8319, 8320, 8321, 8322, 8323, 8324, 8325, 8326, 8327, 8328, 8329, 8330, 8331, 8332, 8333, 8334, 8335, 8336, 8337, 8338, 8339, 8340, 8341, 8342, 8343, 8344, 8345, 8346, 8347, 8348, 8349, 8350, 8351, 8352, 8353, 8354, 8355, 8356, 8357, 8358, 8359, 8360, 8361, 8362, 8363, 8364, 8365, 8366, 8367, 8368, 8369, 8370, 8371, 8372, 8373, 8374, 8375, 8376, 8377, 8378, 8379, 8380, 8381, 8382, 8383, 8384, 8385, 8386, 8387, 8388, 8389, 8390, 8391, 8392, 8393, 8394, 8395, 8396, 8397, 8398, 8399, 8400, 8401, 8402, 8403, 8404, 8405, 8406, 8407, 8408, 8409, 8410, 8411, 8498, 8499, 8500, 8501, 8502, 8503, 8504, 8505, 8506, 8676, 8677, 8678, 8679, 8680, 8681, 8682, 8683, 8684, 8685, 8686, 8687, 8688, 8689, 8690, 8691, 8692, 8693, 9183, 9184, 9185, 9186, 9187, 9188, 9189, 9190, 9191, 9192, 9193, 9194, 9195, 9196, 9197, 9198, 9199, 9200, 9201, 9202, 9203, 9204, 9205, 9206, 9207, 9208, 9209, 9210, 9211, 9212, 9213, 9214, 9215, 9216, 9217, 9218, 9219, 9220, 9221, 9222, 9223, 9224, 9225, 9226, 9227, 9228, 9229, 9230, 9231, 9232, 9233, 9234, 9235, 9236, 9237, 9238, 9239, 9240, 9241, 9242, 9243, 9244, 9245, 9246, 9247, 9248, 9249, 9250, 9251, 9252, 9253, 9254, 9255, 9256, 9257, 9258, 9259, 9260, 9261, 9262, 9263, 9264, 9265, 9266, 9267, 9268, 9269, 9270, 9271, 9272, 9273, 9274, 9275, 9276, 9277, 9278, 9279, 9280, 9281, 9282, 9283, 9284, 9285, 9286, 9287, 9288, 9289, 9290, 9291, 9292, 9293, 9294, 9295, 9296, 9297, 9298, 9299, 9300, 9301, 9302, 9303, 9304, 9305, 9306, 9307, 9308, 9309, 9310, 9311, 9312, 9313, 9314, 9315, 9316, 9317, 9318, 9319, 9320, 9321, 9322, 9323, 9324, 9325, 9326, 9327, 9328, 9329, 9330, 9331, 9332, 9333, 9334, 9335, 9336, 9337, 9338, 9339, 9340, 9341, 9342, 9343, 9344, 9345, 9346, 9347, 9348, 9349, 9350, 9351, 9352, 9353, 9354, 9355, 9356, 9357, 9358, 9359, 9360, 9361, 9362, 9363, 9364, 9365, 9366, 9367, 9368, 9369, 9370, 9371, 9372, 9373, 9374, 9375, 9376, 9377, 9378, 9379, 9380, 9381, 9382, 9383, 9384, 9385, 9386, 9387, 9388, 9389, 9390, 9391, 9392, 9393, 9394, 9395, 9396, 9397, 9398, 9399, 9400, 9401, 9402, 9403, 9404, 9405, 9406, 9407, 9408, 9409, 9410, 9411, 9952, 9953, 9954, 9955, 9956, 9957, 9958, 9959, 9961, 9962, 9963, 9964, 9965, 9966, 9967, 9968, 9969, 9970, 9971, 9972, 9973, 9974, 9975, 9976, 9977, 9978, 9979, 9980, 9981, 9982, 9983, 9984, 9985, 9986, 9987, 9988, 9989, 9990, 9991, 10002, 10003, 10004, 10005, 10006, 10012, 10013, 10014, 10015, 10016, 10170, 10171, 10172, 10173, 10174, 10175, 10176, 10177, 10178, 10179, 10180, 10181, 10182, 10183, 10184, 10185, 10186, 10187, 10188, 10189, 10190, 10191, 10192, 10193, 10194, 10195, 10196, 10197, 10198, 10199, 10200, 10201, 10202, 10203, 10204, 10205, 10206, 10207, 10208, 10209, 10210, 10211, 10212, 10213, 10214, 10314, 10315, 10316, 10317, 10318, 10319, 10320, 10321, 10322, 10323, 10324, 10325, 10326, 10327, 10328, 10329, 10330, 10331, 10332, 10333, 10334, 10335, 10336, 10337, 10338, 10339, 10340, 10341, 10342, 10343]}
    need(len(set(sample.values())-used)==1077)
    used|=set(sample.values())
    rest_P-=1077
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='7bcd17eebc65009af274e3ae0b538afe42e91365704d4411b1d813ff5663892b')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [1309, 1310, 8830, 8831, 8832, 8833, 8834, 8835, 8836, 8837, 8838, 8839, 8840, 8857, 8860, 8861, 10428, 10435, 10447, 10482, 10493, 10564]}
    need(len(set(sample.values())-used)==20)
    used|=set(sample.values())
    rest_P-=20
    exp=[605, 12178, 12179, 12180, 12181, 12187, 12841, 12842, 12843, 12848]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='bfab5e74384552387f9287ef3884372275cbbf9fa3f444ef55362f2ba93f5e69')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in []}
    need(len(set(sample.values())-used)==0)
    used|=set(sample.values())
    rest_P-=0
    exp=[12236, 12237, 12238, 12239, 12240, 12244, 12245, 12246, 12247, 12248, 12249, 12252, 12253, 12254, 12255, 12256, 12257, 12258]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='6f9ae7c135156cf119bcb08d55b07ea2e4e238273a808a588ee3d6cab8665c76')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in []}
    need(len(set(sample.values())-used)==0)
    used|=set(sample.values())
    rest_P-=0
    exp=[12222, 12223, 12224, 12226, 12230, 12235]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='b561a441252f35928791863606049bce79805f19cc7617c3be0dc4ff27843b40')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [8745, 8746, 8747, 8748, 8749, 8750, 8751, 8755, 8756, 8759, 8760, 8761, 8775, 8776, 8777, 8778, 8779, 8781, 8782, 8783, 8784, 8785, 8786, 8787, 8790, 8791, 8792, 8794, 8795, 8796, 8797, 8798, 8799, 8800, 8801, 8802, 8803, 8804, 8805, 8806, 8807, 8808, 8809, 8810, 8811, 8812, 8813, 8814, 8815, 8816, 8817, 8818, 8820, 8821]}
    need(len(set(sample.values())-used)==54)
    used|=set(sample.values())
    rest_P-=54
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='153912de4bf3db02255cf075570106ace8692f2b1b31ef6c5f30cdbe3eb9c2a0')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [9182, 9588, 9593, 9594, 9595, 9656, 9657, 9658, 9808, 9809, 9810, 9812, 9814, 9815, 9817, 9818, 9819, 9820, 9821, 9823, 9825, 9826, 9828, 9829, 9830, 9831, 9832]}
    need(len(set(sample.values())-used)==27)
    used|=set(sample.values())
    rest_P-=27
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='94d7064041821511e41c2a479adc3c6122341b9b0ea90a5869036660f13fa180')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [1202, 1205, 1247, 1248, 3951, 4042, 4043, 4045, 4046, 4047, 4061, 4067, 4072, 4074, 4076, 4182, 4193, 4198, 4629, 4631, 4632, 4634, 4760, 4772, 4776, 4780, 4781, 4782, 4786, 4802, 4804, 4805, 4806, 4807, 4808, 4813, 4814, 4816, 4817, 4819, 4820, 4822, 4823, 4825, 4832, 4833, 4841, 4851, 4864, 4865, 4866, 4867, 4872, 4879, 4908, 4909, 4910, 4926, 4928, 4929, 4930, 4944, 4947, 4950, 5107, 5182, 5215, 7656, 7658, 7712, 8213, 8909, 8910, 8938, 8959, 8960, 8995, 9106, 9107, 9108, 9109, 9148, 9149, 9150, 9151, 9152, 9153, 9154, 9155, 9156, 9157, 9158, 9159, 9160, 9161, 9162, 9163, 9164, 9165, 9166, 9412, 9413, 9414, 9435, 9436, 9599, 9601, 9603, 9604, 9606, 9607, 9613, 9614, 9615, 9616, 9617, 9618, 9619, 9620, 9621, 9622, 9623, 9624, 9625, 9626, 9627, 9628, 9629, 9630, 9631, 9632, 9633, 9634, 9635, 9636, 9637, 9638, 9639, 9640, 9649, 9650, 9651, 9652, 9653, 9659, 9660, 9661, 9662, 9663, 9664, 9665, 9666, 9667, 9668, 9669, 9670, 9671, 9672, 9673, 9674, 9675, 9676, 9677, 9678, 9693, 9771, 9772, 9780, 9927, 9928, 9929, 9930, 9931, 9932, 9933, 9934, 10017, 10018, 10019, 10020, 10021, 10022, 10023, 10024, 10025, 10026, 10027, 10028, 10029, 10030, 10031, 10032, 10033, 10034, 10035, 10036, 10037, 10038, 10051, 10052, 10053, 10054, 10055, 10072, 10117, 10119, 10121, 10122, 10123, 10124, 10125, 10126, 10127, 10128, 10129, 10130, 10131, 10132, 10133, 10134, 10135, 10136, 10137, 10138, 10139, 10140]}
    need(len(set(sample.values())-used)==226)
    used|=set(sample.values())
    rest_P-=226
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='8f03387eeddc117bd55f90bd1eaf35f4cc5769b7ad591623b678d70f2e67dcb8')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [379, 380, 381, 382, 383, 384, 385, 386, 387, 388, 4702, 4703, 4704, 4705, 4706, 4707, 4708, 4709, 4710, 4711, 4712, 4713, 4714, 5216, 5217, 5218, 5219, 5220, 5221, 5222, 5223, 5224, 5225, 5226, 5227, 5228, 5229, 9552, 9553, 9554, 9555, 9556, 9557, 9558, 9559, 9560, 9562, 9563, 9564, 9565, 9566, 9567, 9568, 9569, 9570, 9571, 9572, 9573, 9574, 9575, 9576, 9577, 9578, 9579, 9580, 9581, 9582, 9583, 9584, 9585, 9586, 9587, 9679, 9680, 9681, 9682, 9683, 9684, 9685, 9686, 9687, 9688, 9689, 9690, 9691, 9692, 9694, 9695, 9696, 9697, 9773, 9774, 9775, 9776, 9777, 9778, 9779, 9781, 9782, 9783, 9784, 9785, 9786, 9787]}
    need(len(set(sample.values())-used)==104)
    used|=set(sample.values())
    rest_P-=104
    exp=[10978, 11303, 12063, 12076, 13210]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='b8add93cd36bbed49214c104822fb7f115ff5674a770a72741932e0fcba44207')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={}
    for pos in [36, 75, 101, 209, 441, 688, 897, 1652, 1931, 2043, 2390, 2445, 2498, 2709, 2888, 2911, 2968, 4411, 4942, 5340, 5501, 6025, 6027, 6083, 6155, 6510, 6611, 6894, 7631, 7676, 8304, 8457, 9071, 9187, 9630, 9825, 9865, 9940, 10012, 10030, 10565, 10837, 10886, 11072, 11362, 11505, 11990, 12108, 12128, 12193, 12418, 13225, 13566, 13627, 14091, 14131, 14860, 15399, 15440, 15738, 15753, 15878, 15939, 16166, 16369, 17326, 17392, 17482, 17599, 17971, 18052, 18209, 18520, 18959, 19258, 19708, 20683, 20961, 21074, 21153, 21227, 22103, 23106, 23143, 23410, 23448, 23997, 24279, 24382, 24769, 24807, 25178, 25560, 25655, 26743, 27016, 28307, 28530, 28569, 28647, 29154, 30143, 30312, 31314, 31375, 31485, 31852, 32029, 32048, 32382, 32571, 32585, 32862, 33114, 33270, 33277, 33974, 34537, 34623, 35449, 36921, 37096, 37373, 37889, 38126, 38135, 38304, 38667, 38807, 39472, 39584, 39638, 40394, 41458, 41684, 42225, 42725, 43015, 43107, 43365, 43535, 43730, 43818, 43965, 44505]:
        b,c,g,j,s,p,t=ordered[pos-1]
        need(c=='tabular_media' and g=='-'and s=='unverified' and b not in used)
        sample['I'+str(pos)]=b
    need(len(sample)==145 and len(set(sample.values()))==145 and sha(pack(sample))=='955bb4e39dff75229f2ea6544ec4a3b5ae8bedfe051865c00898015ac5fa0ce8')
    tables.update(sample)
    used|=set(sample.values())
    unranked-=145
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [10350, 10351, 10352, 10353, 10354, 10355, 10356, 10357, 10358, 10359, 10360, 10361, 10363, 10364, 10365, 10366, 10367, 10368, 10369, 10370, 10371, 10372, 10373, 10374, 10375, 10376, 10377, 10378, 10379, 10380, 10381, 10382, 10383, 10384, 10385, 10386, 10419, 10432, 10446, 10475, 10484, 10550, 10562, 10567, 10568, 10573, 10574, 10575, 10594, 10599]}
    need(len(set(sample.values())-used)==50)
    used|=set(sample.values())
    rest_P-=50
    exp=[14176, 14182, 14184, 14195, 14199, 14203, 14212, 14213, 14216, 14224]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='ffe52e2632d7917e803bec0d75eeb71618c9121328f875f795a794ea07ced377')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    sample={'P'+str(i):by[i]for i in [1106, 3157, 3158, 3159, 3160, 3161, 3162, 3163, 3164, 3165, 3166, 3186, 3187, 3188, 3189, 3190, 3191, 3192, 3193, 3194, 3195, 3196, 3197, 3840, 3956, 3958, 3960, 3961, 3962, 3963, 3979, 3980, 3981, 4089, 4100, 4177, 4178, 4801, 4904, 4905, 4952, 5177, 5178, 5179, 5184, 5185, 5186, 5187, 5188, 5189, 5190, 5198, 5199, 5200, 5201, 5202, 5203, 5206, 5207, 5208, 5209, 5210, 5211, 5212, 5213, 5214, 7639, 9115, 9116, 9117, 9118, 9119, 9123, 9124, 9128, 9129, 9805, 9806, 9807]}
    need(len(set(sample.values())-used)==79)
    used|=set(sample.values())
    rest_P-=79
    exp=[]
    sample.update({'R'+str(i):(rmap if i in rmap else prior_records)[i]for i in exp})
    need(sha(pack(sample))=='9123e7ae5f055a8383dbdc23d9bbe5bd96bfa0df155024ca64e4179263c01d2d')
    added={rmap[i]for i in exp if i in rmap}
    new_r|=added
    used|=added
    rest_R=len(rmap)-len(new_r)
    need(len(used)+rest_P+rest_R+unranked==44762)
    if a.inventory:
        from collections import Counter
        import re
        left=[(b,c,g,i,p)for b,c,g,i,s,p,t in ordered if b not in used]
        def family(row):
            b,c,g,i,p=row
            suffix=Path(p).suffix.lower()
            if g=='P':
                if suffix in ('.npz','.npy','.pt','.safetensors','.gguf','.bin'):return 'P'+suffix
                if re.search(r'\.(part|chunk)\d*$',p,re.I):return 'P.archive_parts'
                if suffix in ('.gz','.zip','.xz','.tar','.zst'):return 'P'+suffix
                return 'P.other'
            if g=='R':return 'R.jsonl' if suffix=='.jsonl' else 'R.json'
            return 'unranked.'+c
        category=Counter(family(x)for x in left)
        need(sum(category.values())==44762-len(used)==rest_R+rest_P+unranked)
        gap=dict(baseline=len(prior),inventory=len(ordered),covered=len(used),remaining=len(left),
                 new_by_set=dict(R=len(new_r),P=8607,C=len(checks),T=len(tables),W=len(workflows),U=len(fixtures)),remaining_by_type=dict(category),
                 covered_ids_sha256=sha(pack(sorted(used))),remaining_ids_sha256=sha(pack(sorted(b for b,c,g,i,p in left))))
        with a.inventory.open('x') as f:json.dump(gap,f,sort_keys=True,indent=2);f.write('\n')
    if a.output:
        with a.output.open('xb') as f:f.write(pack(sample))
    print(json.dumps(dict(baseline=len(prior),new_R=len(new_r),other_long_study_R=len(new_r)-prior_r,new_P=8607,new_C=len(checks),new_T=len(tables),new_W=len(workflows),new_U=len(fixtures),covered=len(used),remaining=44762-len(used),unverified_R=rest_R,unverified_P=rest_P,unranked_remaining=unranked)))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ledger',type=Path)
    p.add_argument('machine',type=Path)
    p.add_argument('--output',type=Path)
    p.add_argument('--inventory',type=Path)
    main(p.parse_args())
