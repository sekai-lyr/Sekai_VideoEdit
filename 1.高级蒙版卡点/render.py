"""Deterministic video templates. Run: python render.py project.json [--preview]."""
import argparse, functools, json, math, subprocess, bisect
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

cv2.setNumThreads(2)
W, H = 1920, 1080
ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / 'assets'
TAU = math.tau

def ease(x):
    x = np.clip(x, 0, 1)
    return x*x*(3-2*x)

@functools.lru_cache(40)
def source(name):
    im = cv2.imdecode(np.fromfile(ASSETS / name, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    if im is None: raise FileNotFoundError(ASSETS / name)
    return im

CURRENT_T=0.0
CURRENT_CONFIG={}
VIDEO_READERS={}
FRAME_CACHE={}
def video_frame(name,hold=False):
    plan=next(x for x in CURRENT_CONFIG['shots'] if x['file']==name)
    local=CURRENT_T-plan['start']
    if local<-.0001:raise RuntimeError('Shot requested before its cue: '+name)
    if name not in VIDEO_READERS:
        cap=cv2.VideoCapture(str(ASSETS/name),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
        if not cap.isOpened():raise RuntimeError('Cannot open '+name)
        VIDEO_READERS[name]=cap
    cap=VIDEO_READERS[name];fps=cap.get(cv2.CAP_PROP_FPS);count=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    target=int(max(0,local)*fps)
    if CURRENT_T>=plan['end']:
        if not hold:raise RuntimeError('Shot replay/overrun prohibited: '+name)
        # A held outgoing edge is part of the same transition, never a replayed sequence.
        target=min(int((plan['end']-plan['start'])*fps),count-1)
    if target>=count:raise RuntimeError('Insufficient unique source frames: '+name)
    key=(name,target)
    if key in FRAME_CACHE:return FRAME_CACHE[key]
    if target!=int(cap.get(cv2.CAP_PROP_POS_FRAMES)):cap.set(cv2.CAP_PROP_POS_FRAMES,target)
    ok,im=cap.read()
    if not ok:raise RuntimeError('Cannot decode '+name)
    FRAME_CACHE[key]=im
    if len(FRAME_CACHE)>48:del FRAME_CACHE[next(iter(FRAME_CACHE))]
    return im


def cover(name,w=W,h=H,hold=False):
    is_video=Path(name).suffix.lower() in {'.mp4','.mov','.webm','.mkv'}
    im=video_frame(name,hold) if is_video else source(name)[:,:,:3]
    if is_video:
        lo,hi=CURRENT_CONFIG.get('source_trim',[0,1]);im=im[round(im.shape[0]*lo):round(im.shape[0]*hi)]
    ih,iw=im.shape[:2];scale=min(w/iw,h/ih)
    bg=np.zeros((h,w,3),np.uint8);scaled=cv2.resize(im,(min(w,round(iw*scale)),min(h,round(ih*scale))))
    y=(h-scaled.shape[0])//2;x=(w-scaled.shape[1])//2
    bg[y:y+scaled.shape[0],x:x+scaled.shape[1]]=scaled
    return bg

def shot(name,t=0,zoom=1.0,dx=0,dy=0,hold=False):
    # Main footage retains its complete composition; movement comes from the animation.
    return cover(name,hold=hold)

def blend(a,b,k): return cv2.addWeighted(a,1-float(k),b,float(k),0)

def over(dst,src,x,y,opacity=1):
    x,y=int(x),int(y); sh,sw=src.shape[:2]
    x0,y0=max(x,0),max(y,0);x1,y1=min(x+sw,W),min(y+sh,H)
    if x1<=x0 or y1<=y0:return
    s=src[y0-y:y1-y,x0-x:x1-x]; d=dst[y0:y1,x0:x1]
    if s.shape[2]==3: dst[y0:y1,x0:x1]=blend(d,s,opacity);return
    alpha=s[:,:,3:4].astype(np.float32)*(opacity/255)
    dst[y0:y1,x0:x1]=(s[:,:,:3]*alpha+d*(1-alpha)).astype(np.uint8)

@functools.lru_cache(500)
def glyph(text,size,color=(244,240,226),stroke=0):
    font=ImageFont.truetype(str(ASSETS/'NotoSansSC.ttf'),size)
    font.set_variation_by_axes([600 if size>=40 else 450])
    box=font.getbbox(text); width=box[2]-box[0]+12; height=box[3]-box[1]+12
    im=Image.new('RGBA',(width,height)); d=ImageDraw.Draw(im)
    d.text((6-box[0],6-box[1]),text,font=font,fill=(*color,255),stroke_width=stroke,stroke_fill=(24,26,36,220))
    return cv2.cvtColor(np.array(im),cv2.COLOR_RGBA2BGRA)

def text(dst,s,y,size=42,color=(244,240,226),center=True,x=70,alpha=1):
    g=glyph(s,size,color); over(dst,g,(W-g.shape[1])/2 if center else x,y,alpha)

def quad(dst,im,points,shade=1):
    """Homography with bounded ROI, including true perspective and alpha."""
    p=np.array(points,np.float32); x0=max(0,int(np.floor(p[:,0].min()))); y0=max(0,int(np.floor(p[:,1].min())))
    x1=min(W,int(np.ceil(p[:,0].max()))+1);y1=min(H,int(np.ceil(p[:,1].max()))+1)
    if x1<=x0 or y1<=y0:return
    ih,iw=im.shape[:2];src=cv2.cvtColor(im,cv2.COLOR_BGR2BGRA) if im.shape[2]==3 else im
    m=cv2.getPerspectiveTransform(np.float32([[0,0],[iw,0],[iw,ih],[0,ih]]),(p-[x0,y0]).astype(np.float32))
    a=cv2.warpPerspective(src,m,(x1-x0,y1-y0),flags=cv2.INTER_LINEAR)
    if shade!=1:a[:,:,:3]=np.clip(a[:,:,:3]*shade,0,255).astype(np.uint8)
    over(dst,a,x0,y0)

@functools.lru_cache(1)
def vignette():
    y,x=np.mgrid[-1:1:complex(H),-1:1:complex(W)]
    return np.clip(1-.17*(x*x+y*y),.63,1).astype(np.float32)[:,:,None]

def finish(a,t,c):
    # Soft lens shading, restrained animated dust, title-safe margins.
    a=(a*vignette()).astype(np.uint8)
    for j in range(16):
        x=int((j*173+math.sin(t*.35+j)*35)%W); y=int((j*347-t*(12+j%4*7))%H)
        cv2.circle(a,(x,y),1+(j%3==0),(174,185,188),-1,cv2.LINE_AA)
    fade=min(1,t/.3,(c['duration']-t)/.7)
    if fade<1:a=(a*max(0,fade)).astype(np.uint8)
    return a






def montage(t,c):
    k,u=shot_index(t,c);prev=c['images'][max(0,k-1)];nxt=c['images'][k]
    a=shot(prev,t,hold=True);b=shot(nxt,t);p=float(ease(u/.62))
    mask=np.zeros((H,W),np.uint8);mode=k%6
    if mode==0:
        # A brush-like torn edge with deterministic bristle variation.
        pts=[(0,0),(int(W*p),0)]+[(int(W*p+26*math.sin(y*.041)+17*math.sin(y*.13)),y) for y in range(0,H+1,12)]+[(0,H)]
        cv2.fillPoly(mask,[np.int32(pts)],255)
    elif mode==1:
        for j in range(8):
            q=float(ease((u-j*.025)/.38));x=j*W//8;cv2.rectangle(mask,(x,0),(x+int(W/8*q),H),255,-1)
    elif mode==2:
        cv2.fillPoly(mask,[np.int32([[-W,0],[-W+3*W*p,0],[-2*W+3*W*p,H],[-W,H]])],255)
    elif mode==3:cv2.circle(mask,(W//2,H//2),int(math.hypot(W,H)*.51*p),255,-1,cv2.LINE_AA)
    elif mode==4:
        r=int((H+W)*.54*p);cv2.fillConvexPoly(mask,np.int32([[W/2,H/2-r],[W/2+r,H/2],[W/2,H/2+r],[W/2-r,H/2]]),255)
    else:
        for j in range(5):
            q=float(ease((u-j*.04)/.36));y=j*H//5
            cv2.rectangle(mask,(int(W*(1-q)) if j%2 else 0,y),(W if j%2 else int(W*q),y+H//5),255,-1)
    if u>.66:mask[:]=255
    alpha=cv2.GaussianBlur(mask,(5,5),.7).astype(np.float32)[:,:,None]/255
    a=(a*(1-alpha)+b*alpha).astype(np.uint8)
    if k<3:header(a,c,t)
    labels=c.get('labels',['I.  DEPARTURE','II.  WILDERNESS','III.  WONDER','IV.  HOMECOMING'])
    if k%6==0:text(a,labels[k//6%len(labels)],H-210,28)
    return a



def timed(fn):
    def run(t,c):
        global CURRENT_T,CURRENT_CONFIG
        CURRENT_T=t
        CURRENT_CONFIG=c
        return fn(t,c)
    return run

"""Landscape geometry for the existing seven anime effects (1920 x 1080)."""


def shot_index(t,c):
    points=c['cut_times']
    k=max(0,bisect.bisect_right(points,t)-1)
    end=points[k+1] if k+1<len(points) else c['duration']
    return k,(t-points[k])/max(.04,end-points[k])

def header(a,c,t,sub=None):
    alpha=float(1-ease((t-1.6)/.6))
    if alpha>0:
        a[:240]=(a[:240]*np.linspace(.55,1,240,dtype=np.float32)[:,None,None]).astype(np.uint8)
        text(a,c['headline'],70,60,alpha=alpha)
        text(a,sub or c['subtitle'],150,26,alpha=alpha)

def maskbeat(t,c):
    k,u=shot_index(t,c);name=c['images'][k]
    a=shot(name,t);gray=cv2.cvtColor(cv2.cvtColor(a,cv2.COLOR_BGR2GRAY),cv2.COLOR_GRAY2BGR)
    radius=180+1050*ease(u);angle=math.pi/4+.22*math.sin(t*2)
    pts=np.int32([[W/2+radius*math.cos(angle+j*math.pi/2),H/2+radius*math.sin(angle+j*math.pi/2)] for j in range(4)])
    mask=np.zeros((H,W),np.uint8);cv2.fillConvexPoly(mask,pts,255,cv2.LINE_AA)
    a=np.where(mask[:,:,None]>0,a,(gray*.65).astype(np.uint8))
    cv2.polylines(a,[pts],True,(222,225,235),2,cv2.LINE_AA)
    text(a,c['footer'],H-65,24);header(a,c,t);return a

def flash(t,c):
    k,u=shot_index(t,c);a=shot(c['images'][k],t)
    if k%4==1:
        back=(cv2.GaussianBlur(a,(0,0),14)*.45).astype(np.uint8)
        card=cv2.resize(a,(1536,864));cv2.rectangle(back,(180,96),(1740,984),(230,230,222),-1)
        over(back,card,192,108);a=back
    if u<.16:
        a=cv2.convertScaleAbs(a,alpha=1.04,beta=10*(1-u/.16))
        if k%3==0:a[:,:,2]=np.roll(a[:,:,2],int(6*(1-u/.16)),axis=1)
    text(a,c['footer'],H-60,24);header(a,c,t)
    if t>c['duration']-1.5:text(a,c['outro'],H//2,44)
    return a

def screen(t,c):
    k,u=shot_index(t,c);u*=4;full=shot(c['images'][k],t)
    a=(cv2.GaussianBlur(full,(0,0),16)*.28).astype(np.uint8)
    op=float(ease((u-.1)/1.5))*(1-float(ease((u-3.4)/.6)))
    angle=(1-op)*1.32;pw=W/6;depth=pw*math.sin(angle);width=pw*math.cos(angle);left=(W-width*6)/2
    for j in range(6):
        x0=left+j*width;x1=x0+width;s0=1/(1+depth*(j%2)/1500);s1=1/(1+depth*((j+1)%2)/1500)
        points=[(x0,H/2-450*s0),(x1,H/2-450*s1),(x1,H/2+450*s1),(x0,H/2+450*s0)]
        # Use every source column across the accordion, with full source height.
        panel=full[:,int(j*pw):int((j+1)*pw)]
        quad(a,panel,points,.7+.3*op if j%2 else .95)
    text(a,c['headline'],32,44);text(a,c['labels'][k%len(c['labels'])],H-62,28);return a

def orbit(t,c):
    a=shot(c['images'][shot_index(t,c)[0]],t)
    a=(cv2.GaussianBlur(a,(0,0),5)*.65).astype(np.uint8)
    char=source(c['character']);scale=790/char.shape[0];char=cv2.resize(char,None,fx=scale,fy=scale)
    cx=W/2;cy=H*.57;phrase=c['orbit_text'];letters=[]
    for j,ch in enumerate(phrase):
        th=-TAU*j/len(phrase)-t*.65;z=math.sin(th);g=glyph(ch,int(43+18*(z+1)/2),stroke=1)
        g=cv2.resize(g,(max(5,int(g.shape[1]*(.3+.7*abs(z)))),g.shape[0]))
        letters.append((z,g,cx+720*math.cos(th)-g.shape[1]/2,cy+145*z-60*math.cos(th)))
    for z,g,x,y in letters:
        if z<0:over(a,g,x,y,.65)
    over(a,char,(W-char.shape[1])/2,210+10*math.sin(t*1.4))
    glow=np.zeros_like(a)
    for z,g,x,y in letters:
        if z>=0:over(glow,g,x,y)
    a=cv2.addWeighted(a,1,cv2.GaussianBlur(glow,(0,0),6),.6,0)
    for z,g,x,y in letters:
        if z>=0:over(a,g,x,y)
    text(a,c['headline'],40,52);text(a,c['orbit_caption'],115,24);text(a,c['footer'],H-65,28);return a

def travel(t,c):
    if t>=4:
        k,u=shot_index(t,c);a=shot(c['images'][k],t)
        if k%5==0:
            old=shot(c['images'][max(0,k-1)],t,hold=True);z=.45+.55*ease(u)
            card=cv2.resize(a,(int(W*z),int(H*z)));over(old,card,(W-card.shape[1])/2,(H-card.shape[0])/2);a=old
        text(a,c['footer'],H-65,30);return a
    a=np.full((H,W,3),(24,15,19),np.uint8);cards=[]
    for ring in range(3):
        for j in range(12):
            th=j*TAU/12+t*.55;radius=1400;zc=radius*math.sin(th)+3100-ring*180-t*70;yc=(ring-1)*550;corners=[]
            for delta,yy in [(-.24,-220),(.24,-220),(.24,220),(-.24,220)]:
                xx=radius*math.cos(th+delta);zz=max(220,radius*math.sin(th+delta)+3100-ring*180-t*70)
                corners.append((W/2+xx*1400/zz,H/2+(yc+yy)*1100/zz))
            cards.append((zc,corners,c['wall_images'][ring*12+j]))
    for z,points,name in sorted(cards,reverse=True):quad(a,cover(name,640,360),points,.85)
    text(a,c['headline'],35,50)
    if t>2.8:a=blend(a,shot(c['images'][0],t),ease((t-2.8)/1.2))
    return a

def dream(t,c):
    if t<3:
        a=np.full((H,W,3),(13,9,16),np.uint8)
        for j,s in enumerate(c['intro_lines']):text(a,s,380+j*85,50,alpha=float(ease((t-j*.55)/.8)))
        text(a,c['dream_caption'],610,24);return a
    k,u=shot_index(t,c);a=shot(c['images'][k],t)
    a=blend(a,cv2.GaussianBlur(a,(0,0),8),.15);overlay=np.zeros_like(a)
    r=420+60*(1-u);ang=math.pi/4+.12*math.sin(t*1.4)
    pts=np.int32([[W/2+r*math.cos(ang+j*math.pi/2),H/2+r*math.sin(ang+j*math.pi/2)] for j in range(4)])
    cv2.polylines(overlay,[pts],True,(230,209,255),4,cv2.LINE_AA)
    text(overlay,c['dream_word'],170,64,(255,232,249));text(overlay,c['dream_word'],790,64,(255,232,249))
    a=cv2.addWeighted(a,1,cv2.GaussianBlur(overlay,(0,0),12),.45,0)
    core=np.max(overlay,axis=2).astype(np.float32)[:,:,None]/255;a=np.clip(a*(1-core)+overlay,0,255).astype(np.uint8)
    text(a,c['footer'],H-65,28);return a


MODES={'maskbeat':maskbeat,'flash':flash,'screen':screen,'orbit':orbit,'montage':montage,'travel':travel,'dream':dream}
MODES={key:timed(fn) for key,fn in MODES.items()}

def music(c,path):
    src=ASSETS/c['music']
    if not src.is_file():raise FileNotFoundError('Missing anime soundtrack: '+str(src))
    import shutil
    shutil.copy2(src,path)


def main():
    global ASSETS
    p=argparse.ArgumentParser();p.add_argument('project',type=Path);p.add_argument('--preview',action='store_true');p.add_argument('--frames',action='store_true');args=p.parse_args()
    c=json.loads(args.project.read_text(encoding='utf8'));ASSETS=(args.project.parent/c['assets']).resolve();out=args.project.parent
    from audit_unique import audit
    audit(c,out)
    if args.frames:
        for i,t in enumerate(c['review_times']):
            a=finish(MODES[c['mode']](t,c),t,c);cv2.imencode('.jpg',a)[1].tofile(out/f'review-{i+1:02}.jpg')
        print('Review frames ready',flush=True);return
    fps=15 if args.preview else c['fps'];size=(960,540) if args.preview else (W,H)
    wav=out/'score.wav';music(c,wav);dest=out/('preview.mp4' if args.preview else 'film.mp4')
    cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-y','-hide_banner','-loglevel','error','-f','rawvideo','-vcodec','rawvideo','-pix_fmt','bgr24','-s',f'{size[0]}x{size[1]}','-r',str(fps),'-i','-','-i',str(wav),'-c:v','libx264','-threads','2','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart','-t',str(c['duration']),str(dest)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    for f in range(round(c['duration']*fps)):
        t=f/fps;a=finish(MODES[c['mode']](t,c),t,c)
        if args.preview:a=cv2.resize(a,size,interpolation=cv2.INTER_AREA)
        proc.stdin.write(a.tobytes())
        if f%int(fps*4)==0:print(f'{c["mode"]}: {t:.0f}/{c["duration"]} s',flush=True)
    proc.stdin.close()
    if proc.wait()!=0:raise RuntimeError('Encoding failed')
    print(f'Wrote {dest}',flush=True)

if __name__=='__main__':main()
