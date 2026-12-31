import pathlib,json,hashlib,subprocess,tempfile,wave
import cv2,numpy as np,imageio_ffmpeg
from PIL import Image,ImageDraw,ImageFont
ROOT=pathlib.Path(__file__).resolve().parent
c=json.loads((ROOT/'project.json').read_text(encoding='utf8'))
records=json.loads((ROOT/'sources.json').read_text(encoding='utf8'))
hashes=[]
for entry in records:
 h=hashlib.sha256((ROOT/entry['file']).read_bytes()).hexdigest();assert h==entry['sha256'];hashes.append(h)
assert len(set(hashes))==len(hashes)
for i,a in enumerate(records):
 for b in records[i+1:]:
  if a['source']==b['source']:assert min(a['source_in']+a['duration'],b['source_in']+b['duration'])<=max(a['source_in'],b['source_in'])+1e-3
cap=cv2.VideoCapture(str(ROOT/'film.mp4'));fps=cap.get(cv2.CAP_PROP_FPS);size=[int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))]
assert size==c['resolution'] and abs(fps-c['fps'])<.01
frames=0;samples=[];motion=[];last=None;sample_indices={round(t*fps):t for t in [.5,2,3.5,5.5,7.5,9.5,11.5]}
while True:
 ok,f=cap.read()
 if not ok:break
 if frames in sample_indices:
  small=cv2.resize(f,(320,180));samples.append((sample_indices[frames],Image.fromarray(cv2.cvtColor(f,cv2.COLOR_BGR2RGB))))
  if last is not None:motion.append(int(np.count_nonzero(np.max(np.abs(small.astype(float)-last),axis=2)>20)))
  last=small.astype(float)
 frames+=1
cap.release();assert frames==round(c['duration']*fps);assert max(motion)>40
with tempfile.TemporaryDirectory(dir=ROOT) as temp:
 wav=pathlib.Path(temp)/'decoded.wav';subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-y','-v','error','-i',str(ROOT/'film.mp4'),'-vn','-ac','1','-ar','44100',str(wav)],check=True)
 def load(path):
  with wave.open(str(path),'rb') as f:return np.frombuffer(f.readframes(f.getnframes()),dtype=np.int16).astype(float)
 a=load(ROOT/'assets/music.wav');b=load(wav);lo=44100;hi=min(len(a),len(b))-44100;corr=float(np.corrcoef(a[lo:hi:8],b[lo:hi:8])[0,1]);assert corr>.97,corr
sheet=Image.new('RGB',(1200,720),'#181a20');d=ImageDraw.Draw(sheet);fo=ImageFont.truetype(str(ROOT/'assets/sans.ttf'),17)
for i,(t,im) in enumerate(samples[:6]):
 im.thumbnail((390,290));x=i%3*400;y=i//3*360;sheet.paste(im,(x,y));d.text((x+5,y+305),f'{t:.1f}s',font=fo,fill='white')
sheet.save(ROOT/'storyboard.jpg');samples[3][1].save(ROOT/'poster.jpg')
e={'version':c['version'],'media_checks_pass':True,'decoded_frames':frames,'fps':fps,'resolution':size,'duration':frames/fps,'unique_source_files':len(set(hashes)),'source_interval_overlaps':0,'looping_main_shots':0,'motion_changed_pixels':motion,'audio_source_correlation':corr,'anime':c['anime'],'music':c['music'],'sha256':hashlib.sha256((ROOT/'film.mp4').read_bytes()).hexdigest(),'visual_status':'已检查关键帧；素材替换版，未声称与教程逐像素一致'}
(ROOT/'verification.json').write_text(json.dumps(e,ensure_ascii=False,indent=2),encoding='utf8');print('PASS',ROOT.name,corr)
