# Finds the best places for the texts and crests of a side card: largest clearance to the panel's outline.
import sys, math, numpy as np
import paths
import globe
from football import *
import make_assets as M
P=globe.Projector(432,960,541)
OUT={}
for kind in 'UD':
    for slot in 'RL':
        c=M.panel_of(kind,globe.SLOTS[kind][slot]); OUT[kind,slot]=np.array([(960+432*x,541-432*y) for x,y in hexagon_outline(c,rest(kind),scale=.96)])
def dist_in(poly,p):
    """signed distance of a point to the outline: positive inside"""
    a=poly; b=np.roll(poly,-1,0); ab=b-a; t=np.clip(((p-a)*ab).sum(1)/(ab*ab).sum(1),0,1); d=np.sqrt((((a+ab*t[:,None])-p)**2).sum(1)).min()
    x,y=p; s=((a[:,1]>y)!=(b[:,1]>y))&(x<(b[:,0]-a[:,0])*(y-a[:,1])/(b[:,1]-a[:,1]+1e-9)+a[:,0]); return d if s.sum()%2 else -d
def box(poly,cx,cy,w,h): return min(dist_in(poly,np.array((cx+sx*w/2,cy+sy*h/2))) for sx in (-1,1) for sy in (-1,1))
def clear(sp,lean,r=27,detail=False):
    keep=globe.LEAN; globe.LEAN=lean; res={}
    for k,poly in OUT.items():
        q=P.spots(P.slot_frame(*k),globe.SPOTS,sp); d={}
        for n in 'ha':
            d[n]=min(dist_in(poly,np.array((q[n][0]+r*math.cos(t),q[n][1]+r*math.sin(t)))) for t in np.arange(0,6.28,.52))
        d['hn']=box(poly,q['hn'][0],q['hn'][1],52,18); d['an']=box(poly,q['an'][0],q['an'][1],52,18); d['t']=box(poly,q['t'][0],q['t'][1],110,17)
        gap=math.hypot(q['h'][0]-q['a'][0],q['h'][1]-q['a'][1])-2*r-92      # room for a '10 - 10' score between the crests
        d['gap']=gap; res[k]=d
    globe.LEAN=keep; return res
def score(res): return min(min(d.values()) for d in res.values())
if __name__=='__main__':
    for k,d in clear(globe.SIDE_SPOTS,globe.LEAN).items(): print('now ',k,{n:round(v) for n,v in d.items()})
    best=(-99,)
    for lean in (.30,.38,.46,.54):
        for a in np.arange(.17,.25,.01):
            for b in np.arange(-.02,.09,.01):
                for lab in (.11,.12,.13,.14):
                    for top in (.13,.15,.17,.19):
                        sp={"h":(-a,b),"a":(a,b),"s":(0,b),"t":(0,b+top),"hn":(-a,b-lab),"an":(a,b-lab)}
                        s=score(clear(sp,lean))
                        if s>best[0]: best=(s,lean,a,b,lab,top,sp)
    print('best',[round(x,3) for x in best[:6]])
    for k,d in clear(best[6],best[1]).items(): print('best',k,{n:round(v) for n,v in d.items()})
