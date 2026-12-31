"""Decode the entire finished movie and create actual-output contact frames."""
import argparse, hashlib, json, re, subprocess, shutil
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import imageio_ffmpeg
import numpy as np

def main():
    parser=argparse.ArgumentParser();parser.add_argument('project',type=Path);args=parser.parse_args()
    p=args.project.resolve().parent;c=json.loads(args.project.read_text(encoding='utf8'));film=p/'film.mp4';ff=imageio_ffmpeg.get_ffmpeg_exe()
    run=subprocess.run([ff,'-hide_banner','-nostats','-progress','pipe:1','-i',str(film),'-af','volumedetect','-f','null','-'],capture_output=True)
    log=run.stderr.decode('utf8','replace');progress=run.stdout.decode('utf8','replace')
    size=re.search(r'Video:.*? (\d{3,5})x(\d{3,5})',log);fps=re.search(r'(\d+(?:\.\d+)?) fps',log)
    duration=re.search(r'Duration: (\d+):(\d+):(\d+\.\d+)',log);dur=sum(float(x)*f for x,f in zip(duration.groups(),[3600,60,1]))
    frames=int(re.findall(r'frame=(\d+)',progress)[-1]);peak=float(re.search(r'max_volume: ([-\d.]+) dB',log).group(1))
    mean=float(re.search(r'mean_volume: ([-\d.]+) dB',log).group(1))
    report={'file':'film.mp4','sha256':hashlib.sha256(film.read_bytes()).hexdigest(),'bytes':film.stat().st_size,'width':int(size[1]),'height':int(size[2]),'fps':float(fps[1]),'duration':dur,'decoded_frames':frames,'decode_exit_code':run.returncode,'audio_stereo_48khz':'48000 Hz, stereo' in log,'audio_peak_dbfs':peak,'audio_mean_dbfs':mean,'expected_duration':c['duration'],'expected_frames':round(c['duration']*c['fps'])}
    def audio_samples(path):
        raw=subprocess.run([ff,'-v','error','-i',str(path),'-vn','-ar','16000','-ac','1','-f','f32le','-'],capture_output=True,check=True).stdout
        return np.frombuffer(raw,np.float32)
    original=audio_samples(p/'assets'/c['music']);encoded=audio_samples(film);n=min(len(original),len(encoded))
    correlation=float(np.corrcoef(original[:n],encoded[:n])[0,1])
    report.update(audio_source_correlation=correlation,audio_matches_declared_music=correlation>.98,music_tracks=c['music_tracks'])
    from audit_unique import audit
    report['uniqueness']=audit(c,p)
    checks=[report['uniqueness']['passed'],report['audio_matches_declared_music'],run.returncode==0,report['width']==c['width'],report['height']==c['height'],report['fps']==c['fps'],abs(dur-c['duration'])<.08,frames==report['expected_frames'],report['audio_stereo_48khz'],peak<0,mean>-50]
    report['media_checks_pass']=all(checks)
    times=c['review_times'];images=[]
    for i,t in enumerate(times):
        dest=p/f'frame-{i+1:02}.jpg'
        subprocess.run([ff,'-y','-v','error','-ss',str(t),'-i',str(film),'-frames:v','1','-update','1','-q:v','2',str(dest)],check=True,capture_output=True)
        im=Image.open(dest).convert('RGB');im.thumbnail((480,270));images.append(im)
    sheet=Image.new('RGB',(1440,620),'#12151c');draw=ImageDraw.Draw(sheet);font=ImageFont.truetype(str(p/'assets/NotoSansSC.ttf'),19)
    for i,im in enumerate(images):
        x=(i%3)*480;y=(i//3)*310;sheet.paste(im,(x,y));draw.text((x+12,y+278),f'{times[i]:.2f} s / {i+1:02}',font=font,fill='#e7dfce')
    sheet.save(p/'storyboard.jpg',quality=93);shutil.copy(p/('frame-01.jpg' if c['mode'] in ['screen','travel'] else 'frame-03.jpg'),p/'poster.jpg')
    subprocess.run([ff,'-y','-v','error','-i',str(film),'-vf','scale=960:540','-c:v','libx264','-preset','fast','-crf','23','-c:a','aac','-b:a','96k','-movflags','+faststart',str(p/'preview.mp4')],check=True,capture_output=True)
    report['review_frames_from_encoded_video']=times
    report['visual_review']='See storyboard and actual playback; structural checks do not grade aesthetics.'
    (p/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    if not report['media_checks_pass']:raise RuntimeError(json.dumps(report))
    print(f'{c["mode"]}: PASS, {frames} frames, audio peak {peak} dBFS',flush=True)

if __name__=='__main__':main()
