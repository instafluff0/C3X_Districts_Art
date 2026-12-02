"""Independent strict validator for the city sheets (does not use PIL for decoding).

usage: strict_validate.py <dir> name ...     (needs C3X_STOCK_ART: headers and masks are
       compared with the stock sheet of the same name)
"""
import sys, struct, numpy as np
from PIL import Image
from paths import DN
ORIG = f"{DN}/Winter/1200"  # stock city sheets
from civ3pcx import FORBIDDEN

def decode(path):
    raw=open(path,"rb").read()
    h=raw[:128]
    man,ver,enc,bpp=h[0],h[1],h[2],h[3]
    xmin,ymin,xmax,ymax=struct.unpack("<4H",h[4:12])
    hdpi,vdpi=struct.unpack("<2H",h[12:16])
    planes=h[65]; bpl=struct.unpack("<H",h[66:68])[0]; palinfo=struct.unpack("<H",h[68:70])[0]
    hs,vs=struct.unpack("<2H",h[70:74])
    w,hgt=xmax-xmin+1,ymax-ymin+1
    assert raw[-769]==0x0C
    pal=np.frombuffer(raw[-768:],np.uint8).reshape(256,3)
    data=raw[128:-769]; i=0; rows=[]; crossings=0
    for y in range(hgt):
        line=bytearray()
        while len(line)<bpl*planes:
            b=data[i]; i+=1
            if b>=0xC0:
                n=b&0x3F; v=data[i]; i+=1
                if len(line)+n>bpl*planes: crossings+=1
                line+=bytes([v])*n
            else: line.append(b)
        rows.append(np.frombuffer(bytes(line[:w]),np.uint8))
    trailing=len(data)-i
    hdr=dict(man=man,ver=ver,enc=enc,bpp=bpp,win=(xmin,ymin,xmax,ymax),dpi=(hdpi,vdpi),planes=planes,bpl=bpl,palinfo=palinfo,screen=(hs,vs))
    return hdr,np.stack(rows),pal,crossings,trailing

files=sys.argv[2:]; od=sys.argv[1]
allok=True
for n in files:
    oh,oi,op,_,_=decode(f"{ORIG}/{n}.PCX")
    nh,ni,npal,cross,trail=decode(f"{od}/{n}.PCX")
    probs=[]
    for k in oh:
        if k=="screen": continue
        if oh[k]!=nh[k]: probs.append(f"hdr {k}: {oh[k]} -> {nh[k]}")
    if cross: probs.append(f"{cross} RLE runs cross scanlines")
    if trail: probs.append(f"{trail} trailing bytes")
    if tuple(npal[254])!=(0,255,0): probs.append(f"pal254={tuple(npal[254])}")
    if tuple(npal[255])!=(255,0,255): probs.append(f"pal255={tuple(npal[255])}")
    bad=[i for i in range(254) if tuple(int(v) for v in npal[i]) in FORBIDDEN]
    if bad: probs.append(f"forbidden colours at {bad}")
    if (ni==254).any(): probs.append(f"{int((ni==254).sum())} px use index 254")
    magidx=[i for i in range(255) if tuple(int(v) for v in op[i]) in ((255,0,255),(0,255,0))]
    ot=(oi==255)|np.isin(oi,magidx); nt=(ni>=254)
    if magidx and np.isin(oi,magidx).any(): print(f'{n:12s} note: {int(np.isin(oi,magidx).sum())} original px used non-255 index painted magenta/green -> now transparent 255')
    if not np.array_equal(ot,nt): probs.append(f"transparency mask differs in {int((ot!=nt).sum())} px")
    # PIL agreement
    pil=np.array(Image.open(f"{od}/{n}.PCX"))
    if not np.array_equal(pil,ni): probs.append("PIL decode disagrees with strict decode")
    allok&=not probs
    print(f"{n:12s} {'PASS' if not probs else 'FAIL'}  hdr={ {k:nh[k] for k in ('ver','bpp','planes','bpl','palinfo','dpi','screen')} } opaque_idx_max={int(ni[ni<254].max())} "+("; ".join(probs)))
    if oh["screen"]!=nh["screen"]: probs and None; print(f"{'':12s} note: screen-size field {oh['screen']} -> {nh['screen']} (informational)")
print("ALL PASS" if allok else "FAILURES")
