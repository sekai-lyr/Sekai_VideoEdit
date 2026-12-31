"""Deterministic offline effect renderer. See project.json and PROMPT.txt."""
import os
os.environ['OPENCV_LOG_LEVEL']='SILENT'
import argparse,json,math,subprocess,pathlib,hashlib
from functools import lru_cache
import numpy as np
import cv2
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageOps
import imageio_ffmpeg
W,H=960,540
ROOT=pathlib.Path(__file__).resolve().parent
C=json.loads((ROOT/'project.json').read_text(encoding='utf8'))
MODE=C['effect'];D=C['duration'];PAL=['#f5e888','#86b9bc','#8b235f','#5092c9','#ef709d','#a7d9aa','#604776','#dc7641']
@lru_cache(maxsize=128)
def font(n,style='sans'):
 return ImageFont.truetype(str(ROOT/'assets'/('serif.ttf' if style=='serif' else 'script.ttf' if style=='script' else 'sans.ttf')),max(8,int(n)))
def txt(im,s,xy,size=42,fill='white',style='sans',anchor='mm'):
 ImageDraw.Draw(im).text(xy,str(s),font=font(size,style),fill=fill,anchor=anchor)
def clamp(v):return max(0.,min(1.,v))
def ease(v):v=clamp(v);return 1-(1-v)**3
def bg(col):return Image.new('RGB',(W,H),col)
def compose(base,im,box,angle=0,alpha=1):
 x,y,w,h=map(int,box);w=max(1,w);h=max(1,h);im=im.resize((w,h),Image.Resampling.LANCZOS).convert('RGBA')
 if alpha<1:im.putalpha(im.getchannel('A').point(lambda v:int(v*alpha)))
 if angle:im=im.rotate(angle,Image.Resampling.BICUBIC,expand=True)
 base.paste(im,(int(x+w/2-im.width/2),int(y+h/2-im.height/2)),im)
@lru_cache(maxsize=48)
def gradient(col):
 from PIL import ImageColor
 rgb=np.array(ImageColor.getrgb(col),float);yy=np.linspace(0,1,H)[:,None,None];top=rgb[None,None,:]*.85+20;bottom=rgb[None,None,:]*.7+65;arr=np.clip(top*(1-yy)+bottom*yy,0,255).astype('uint8');return Image.fromarray(np.repeat(arr,W,axis=1))
def panel(n,col=None):
 im=ImageOps.fit(S.still(4+max(0,min(19,int(n)-1))),(640,360));im=Image.blend(im,gradient(col or PAL[int(n)%8]).resize((640,360)),.12);txt(im,n,(600,320),32);return im
def warp(base,im,corners):
 a=np.asarray(im.convert('RGB'));sh,sw=a.shape[:2];mat=cv2.getPerspectiveTransform(np.float32([[0,0],[sw,0],[sw,sh],[0,sh]]),np.float32(corners));out=cv2.warpPerspective(a,mat,(W,H));source_mask=np.asarray(im.getchannel('A')) if im.mode=='RGBA' else np.full((sh,sw),255,np.uint8);mask=cv2.warpPerspective(source_mask,mat,(W,H));base.paste(Image.fromarray(out),(0,0),Image.fromarray(mask))
class Sources:
 def __init__(self):self.paths=[ROOT/x['file'] for x in C['sources']];self.cap={};self.images={}
 def still(self,i):
  if i not in self.images:
   c=cv2.VideoCapture(str(self.paths[i]));c.set(cv2.CAP_PROP_POS_MSEC,500);ok,f=c.read();c.release()
   if not ok:raise RuntimeError(f'Cannot read {self.paths[i]}')
   self.images[i]=Image.fromarray(cv2.cvtColor(f,cv2.COLOR_BGR2RGB)).resize((W,H))
  return self.images[i].copy()
 def video(self,t):
  entries=C['timeline'];e=next((v for v in entries if v['start']<=t<v['end']),entries[-1]);i=e['source'];local=max(0,t-e['start']);frame=int(round(local*30))
  if frame>=90:raise RuntimeError('Source exhaustion: looping forbidden')
  if getattr(self,'loaded',None)!=i:
   cap=cv2.VideoCapture(str(self.paths[i]));self.frames=[]
   while True:
    ok,f=cap.read()
    if not ok:break
    self.frames.append(cv2.cvtColor(cv2.resize(f,(W,H)),cv2.COLOR_BGR2RGB))
   cap.release();self.loaded=i
  if len(self.frames)<80:raise RuntimeError(f'Source too short: {i}, {len(self.frames)} frames')
  # A few legacy files decode to 89 frames: retime once, never loop or pad.
  q=local/(3-1/30)*(len(self.frames)-1);lo=min(len(self.frames)-1,int(q));hi=min(len(self.frames)-1,lo+1);mix=q-lo
  a=Image.fromarray(self.frames[lo])
  return Image.blend(a,Image.fromarray(self.frames[hi]),mix) if mix>1e-6 else a

S=Sources()
def masked(a,b,mask):return Image.composite(a,b,mask)
@lru_cache(maxsize=1)
def signature_target():
 return Image.open(ROOT/'assets/signature-target.png').convert('L')
def signature(t):
 im=Image.blend(S.video(t).filter(ImageFilter.GaussianBlur(5)),bg('#dc71a2'),.55);d=ImageDraw.Draw(im)
 for x in range(0,W,20):d.line((x,0,x,H),fill='#e888b3')
 for y in range(0,H,20):d.line((0,y,W,y),fill='#e888b3')
 paths=json.loads((ROOT/C['signature_path_file']).read_text(encoding='utf8'));total=sum(len(p)-1 for p in paths);progress=clamp((t-.4)/5.6)*total;done=0;tip=None;ink=Image.new('L',(W,H));pen=ImageDraw.Draw(ink)
 for path in paths:
  for a,b in zip(path,path[1:]):
   f=clamp(progress-done);done+=1
   if f>0:
    q=(a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f);pen.line((tuple(a),q),fill=255,width=16);tip=q
 target=signature_target();ink=Image.fromarray(np.minimum(np.asarray(ink),np.asarray(target)))
 if t>=6.1:ink=target
 im.paste('white',(0,0,W,H),ink)
 if tip and t<6.1:
  x,y=tip;d=ImageDraw.Draw(im);d.ellipse((x-3,y-3,x+3,y+3),fill='white')
 return im

def frame(t):
 u=t/D;im=bg('#090a0d');d=ImageDraw.Draw(im)
 if MODE=='signature-trace':return signature(t)
 if MODE=='editorial-depth':
  im=bg('#f3f1eb');d=ImageDraw.Draw(im);person=Image.open(ROOT/'assets/foreground.png').convert('RGBA');person.thumbnail((410,460))
  if t<2.1:
   p=ease(t/.7);txt(im,C['anime_short'],(480,270),170,'#acb3b4');txt(im,'MOTION / PORTRAIT',(480,60),22,'#273b49')
   for j in range(8):
    a=j*math.tau/8+t*.7;x=480+260*math.cos(a);y=280+130*math.sin(a);compose(im,S.still(4+j),(x-60,y-35,120,70),angle=j*8-25)
   compose(im,person,(480-person.width*p/2,540-person.height*p,person.width*p,person.height*p))
  elif t<3.6:
   p=ease((t-2.1)/.6);txt(im,C['anime_short'],(480,285),195,'#203846');portrait=ImageOps.fit(S.still(12),(220,220));mask=Image.new('L',(220,220));ImageDraw.Draw(mask).ellipse((0,0,219,219),fill=255);portrait.putalpha(mask);compose(im,portrait,(370,160,220,220),angle=(1-p)*-100)
  elif t<5.0:
   p=ease((t-3.6)/.65);d.rectangle((0,0,480-240*p,H),fill='#203846');d.rectangle((480+240*p,0,W,H),fill='#203846');txt(im,'THE MOMENT',(480,170),35,'#203846');txt(im,'青春',(480,280),60,'#203846');txt(im,'STORY / 2026',(480,400),22,'#203846')
  elif t<9.8:
   local=t-5;p=ease(local/.8);scale=1+.12*ease(local/4.8);x=480+75*math.sin(local*.6)
   txt(im,'CITY LIFE',(x,145-110*(1-p)),135,'#203846');txt(im,C['anime_roman'],(960-x,410+100*(1-p)),110,'#84979a')
   strip=ImageOps.fit(S.video(t),(840,170));im.paste(strip,(60,225))
   pw=person.width*scale;ph=person.height*scale;compose(im,person,(480-pw/2+40*math.sin(local*.9),540-ph+480*(1-p),pw,ph))
   txt(im,'STORY / '+C['anime_short'],(60,60),24,'#253947',anchor='lm');txt(im,'LOVE / BE KIND',(880,492),22,'#253947',anchor='rm')
  elif t<11.2:
   p=ease((t-9.8)/.5);d.rectangle((0,0,W,80),fill='#203846');txt(im,'CHARACTER PROFILE',(480,40),30)
   compose(im,S.still(15),(80-500*(1-p),135,350,285));compose(im,S.still(16),(530+500*(1-p),135,350,285));txt(im,C['anime_short'],(480,475),32,'#203846')
  else:
   pts=[(x,270+30*math.sin(x*.03)*math.exp(-((x-480)/150)**2)*ease((t-11.2)/.4)) for x in range(60,901,3)];d.line(pts,fill='#203846',width=2);txt(im,'THANK YOU',(480,330),28,'#203846')
 elif MODE=='geometry-mask':
  source=S.video(t);p=ease((t%3)/.7);mask=Image.new('L',(W,H));md=ImageDraw.Draw(mask);k=int(t//3)
  if k==0:md.polygon([(0,0),(W*p*2,0),(0,H*p*2)],fill=255)
  elif k==1:md.ellipse((W/2-W*p,H/2-W*p,W/2+W*p,H/2+W*p),fill=255)
  elif k==2:
   for j in range(6):md.rectangle((j*W/6,0,j*W/6+W/6*p,H),fill=255)
  else:md.polygon([(W,0),(W,2*H*p),(W-2*W*p,0)],fill=255)
  im=masked(source,bg('white'),mask)
 elif MODE=='eleven-cards':
  k=min(10,int(u*11));p=(u*11)%1;im=panel(max(1,k)).resize((W,H));card=panel(k+1,PAL[(k+1)%8]);v=ease(p/.6);cx=-350+(W/2+350)*v;w=560*(.15+.85*abs(math.cos((1-v)*1.3)));hh=330;skew=100*(1-v)
  warp(im,card,[(cx-w/2,270-hh/2+skew),(cx+w/2,270-hh/2),(cx+w/2,270+hh/2),(cx-w/2,270+hh/2-skew)])
  if p>.8:compose(im,card,((W-560*(1+(p-.8)*4))/2,(H-330*(1+(p-.8)*4))/2,560*(1+(p-.8)*4),330*(1+(p-.8)*4)))
 elif MODE=='seventeen-wipes':
  k=min(16,int(u*17));p=ease((u*17%1)/.55);im=panel(k or 1,PAL[k%8]).resize((W,H));n=panel(k+1,PAL[(k+1)%8]).resize((W,H));mask=Image.new('L',(W,H));md=ImageDraw.Draw(mask)
  if k%4==0:md.rectangle((0,0,W*p,H),fill=255)
  elif k%4==1:md.rectangle((0,0,W,H*p),fill=255)
  elif k%4==2:md.polygon([(0,0),(2*W*p,0),(0,2*H*p)],fill=255)
  else:md.rectangle((0,H*(1-p),W,H),fill=255)
  im=masked(n,im,mask)
 elif MODE=='wireframe-motion':
  white=int(t//3)%2;im=Image.blend(ImageOps.grayscale(S.video(t)).convert('RGB'),bg('#efefff' if white else '#06080a'),.65);d=ImageDraw.Draw(im);col='#2526bb' if white else '#dfe1df';a=t*.9
  for j in range(18):
   pts=[]
   for n in range(100):
    q=n/99*math.tau;lon=j/18*math.tau+a;x=180*math.cos(q)*math.cos(lon);z=180*math.cos(q)*math.sin(lon);y=180*math.sin(q);scale=650/(650+z);pts.append((480+x*scale,270+y*scale))
   d.line(pts,fill=col,width=1)
  for j in range(15):
   pts=[(x,430+40*math.sin(x/200+t+j*.12)+j*4) for x in range(0,W,6)];d.line(pts,fill=col,width=1)
  txt(im,'endless',(700,170),62,col);txt(im,'GRID / MOTION STUDY',(80,60),18,col,anchor='lm');d.line((40,270,920,270),fill=col)
 elif MODE=='chrome-type':
  mask=Image.new('L',(W,H));txt(mask,'Love Color',(480,230),160,255,'serif');yy,xx=np.mgrid[:H,:W];phase=xx/100+yy/50-t*2.5;rgb=np.stack([120+135*np.sin(phase)**2,70+100*np.sin(phase+2)**2,200+55*np.sin(phase+4)**2],axis=-1).astype('uint8');metal=Image.blend(S.video(t),Image.fromarray(rgb),.5);im=masked(metal,im,mask);reflection=ImageOps.flip(im.crop((0,140,W,300))).resize((W,125));reflection=Image.blend(bg('black').crop((0,0,W,125)),reflection,.32);im.paste(reflection,(0,315));d=ImageDraw.Draw(im);d.line((190,310,770,310),fill='#4d405e')
 elif MODE=='profile-collage':
  im=ImageOps.grayscale(S.video(t)).convert('RGB');im=Image.blend(im,bg('#dadada'),.45);d=ImageDraw.Draw(im)
  for j in range(3):
   photo=ImageOps.fit(S.still(j+5),(150,150));mask=Image.new('L',(150,150));ImageDraw.Draw(mask).ellipse((3,3,147,147),fill=int(255*ease((t-j*.4)/.6)));im.paste(photo,(60+j*100,190),mask)
  for j,line in enumerate(['TIME / MEMORY','给每一帧 留一个位置','把今天写成一封信','PROFILE  ·  2026']):
   if t>j*.6+1:txt(im,line,(590,160+j*65),32 if j else 46,'#1e2229',anchor='lm')
  d.ellipse((840,90,850,100),fill='#c8344a');txt(im,'01',(60,85),40,'#262b35',anchor='lm')
 elif MODE=='travel-slices':
  source=S.video(t);im=bg('#080b10');p=1-ease((t%3)/.8)
  for j in range(3):im.paste(source.crop((0,j*180,W,(j+1)*180)),(int((1 if j%2 else -1)*W*.6*p),j*180))
  im=Image.blend(im,bg('#11212b'),.10);d=ImageDraw.Draw(im);d.rectangle((0,0,W,28),fill='#050607');d.rectangle((0,H-28,W,H),fill='#050607')
 elif MODE=='rotating-square':
  if t<1:
   yy,xx=np.mgrid[:H,:W];glow=np.exp(-((xx-480)**2+(yy-270)**2)/(4000+50000*t));im=Image.fromarray(np.repeat(np.uint8(255*glow)[:,:,None],3,axis=2));txt(im,'如果时间可倒流',(480,270),22);return im
  if t>11:txt(im,'重新相爱吧',(480,270),22);return im
  k=int((t-1)/.7)+1;im=Image.blend(S.video(t),bg(PAL[k%8]),.23);d=ImageDraw.Draw(im);d.rectangle((25,25,W-25,H-25),outline='#ffffff',width=1)
  for j in range(2):
   a=t*(.55+j*.2);pts=[(480+185*math.cos(a+q*math.pi/2),270+185*math.sin(a+q*math.pi/2)) for q in range(4)];d.line(pts+[pts[0]],fill='white',width=2)
  txt(im,k,(480,270),150);txt(im,'True love',(90,65),38,style='serif',anchor='lm');txt(im,'True love',(870,470),38,style='serif',anchor='rm')
 elif MODE=='love-letters':
  idx=min(3,max(0,int((t-2)/2.25)));allview=t<2 or t>10.5;im=Image.blend(S.video(t),bg('#133957' if allview else ['#224e70','#6885af','#228797','#b74687'][idx]),.4);letters='LOVE';words=['Luminous','Optimistic','Vital','Ethereal'];cn=['耀眼','乐观','生命力','温柔']
  for j,ch in enumerate(letters):
   if allview or j==idx:
    x=190+j*195 if allview else 480;txt(im,ch,(x+5,240+5),125 if allview else 190,'#0b1423','serif');mask=Image.new('L',(W,H));txt(mask,ch,(x,240),125 if allview else 190,255,'serif');im=Image.composite(S.still(4+j),im,mask);txt(im,words[j],(x,350),24,style='serif');txt(im,cn[j],(x,385),22)
 elif MODE=='compass-orbit':
  im=bg('#090a0c');d=ImageDraw.Draw(im);a=t*.6
  for j in range(4):
   q=a+j*math.pi/2;x=480+180*math.sin(q);y=270+180*math.cos(q);col=PAL[j+1];photo=ImageOps.fit(S.still([8,15,16,23][j]),(96,96));mask=Image.new('L',(96,96));ImageDraw.Draw(mask).ellipse((0,0,95,95),fill=255);im.paste(photo,(int(x-48),int(y-48)),mask);d=ImageDraw.Draw(im);d.ellipse((x-48,y-48,x+48,y+48),outline='white',width=2)
  for j in range(4):
   q=a+j*math.pi/2;pts=[(480+65*math.cos(q),270+65*math.sin(q)),(480+15*math.cos(q+.5),270+15*math.sin(q+.5)),(480,270),(480+15*math.cos(q-.5),270+15*math.sin(q-.5))];d.polygon(pts,outline='white',width=3)
  if 3<t<10:
   phase=(t-3)/1.75;p=phase%1;r=1100*math.sin(math.pi*p)**8;col=PAL[int(phase)+1];
   if r>1:
    rr=min(1300,int(r));photo=ImageOps.fit(S.still([8,15,16,23][int(phase)]),(rr*2,rr*2));mask=Image.new('L',(rr*2,rr*2));ImageDraw.Draw(mask).ellipse((0,0,rr*2-1,rr*2-1),fill=255);im.paste(photo,(480-rr,270-rr),mask)
 elif MODE=='sixteen-panels':
  k=min(15,int(t/.75));p=ease(t/.75%1);im=gradient(PAL[(k+2)%8]).copy()
  for j in range(max(0,k-3),k+1):
   local=p if j==k else 1;cx=480+(1-local)*(1200 if j%2 else -1200)+(j-k)*55;cy=270+(j-k)*24;w=600-(k-j)*60;hh=320-(k-j)*25;sk=65*math.sin(t+j)
   warp(im,panel(j+1),[(cx-w/2,cy-hh/2+sk),(cx+w/2,cy-hh/2-sk),(cx+w/2,cy+hh/2-sk),(cx-w/2,cy+hh/2+sk)])
 elif MODE=='electric-cards':
  im=bg('#080909')
  if t<6:
   for j in range(6):
    a=j*math.tau/6+t*.4;card=Image.new('RGB',(180,270),'#171818');dd=ImageDraw.Draw(card);dd.rectangle((8,8,171,261),outline='#a88e61',width=2);txt(card,'BLACKJACK',(90,55),18,'#cdbb90','serif');txt(card,'✦',(90,145),80,'#bda268');compose(im,card,(390+230*math.cos(a),130+140*math.sin(a),125,190),angle=math.degrees(a))
   if t>3:
    width=max(3,int(180*abs(math.cos((t-3)*math.pi/3))));card=ImageOps.fit(S.still(4),(180,270));txt(card,'4',(90,235),35);compose(im,card,(480-width/2,135,width,270))
  else:
   im=Image.blend(S.video(t),bg(PAL[int(t)%8]),.25);band=Image.new('RGB',(1100,180),'#202133');txt(band,'の未来に / TIME',(550,90),50,'#a5a7df');compose(im,band,(-70,180,1100,180),angle=10);d=ImageDraw.Draw(im);rng=np.random.default_rng(int(t*24));pts=[]
   for j in range(65):
    q=j/64;side=int(q*4)%4;v=q*4%1;x,y=[(390+180*v,140),(570,140+260*v),(570-180*v,400),(390,400-260*v)][side];pts.append((x+rng.uniform(-4,4),y+rng.uniform(-4,4)))
   d.line(pts,fill='white',width=4)
 elif MODE=='clock-echo':
  if t<1 or t>11:return panel('MAKE HIM KIND' if t<1 else 'TO LOVE ME', 'white').resize((W,H)) if False else title('MAKE HIM KIND' if t<1 else 'TO LOVE ME')
  im=S.video(t);im=Image.blend(im,bg('#11101c'),.3);d=ImageDraw.Draw(im)
  for j in range(7):
   r=50+((j*60+t*65)%430);d.ellipse((480-r,270-r,480+r,270+r),outline='#c7beab',width=1)
   for k in range(12):
    a=k*math.tau/12+t*.3;d.line((480+(r-12)*math.cos(a),270+(r-12)*math.sin(a),480+r*math.cos(a),270+r*math.sin(a)),fill='#ddd6cd')
  for j in range(5):txt(im,'For True Love',(640+j*3,145+j*46),30,'#eeeeee' if j!=2 else '#89ffad','serif',anchor='lm')
 elif MODE=='avatar-spin':
  photo=S.video(t);card=ImageOps.fit(photo,(210,210));mask=Image.new('L',(210,210));ImageDraw.Draw(mask).rounded_rectangle((2,2,208,208),radius=42,fill=255);card=card.convert('RGBA');card.putalpha(mask);ImageDraw.Draw(card).rounded_rectangle((2,2,208,208),radius=42,outline='white',width=4)
  angle=(t-1)*math.tau/4.5 if t>1 else 0;scale=ease(t)*min(1,(12-t)/1.3);vertical=20*math.sin(t*2)
  def project(z):
   pts=[]
   for x,y in [(-105,-105),(105,-105),(105,105),(-105,105)]:
    xx=x*math.cos(angle)+z*math.sin(angle);zz=-x*math.sin(angle)+z*math.cos(angle);k=650/(650+zz);pts.append((480+xx*k*scale,270+y*k*scale+vertical))
   return pts
  front=project(-7);back=project(7);d=ImageDraw.Draw(im)
  for j in range(4):d.polygon([front[j],front[(j+1)%4],back[(j+1)%4],back[j]],fill='#a9bce0')
  if abs(math.cos(angle))>.01:warp(im,card,front)
 elif MODE=='pastel-frame':
  pink=t<6;col='#f69fd7' if pink else '#f3d464';im=bg('#eeeef0');d=ImageDraw.Draw(im)
  for y in range(0,H,35):
   for x in range(0,W,35):d.polygon([(x+17,y),(x+35,y+17),(x+17,y+35),(x,y+17)],fill='#dadbdf')
  phase=t%6;width=900-600*math.sin(math.pi*clamp((phase-1)/4))**2;left=(W-width)/2;d.rectangle((left,45,left+width,495),fill=col)
  for x in np.arange(left,left+width,25):d.line((x,45,x,495),fill='#fbe7ee',width=1)
  for y in range(45,496,25):d.line((left,y,left+width,y),fill='#fbe7ee')
  for y in range(60,480,38):
   for x in range(int(left+20),int(left+width-20),38):d.polygon([(x,y-10),(x+10,y),(x,y+10),(x-10,y)],fill='#f6dfe9' if pink else '#f9edbc')
  photo=ImageOps.fit(S.video(t),(max(1,int(width-70)),340));im.paste(photo,(int(left+35),100));d=ImageDraw.Draw(im);d.rectangle((left+15,60,left+width-15,480),outline='white',width=3)
  for x,y in [(left+15,60),(left+width-15,60),(left+15,480),(left+width-15,480)]:d.polygon([(x,y-15),(x+6,y-6),(x+15,y),(x+6,y+6),(x,y+15),(x-6,y+6),(x-15,y),(x-6,y-6)],fill='white')
  txt(im,'Tokyo' if t<2 else (1 if pink else 2),(480,270),80,'white','serif')
 elif MODE=='head-bounce':
  im=S.video(t)
  for j in range(3):
   photo=S.still(C['avatar_indices'][j]).crop(tuple(C['avatar_crops'][j])).resize((180,180));mask=Image.new('L',(180,180));ImageDraw.Draw(mask).ellipse((4,4,176,176),fill=255);card=photo.convert('RGBA');card.putalpha(mask);ImageDraw.Draw(card).ellipse((4,4,176,176),outline='white',width=5);x=150+j*270+60*math.sin(t*1.5+j);y=310-150*abs(math.sin((t-j*.3)*2));compose(im,card,(x-70,y-70,140,140),angle=15*math.sin(t*2+j))
 elif MODE=='polaroid-stack':
  im=S.video(t)
  for j in range(4):
   p=ease((t-1.5-j*1.4)/.8)
   if p<=0:continue
   card=Image.new('RGB',(260,235),'white');card.paste(ImageOps.contain(S.still(j+4),(240,180)),(10,30));txt(card,f'MEMORY 0{j+1}',(130,213),16,'#252525');x=180+j*170;y=230+35*math.sin(j);x+=(1-p)*(-1000 if j%2 else 1000)
   if t>9:y=270;x=150+j*220
   compose(im,card,(x-130,y-117,260,235),angle=(-12+j*7)*(1-ease((t-9)/2)))
 elif MODE=='vinyl-quadrants':
  d=ImageDraw.Draw(im)
  for j,(x,y) in enumerate([(0,0),(480,0),(0,270),(480,270)]):
   if t>j:
    photo=ImageOps.fit(S.still(4+j),(480,270));photo=Image.blend(photo,bg(PAL[(j+int(t//5)*4)%8]).resize((480,270)),.18);im.paste(photo,(x,y))
  disc=Image.new('RGBA',(460,460));dd=ImageDraw.Draw(disc);dd.ellipse((2,2,458,458),fill='#171719',outline='#aaaaaa',width=2)
  for r in range(70,226,5):dd.ellipse((230-r,230-r,230+r,230+r),outline='#454548')
  label=ImageOps.fit(S.still(8),(120,120));lm=Image.new('L',(120,120));ImageDraw.Draw(lm).ellipse((0,0,119,119),fill=255);disc.paste(label,(170,170),lm);dd=ImageDraw.Draw(disc);dd.ellipse((223,223,237,237),fill='white')
  for j,ch in enumerate('MOST MOVING MELODY · LOVE YOU · '):
   a=j/32*math.tau+t*.6;x=230+140*math.cos(a);y=230+140*math.sin(a);txt(disc,ch,(x,y),16,'white','serif')
  compose(im,disc,(250,40,460,460),angle=t*25)
 elif MODE=='x-opening':
  src=S.video(t);mask=Image.new('L',(W,H));md=ImageDraw.Draw(mask);width=int(2+clamp((t-.4)/4.6)*H*1.8);md.line((0,H,W,0),fill=255,width=width);md.line((0,0,W,H),fill=255,width=width);im=masked(src,im,mask)
 elif MODE=='album-heart':
  im=bg('#f2f2f1');d=ImageDraw.Draw(im);txt(im,'MY FAVORITE ALBUMS',(480,42),40,'#222222');positions=C['heart_positions']
  cards=[]
  for j,(x,y) in enumerate(positions):
   card=Image.new('RGB',(100,100),'white');dd=ImageDraw.Draw(card);dd.rectangle((1,1,98,98),outline='#222222',width=1)
   if t>1.5+j*.12:card.paste(S.still(j+4).resize((92,92)),(4,4))
   compose(im,card,(x,y,100,100));cards.append(card)
  if 5<t<8.5 or t>10:
   k=0 if t<8.5 else 5;p=math.sin(math.pi*clamp((t-5)/3.5)) if t<8.5 else ease((t-10)/1);size=100+420*p;compose(im,cards[k],(480-size/2,285-size/2,size,size))
 elif MODE=='anime-window':
  src=S.video(t)
  if t<3:im=src
  elif t<3.25:
   im=src;d=ImageDraw.Draw(im)
   for x,y in C['eye_positions']:d.ellipse((x-15,y-15,x+15,y+15),fill='white')
  elif t<9:
   p=ease((t-3.25)/.8);mainw=960-440*p;mainh=540-250*p;compose(im,src,((W-mainw)/2,(H-mainh)/2,mainw,mainh));d=ImageDraw.Draw(im);d.rectangle(((W-mainw)/2,(H-mainh)/2,(W+mainw)/2,(H+mainh)/2),outline='white',width=2)
   for j,(x,y) in enumerate([(10,15),(710,15),(10,385),(710,385)]):compose(im,S.still(j+4),(x+(1-p)*(1000 if j%2 else -1000),y,240,135))
  else:
   p=ease((t-9)/1.2);compose(im,src,((1-p)*220,(1-p)*125,520+440*p,290+250*p))
 return im

def title(s):
 im=bg('white');txt(im,s,(480,270),45,'#171717');return im

def render(preview=False):
 fps=24 if preview else C['fps'];size=(960,540) if preview else tuple(C['resolution']);name='preview.mp4' if preview else 'film.mp4';ff=imageio_ffmpeg.get_ffmpeg_exe();out=ROOT/name
 cmd=[ff,'-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','pipe:0']
 music=ROOT/'assets/music.wav'
 if music.exists():cmd+=['-i',str(music)]
 cmd+=['-vf',f'scale={size[0]}:{size[1]}:flags=lanczos','-c:v','h264_nvenc','-preset','p4','-cq','20','-pix_fmt','yuv420p']
 if music.exists():cmd+=['-c:a','aac','-b:a','192k','-af',f'afade=t=in:d=0.15,afade=t=out:st={D-.5}:d=0.5']
 cmd+=['-t',str(D),'-movflags','+faststart',str(out)]
 proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
 try:
  for i in range(round(D*fps)):proc.stdin.write(np.asarray(frame(i/fps).convert('RGB')).tobytes())
 finally:proc.stdin.close()
 if proc.wait()!=0:raise RuntimeError('FFmpeg failed')
 print(out)
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--preview',action='store_true');a.add_argument('--time',type=float);args=a.parse_args()
 if args.time is not None:frame(args.time).save(ROOT/'frame.png')
 else:render(args.preview)
