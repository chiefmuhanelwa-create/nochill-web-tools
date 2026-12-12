# Places N tickets on an even grid around a prediction, sized to the method's past misses, and scores them.
import sys, os, math, statistics as st, numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from test_gaze import G, J, cs, topY, mid, mdx, fit
def predict(tr, c):
    tr12=[t for t in tr if t>=12] or tr
    a,b=fit([mdx(t) for t in tr12],[J[t][0]-mid(t) for t in tr12])
    ratio=st.mean(J[t][1]/topY(t) for t in tr)
    return mid(c)+a+b*mdx(c), ratio*topY(c)
def residuals(c):
    tr=[t for t in cs if t<c]; out=[]
    for t in tr:
        if t<12: continue
        px,py=predict([u for u in tr if u!=t],t); out.append((J[t][0]-px,J[t][1]-py))
    return np.array(out)
def lattice(n, sx, sy):
    pts=[(i+0.5*(j%2), j*math.sqrt(3)/2) for i in range(-12,13) for j in range(-12,13)]
    pts.sort(key=lambda p:p[0]**2+p[1]**2); return np.array(pts[:n])*[sx,sy]
def best_spread(n, res):
    if n==1: return np.array([[0.0,0.0]])
    best=None; sdx,sdy=res[:,0].std() or 1, res[:,1].std() or 1
    for s in np.linspace(5,250,50):
        L=lattice(n, s, s*sdy/sdx)
        score=np.mean([np.min(np.hypot(*(L-r).T)) for r in res])
        if best is None or score<best[0]: best=(score,L)
    return best[1]
USER={26:[(2224,1401),(2225,1540)],
      27:[(2290,775),(2094,913),(2420,1085),(2260,1130),(2155,910),(2185,1210)],
      28:[(2172,1076),(2193,1180),(2219,1129),(2114,1091),(2170,1120),(2162,1136),(2205,1136),(2275,1145),(2165,1365),(2175,1010),(2201,1136),(2185,1330),(2171,950),(2185,1150),(2169,1050)]}
if __name__=='__main__':
    for c,tk in USER.items():
        j=np.array(J[c]); tr=[t for t in cs if t<c]
        px,py=predict(tr,c); res=residuals(c)
        L=best_spread(len(tk),res)+[px,py]
        mine=min(math.hypot(*(np.array(t)-j)) for t in tk)
        sp=np.min(np.hypot(*(L-j).T))
        gaps=[min(math.hypot(a[0]-b[0],a[1]-b[1]) for b in tk if b!=a) for a in tk]
        print(f'comp {c}: {len(tk)} tickets | your closest {mine:.0f}px (tightest pair {min(gaps):.0f}px) | '
              f'method point ({px:.0f},{py:.0f}) {math.hypot(px-j[0],py-j[1]):.0f}px | even spread closest {sp:.0f}px | winner 0-2px')
