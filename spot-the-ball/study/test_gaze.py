import json, math, os, sys, statistics as st, numpy as np
S = os.environ.get('STB_DATA', os.path.expanduser('~/stb-data')) + '/'
G={int(k):v for k,v in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'gaze.json'))).items()}
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from feat import D
J={c:D[c][2] for c in D}; cs=sorted(D)
topY=lambda c:min(p[1] for p in G[c])
def raycross(c):
    A=[];b=[]
    for x,y,t,dx,dy,p in G[c]:
        n=np.array([-dy,dx]); n/=np.linalg.norm(n); A.append(n); b.append(n@[x,y])
    A=np.array(A); b=np.array(b)
    try: return np.linalg.lstsq(A,b,rcond=None)[0]
    except: return None
def along(c,Y):
    xs=[x+dx/(-dy)*(y-Y) for x,y,t,dx,dy,p in G[c] if dy<-0.05]
    return st.mean(xs) if xs else st.mean(p[0] for p in G[c])
def fit(xs,ys):
    mx,my=st.mean(xs),st.mean(ys); v=sum((x-mx)**2 for x in xs)
    b=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/v if v else 0; return my-b*mx,b
mdx=lambda c:st.mean(g[3] for g in G[c]); mid=lambda c:st.mean(g[0] for g in G[c])
maxp=lambda c:max(g[5] for g in G[c])
def predict(tr,c):
    X0=st.mean(J[t][0] for t in tr); ratio=st.mean(J[t][1]/topY(t) for t in tr); Y0=ratio*topY(c)
    a,b=fit([mdx(t) for t in tr],[J[t][0]-mid(t) for t in tr])
    a2,b2=fit([maxp(t) for t in tr],[J[t][1]/topY(t) for t in tr])
    rc=raycross(c)
    P={'baseline: past X, 0.544 x top eye':(X0,Y0),
       'gaze rays crossing point':tuple(rc) if rc is not None else (X0,Y0),
       'X along gaze rays at baseline height':(along(c,Y0),Y0),
       'X = midpoint + fitted gaze lean':(mid(c)+a+b*mdx(c),Y0),
       'Y ratio fitted on head pitch':(X0,(a2+b2*maxp(c))*topY(c)),
       'half baseline X + half gaze-ray X':((X0+along(c,Y0))/2,Y0)}
    return P
def run(pairs,label):
    R={}
    for tr,c in pairs:
        for k,(x,y) in predict(tr,c).items(): R.setdefault(k,[]).append(math.hypot(x-J[c][0],y-J[c][1]))
    print(f'\n== {label} (n={len(pairs)})')
    for k,v in sorted(R.items(),key=lambda kv:st.median(kv[1])): print(f'  median {st.median(v):5.0f}  mean {st.mean(v):5.0f}  {k}')
if __name__=='__main__':
    run([([t for t in cs if t!=c],c) for c in cs],'leave-one-out, 28')
    run([([t for t in cs if t<c],c) for c in cs if c>=18],'walk-forward, predict 18-28 from earlier rounds')
    def corr(a,b):
        ma,mb=st.mean(a),st.mean(b); return sum((x-ma)*(y-mb) for x,y in zip(a,b))/math.sqrt(sum((x-ma)**2 for x in a)*sum((y-mb)**2 for y in b))
    print('\ncorr(auto head pitch, judge Y ratio) %.2f'%corr([maxp(c) for c in cs],[J[c][1]/topY(c) for c in cs]))
    print('corr(auto lean, judge X - midpoint) %.2f'%corr([mdx(c) for c in cs],[J[c][0]-mid(c) for c in cs]))
    print('corr(my hand tilt grade, auto pitch) %.2f'%corr([max(p[2] for p in D[c][0]) for c in cs],[maxp(c) for c in cs]))
