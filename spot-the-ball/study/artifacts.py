# Looks for the erased-ball patch: a region whose fine grain (noise) or recompression error differs from its surroundings.
import cv2, numpy as np, io, math, sys, os
from PIL import Image
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from feat import D
S = os.environ.get('STB_DATA', os.path.expanduser('~/stb-data')) + '/'
B=48
def blockmap(a):
    h,w=a.shape; h2,w2=h//B,w//B
    return a[:h2*B,:w2*B].reshape(h2,B,w2,B).std(axis=(1,3))
def hotspots(c):
    g=cv2.imread(S+f'dd/hi/c{c:02d}',cv2.IMREAD_GRAYSCALE).astype(np.float32)
    noise=blockmap(g-cv2.medianBlur(g.astype(np.uint8),5).astype(np.float32))
    im=Image.open(S+f'dd/hi/c{c:02d}').convert('RGB'); buf=io.BytesIO(); im.save(buf,'JPEG',quality=90)
    ela=np.abs(np.asarray(im,np.float32)-np.asarray(Image.open(buf),np.float32)).mean(axis=2)
    elam=blockmap(ela)+ela[:ela.shape[0]//B*B,:ela.shape[1]//B*B].reshape(ela.shape[0]//B,B,ela.shape[1]//B,B).mean(axis=(1,3))
    sky=blockmap(g)<np.percentile(blockmap(g),60)       # smooth areas only, where a patch could hide
    out={}
    for name,m in [('noise low',-noise),('noise high',noise),('ela high',elam)]:
        loc=cv2.GaussianBlur(m,(0,0),3); z=(m-loc)
        z[~sky]=-1e9; z[:2,:]=-1e9
        iy,ix=np.unravel_index(np.argmax(z),z.shape)
        out[name]=((ix+.5)*B*4416/g.shape[1],(iy+.5)*B*3336/g.shape[0])
    return out
for c in range(23,29):
    j=D[c][2]; h=hotspots(c)
    print(c,'judges',j,' '.join(f'{k}: ({x:.0f},{y:.0f}) {math.hypot(x-j[0],y-j[1]):.0f}px' for k,(x,y) in h.items()))
