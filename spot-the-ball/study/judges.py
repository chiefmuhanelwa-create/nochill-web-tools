"""The five individual judges' picks, read from Dream Drive's judging videos.

Judges are letters, not names. The same letter is the same person across rounds; '?' was not named.
The last field is True where the transcript garbled a number and it was solved from the published average.
Rounds 8, 22, 27 and 28 are missing: too garbled, or the picks were not read out.
"""
import math, statistics as st, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from feat import D

PICKS = {
 9: [('A', 1970, 1045, True), ('E', 2161, 700, True), ('B', 1935, 1462, False), ('C', 2162, 784, False), ('?', 1881, 1141, False)],
 10: [('B', 2780, 1257, False), ('D', 2649, 1215, False), ('E', 2511, 963, False), ('A', 2699, 1080, False), ('F', 2385, 1145, True)],
 11: [('D', 2441, 767, False), ('B', 2328, 1668, False), ('E', 2268, 1117, True), ('C', 2305, 1593, True), ('A', 2243, 1476, False)],
 12: [('G', 2216, 1272, False), ('A', 2331, 1177, True), ('E', 2153, 1250, True), ('C', 2381, 1233, False), ('H', 2320, 1148, True)],
 13: [('D', 2565, 342, False), ('?', 2592, 1127, False), ('J', 2728, 843, False), ('I', 2272, 586, False), ('?', 2706, 1669, False)],
 14: [('H', 2345, 1319, False), ('B', 2340, 1036, True), ('C', 2323, 1104, True), ('A', 2073, 847, False), ('L', 2293, 1332, False)],
 15: [('E', 2307, 677, False), ('D', 2426, 737, False), ('F', 2264, 1176, True), ('I', 2586, 841, False), ('K', 2070, 873, False)],
 16: [('A', 2609, 1063, False), ('H', 2726, 1178, False), ('B', 2642, 1265, False), ('G', 2299, 979, False), ('J', 2191, 559, False)],
 18: [('H', 2154, 832, False), ('B', 2175, 939, False), ('F', 2326, 814, False), ('K', 2134, 1048, False), ('C', 1961, 883, False)],
 19: [('E', 2216, 540, False), ('J', 2213, 684, False), ('I', 2106, 574, False), ('F', 2123, 840, False), ('G', 2230, 613, False)],
 20: [('D', 1975, 1029, False), ('H', 2196, 1487, False), ('B', 1921, 1358, False), ('F', 2194, 1316, False), ('K', 1867, 1383, False)],
 21: [('A', 2224, 964, True), ('C', 2231, 1177, True), ('D', 2193, 953, True), ('L', 2543, 923, False), ('G', 2289, 1297, False)],
 23: [('C', 2024, 1817, False), ('A', 2069, 1478, False), ('I', 1923, 1301, False), ('D', 2122, 1394, False), ('G', 2171, 1072, False)],
}

if __name__ == '__main__':
    J = {c: D[c][2] for c in D}
    se = []
    for c, p in PICKS.items():
        sx, sy = st.stdev(x for _, x, _, _ in p), st.stdev(y for _, _, y, _ in p)
        se.append(math.hypot(sx, sy) / math.sqrt(5))
        print(f'comp {c:>2}  judges spread X {sx:4.0f}  Y {sy:4.0f}  -> their average moves about {se[-1]:4.0f} px by chance')
    d = [math.hypot(x - J[c][0], y - J[c][1]) for c, p in PICKS.items() for _, x, y, _ in p]
    print(f'\nmedian chance movement of the average: {st.median(se):.0f} px')
    print(f'single judge to the final average: median {st.median(d):.0f} px, closest {min(d):.0f} px')
    by = {}
    for c, p in PICKS.items():
        for n, x, y, _ in p:
            by.setdefault(n, []).append((x - J[c][0], y - J[c][1]))
    print('\njudge  rounds  left(-)/right(+)  higher(-)/lower(+)')
    for n, v in sorted(by.items()):
        if n != '?' and len(v) >= 3:
            print(f'  {n}      {len(v)}      {st.mean(a for a, _ in v):+5.0f}           {st.mean(b for _, b in v):+5.0f}')
