"""A crop of one city sheet, stock (left) vs new (right), enlarged.

usage: zoom.py <new_1200_dir> <name> <x0,y0,x1,y1> <scale> <tag>   -> work/zoom/<tag>_<name>.png
"""
import os, sys, numpy as np
from PIL import Image
from paths import DN, WORK
from wlib import load, to_png
od,n=sys.argv[1],sys.argv[2]; x0,y0,x1,y1=map(int,sys.argv[3].split(",")); sc=int(sys.argv[4]); tag=sys.argv[5]
_,_,_,o,ot=load(f"{DN}/Winter/1200/{n}.PCX"); _,_,_,w,wt=load(f"{od}/{n}.PCX")
bg=np.array([236,243,252])/255
o=o.copy(); w=w.copy(); o[ot]=bg; w[wt]=bg
row=np.concatenate([o[y0:y1,x0:x1],w[y0:y1,x0:x1]],1)
os.makedirs(f"{WORK}/zoom", exist_ok=True); dst=f"{WORK}/zoom/{tag}_{n}.png"
to_png(row,np.zeros(row.shape[:2],bool),dst,sc,bg=None); print(dst)
