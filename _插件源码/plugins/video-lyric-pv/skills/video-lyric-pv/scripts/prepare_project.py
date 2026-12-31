"""Prepare an editable JIZURA import project using its documented mergeProject format."""
import argparse,json,shutil
from pathlib import Path

def main():
 p=argparse.ArgumentParser(description='生成JIZURA歌词PV可编辑项目');p.add_argument('lyrics',type=Path);p.add_argument('output',type=Path);p.add_argument('--title',default='歌词PV');p.add_argument('--artist',default='');p.add_argument('--bpm',type=float,default=120);p.add_argument('--seed',type=int,default=20261111);p.add_argument('--aspect',choices=['16:9','9:16','1:1','4:3','3:4','4:5','21:9'],default='9:16');a=p.parse_args()
 lyrics=a.lyrics.read_text('utf-8-sig').strip()
 if not lyrics:raise ValueError('歌词不能为空')
 if a.bpm<=0:raise ValueError('BPM必须大于零')
 root=Path(__file__).resolve().parents[1];up=root/'vendor/JIZURA';a.output.mkdir(parents=True,exist_ok=True)
 project={'version':1,'timingOrder':2,'appVersion':(up/'VERSION').read_text().strip(),'title':a.title,'artist':a.artist,'lyrics':lyrics,'style':'noir','lang':'zh-Hans','seed':a.seed,'aspect':a.aspect,'res':1080,'fps':30,'horror':False,'extra':False,'wa':True,'typo':True,'kinetic':True,'timing':{'bpm':a.bpm,'offset':0.4,'snap':True,'tail':0.9,'lineTimes':{},'lineScale':1}}
 (a.output/'project.jizura.json').write_text(json.dumps(project,ensure_ascii=False,indent=2),'utf8');(a.output/'歌词.txt').write_text(lyrics+'\n','utf8');shutil.copy2(up/'zh-hans/index.html',a.output/'制作器.html')
 for f in ['LICENSE','THIRD_PARTY_NOTICES.md']:shutil.copy2(up/f,a.output/f)
 (a.output/'使用说明.md').write_text('# 歌词PV制作\n\n1. 手动打开制作器.html。\n2. 用“打开/读取项目”导入project.jizura.json。\n3. 导入自己的音乐；自动节拍不能代替逐行听校，必要时按Space手动同步。\n4. 预览动态文字，锁定满意行后再调整其余行。\n5. 保存项目并导出MP4；需要AE工程时使用AE数据导出，再由上游AE面板导入。\n\n本目录只有可编辑项目，没有假装已导出的MP4。音乐必须在制作器中另行导入；项目JSON不嵌入音频。MP4导出依赖浏览器WebCodecs与本机编码支持。歌词和曲目在制作器内本地处理；字体可能从Google Fonts下载。\n','utf8')
 print(json.dumps({'project':str(a.output/'project.jizura.json'),'editor':str(a.output/'制作器.html'),'seed':a.seed},ensure_ascii=True))
if __name__=='__main__':main()
