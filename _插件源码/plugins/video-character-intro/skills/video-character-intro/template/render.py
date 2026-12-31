"""Self-contained continuous anime footage renderer. No browser or network required."""
import argparse,json,subprocess,shutil,hashlib
from pathlib import Path
import cv2,numpy as np
from PIL import Image,ImageDraw,ImageFont

def ease(x):
 x=np.clip(x,0,1);return float(x*x*(3-2*x))

def contain(im,w,h):
 scale=min(w/im.shape[1],h/im.shape[0]);v=cv2.resize(im,(round(im.shape[1]*scale),round(im.shape[0]*scale)))
 out=np.zeros((h,w,3),np.uint8);x=(w-v.shape[1])//2;y=(h-v.shape[0])//2;out[y:y+v.shape[0],x:x+v.shape[1]]=v;return out

class Renderer:
 def __init__(self,c,root):
  self.c=c;self.root=root;self.w,self.h=c['working_size'];self.caps={};self.last={}
  self.font=root/'assets/font.ttf';self.yy,self.xx=np.indices((self.h,self.w),dtype=np.float32)
 def video(self,i,local,freeze=False):
  s=self.c['shots'][i];name=s['file']
  if name not in self.caps:self.caps[name]=cv2.VideoCapture(str(self.root/'assets'/name))
  cap=self.caps[name];frame=int((min(local,.18) if freeze else local)*30)
  if frame>=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)):raise ValueError('Source exhausted: '+name)
  if self.last.get(name)!=frame-1:cap.set(cv2.CAP_PROP_POS_FRAMES,frame)
  ok,im=cap.read();self.last[name]=frame
  if not ok:raise ValueError('Cannot read '+name)
  return contain(im,self.w,self.h)
 def text(self,im,text,xy,size=30,color=(255,255,255)):
  p=Image.fromarray(cv2.cvtColor(im,cv2.COLOR_BGR2RGB));d=ImageDraw.Draw(p);d.text(xy,text,font=ImageFont.truetype(str(self.font),size),fill=color,stroke_width=1,stroke_fill=(15,20,30));return cv2.cvtColor(np.array(p),cv2.COLOR_RGB2BGR)
 def card(self,bg,im,quad):
  h,w=im.shape[:2];m=cv2.getPerspectiveTransform(np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]]),np.float32(quad))
  layer=cv2.warpPerspective(im,m,(self.w,self.h));mask=cv2.warpPerspective(np.ones((h,w),np.uint8)*255,m,(self.w,self.h));bg[mask>0]=layer[mask>0];cv2.polylines(bg,[np.int32(quad)],True,(245,245,245),2,cv2.LINE_AA);return bg
 def frame(self,t):
  c=self.c;w,h=self.w,self.h;i=max(k for k,s in enumerate(c['shots']) if s['start']<=t);s=c['shots'][i];u=t-s['start'];p=u/(s['end']-s['start']);kind=c['effect'];im=self.video(i,u,kind=='freeze' and u>.18);source=im.copy();bg=(im.astype(np.float32)*.22).astype(np.uint8)
  if kind=='travel':
   # One unique shot continuously slides from a small fragment into its full frame.
   a=ease(u/.35);width=int(w*(.52+.48*a));height=int(h*(.48+.52*a));v=contain(im,width,height);x=int((w-width)/2+(1-a)*w*.45*(-1 if i%2 else 1));y=(h-height)//2
   x=max(0,min(w-width,x));bg[y:y+height,x:x+width]=v;cv2.rectangle(bg,(x,y),(x+width-1,y+height-1),(238,243,255),2)
   im=bg
   if u<.45:
    fragmented=np.zeros_like(im)
    for k in range(5):
     left=k*w//5;right=(k+1)*w//5;off=int((1-ease(u/.45))*h*.8*(1 if k%2 else -1));band=im[:,left:right];mat=np.float32([[1,0,0],[0,1,off]]);fragmented[:,left:right]=cv2.warpAffine(band,mat,(right-left,h))
    im=fragmented
  elif kind=='freeze':
   gray=cv2.cvtColor(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),cv2.COLOR_GRAY2BGR);bg=(gray*.22).astype(np.uint8);a=ease(u/.45);x=int((1-a)*w*.75);quad=[[100+x,75],[w-95+x,52],[w-75+x,h-70],[80+x,h-45]];im=self.card(bg,im,quad)
   for y in [int(h*.22),int(h*.72)]:cv2.rectangle(im,(0,y),(w,y+22),(20,25,42),-1)
   im=self.text(im,'STILL / '+f'{i+1:02d}',(40,h-45),22)
  elif kind=='mirror':
   a=ease(u/.6);im=np.zeros_like(im)
   for k in range(3):
    strip=contain(source,w,h//3);strip=cv2.flip(strip,1 if k==1 else 0) if a<.85 else strip
    mat=cv2.getRotationMatrix2D((w/2,h/6),(1-a)*(38 if k%2 else -38),1);strip=cv2.warpAffine(strip,mat,(w,h//3));im[k*h//3:(k+1)*h//3]=strip
   if a>.85:im=cv2.addWeighted(im,1-(a-.85)/.15,source,(a-.85)/.15,0)
  elif kind=='water':
   gray=cv2.cvtColor(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),cv2.COLOR_GRAY2BGR);im=cv2.addWeighted(im,.5,gray,.5,0)
   displacement=(np.sin(self.yy*.07-t*3)+np.sin(self.yy*.021+t*1.3))*3.5*(self.yy/h)**2
   im=cv2.remap(im,self.xx+displacement,self.yy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
   overlay=np.zeros_like(im);overlay[:,:,0]=45;overlay[:,:,1]=26;im=cv2.addWeighted(im,.88,overlay,.12,0)
   # Original editable captions, explicitly not quoted lyrics.
   text=c['captions'][i];tx=45+int(9*np.sin(t));ty=h//2-15+int(5*np.sin(t*1.2));im=self.text(im,text,(tx,ty),38)
   for k in range(4):cv2.ellipse(im,(int(w*(.25+k*.18)),int(h*.83)),(int(55+18*np.sin(t+k)),7),0,0,360,(150,165,178),1,cv2.LINE_AA)
  elif kind=='mask':
   a=ease(u/.42);gray=cv2.cvtColor(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),cv2.COLOR_GRAY2BGR);im0=(gray*.42).astype(np.uint8)
   # Alternating diagonal aperture and layered card masks.
   mask=np.zeros((h,w),np.uint8);cx=int(w*(.12+.76*a));poly=np.int32([[cx-w//4,-10],[cx+w//4,-10],[cx+w//4+h//3,h],[cx-w//4+h//3,h]])
   cv2.fillPoly(mask,[poly],255)
   if p>.45:mask[:]=255
   im=np.where(mask[:,:,None]>0,im,im0)
   if u<.65:
    cv2.polylines(im,[poly],True,(246,241,224),3,cv2.LINE_AA)
    z=ease(u/.65);cw=int(w*(.45+.55*z));ch=int(h*(.45+.55*z));x=int((w-cw)/2);y=int((h-ch)/2);skew=int((1-z)*w*.07)
    im=self.card(im,source,[[x+skew,y],[x+cw,y+skew],[x+cw-skew,y+ch],[x,y+ch-skew]])
  elif kind=='intro':
   a=ease(u/.45);bg=(im*.16).astype(np.uint8);x=int((1-a)*w*.7);quad=[[int(w*.36)+x,38],[w-52+x,56],[w-35+x,h-48],[int(w*.34)+x,h-25]];im=self.card(bg,im,quad)
   name=c['names'][i];im=self.text(im,f'{i+1:02d}',(42,65),76,(177,203,230));im=self.text(im,name,(48,185),38);im=self.text(im,c['anime'],(50,240),22,(200,215,230));cv2.line(im,(50,290),(int(w*.29),290),(213,231,240),2)
  # restrained footer on all films; no UI labels or template placeholders.
  im=self.text(im,c['anime'],(30,h-29),16,(214,221,230))
  fade=min(1,t/.18,(c['duration']-t)/.45);return (im*np.clip(fade,0,1)).astype(np.uint8)

def main():
 p=argparse.ArgumentParser();p.add_argument('project',nargs='?',default='project.json');p.add_argument('--frames',action='store_true');a=p.parse_args();path=Path(a.project).resolve();root=path.parent;c=json.loads(path.read_text('utf8'));r=Renderer(c,root)
 if a.frames:
  sheet=Image.new('RGB',(960,180*4),(18,22,30))
  for k,t in enumerate(np.linspace(.25,c['duration']-.6,12)):
   im=Image.fromarray(cv2.cvtColor(r.frame(float(t)),cv2.COLOR_BGR2RGB));im.thumbnail((320,180));sheet.paste(im,((k%3)*320,(k//3)*180))
  sheet.save(root/'storyboard.jpg');Image.fromarray(cv2.cvtColor(r.frame(1.),cv2.COLOR_BGR2RGB)).save(root/'frame.png');return
 ff=shutil.which('ffmpeg')
 if not ff:raise RuntimeError('Install FFmpeg and add to PATH')
 w,h=c['working_size'];n=round(c['duration']*30)
 cmd=[ff,'-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r','30','-i','-','-i',str(root/'assets/music.wav'),'-map','0:v','-map','1:a','-vf','scale=1920:1080:flags=lanczos','-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-t',str(c['duration']),'-movflags','+faststart',str(root/'film.mp4')]
 proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
 try:
  for k in range(n):proc.stdin.write(r.frame(k/30).tobytes())
 finally:proc.stdin.close()
 if proc.wait():raise RuntimeError('FFmpeg failed')
 subprocess.run([ff,'-v','error','-y','-i',str(root/'film.mp4'),'-vf','scale=960:540','-c:v','libx264','-crf','25','-c:a','aac',str(root/'preview.mp4')],check=True)
 print(root.name,'rendered',flush=True)
if __name__=='__main__':main()
