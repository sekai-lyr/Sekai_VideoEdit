# 6.岁月回忆旅行 · 你的名字 × 秒速五厘米

3.2.0 不重复素材修订：1920×1080、30fps、16.000秒，15个独立主镜头、36格独立照片墙画面。

歌曲：前前前世；One more time, One more chance。素材不足时缩短成片，不循环凑时长。每段按自己的局部时间连续播放；照片墙与后续主镜头分开选材，源区间不重叠。

运行 `python audit_unique.py project.json` → `python render.py project.json --frames` → `python render.py project.json` → `python verify.py project.json`。

film.mp4为正式成片，preview.mp4为预览。project.shots是唯一时间表；assets/sources.json记录每段原片入点和scene_id。uniqueness.json检查重复文件内容、重复源场景标识、源区间重叠及循环；verification.json同时检查全片解码和实际歌曲匹配。自动查重不等于识别所有语义相似画面，未声称已人工完整播放。

完整约束见PROMPT.txt。Python/FFmpeg可重渲染工程，字体见assets/OFL.txt；原动画和歌曲版权归各原权利人。
