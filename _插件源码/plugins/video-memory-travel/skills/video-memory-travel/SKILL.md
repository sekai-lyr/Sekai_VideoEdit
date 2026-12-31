---
name: video-memory-travel
description: 制作岁月回忆旅行动漫剪辑，默认横屏完整构图并使用对应动漫歌曲；附可重渲染工程与提示词。
---

# 岁月回忆旅行

3.2.0。复制template完整工程；读project.json、timeline.json、assets/sources.json和assets/music.json，再复用render.py。详细复现标准见template/PROMPT.txt。

1. 默认1920×1080、16:9、30fps；用户明确要求才竖屏。从原横屏素材取镜，主画面contain完整保留，不能拉伸旧9:16成片或放大切脸。横屏重排文字、屏风和环绕人物。
2. 本例主题「你的名字 × 秒速五厘米」。画面用真实连续动画，逐镜来源及原尺寸见sources.json。素材中的原字幕和宣传标须检查；不自动接管浏览器。
3. 音乐从assets/music.wav读取，真实歌曲及截取时间见music.json；优先对应动漫原唱OP/ED/插曲。不能继续通用合成音乐、不能只改曲名，缺音源应报错。跨作品可按段换歌。
4. 快切读取实际音轨瞬态候选cut_times；换歌重算并复核听感。连续屏风/环绕保留效果结构。文字后层→人物→文字前层保证真实遮挡。
5. python render.py project.json --frames；看关键帧后完整render，再python verify.py project.json。正式film.mp4为1920×1080，预览960×540；全片解码、时长和音频检查通过。未播放/聆听不声称完成听感验收。
6. 修改先重渲染工程，再同步template与Obsidian的PROMPT正文并逐字核验，通过CLI重装，不改缓存。保留完整素材/字体/seed以跨模型复现；不凭文字承诺逐像素相同。素材与歌曲权利见CREDITS。


## 全片不重复（强制）

不重复硬约束：一支成片从头到尾，每个源镜头只分配一次；每个照片墙格使用独立画面，照片墙素材不得再用于后续主镜头。禁止以改文件名、换裁切、镜像或调色冒充新素材，禁止images取模轮播和视频帧取模循环。音轨不变时也不能为凑时长重复画面，优先找不同镜头；素材不够则缩短成片，并重新淡出音乐。

执行时只用project.shots中的唯一镜头表，start/end是成片上的唯一展示区间；视频按t-start从局部零点向前播放，超出片段帧数立即报错。outgoing hold只允许在紧邻转场中保留上一镜头的末端，不允许重新播放上一段。灰度/彩色同源蒙版是一次镜头的同步分层，不算两次镜头；照片墙的一格连续存在属于一个展示区间，不能在另一个格或之后的段落再使用。

素材记录必须包含真实source URL、source_in、duration、scene_id、role。对同一源片的使用区间进行两两重叠检查，对素材内容SHA256查重，对scene_id和时间表查重。source_in不同不必然代表不同镜头；筛选时还需比较源画面指纹、排查预告本身重复剪入的画面。照片墙必须逐格检查，不能模16反复填36格。复用audit_unique.py，不只在提示词写一句“不要重复”。

验收先运行python audit_unique.py project.json，再渲染和运行verify.py；uniqueness.json及verification.uniqueness必须passed，重复素材哈希数、重复scene_id数、源区间重叠数、循环镜头数都为0。自动检查覆盖素材哈希、已记录源区间及镜头时间表，不假称能识别所有语义相似画面；仍须看真实成片抽帧/接缝。交付素材包中去掉本工程自行生成而已停用的clip-*.mp4与wall-*.jpg，不能夹带旧循环版本。
