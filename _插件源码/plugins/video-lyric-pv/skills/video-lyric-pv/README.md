# 歌词PV制作

分类：视频剪辑特效。基于 https://github.com/852wa/JIZURA ，原项目v0.13.0；固定提交见UPSTREAM.json。插件0.1.1。

## 已封装能力

- 随附原版简体中文制作器、完整源码、AE脚本及CEP包。
- 用prepare_project.py从TXT/LRC生成可编辑导入项目，保存画幅、帧率、BPM和seed。
- 原版制作器负责随机/锁定文字动效、节拍和逐行时间调整、MP4/PNG/AE数据导出。

## 本地入口

`vendor/JIZURA/zh-hans/index.html` 可由用户手动打开。准备工程：

```powershell
python scripts/prepare_project.py 歌词.txt 输出目录 --title 歌名 --bpm 120 --aspect 9:16 --seed 20261111
```

随后在中文制作器导入project.jizura.json和音乐。不要将“准备JSON”视为“MP4渲染完成”。歌曲音频不嵌入JSON。
MP4导出取决于浏览器WebCodecs编码支持；字体可从Google Fonts下载，离线字体可能不同。未自动安装任何AE/CEP组件，也未控制浏览器。

示例工程：F:/Sekai_Data/Sekai_视频剪辑/8.歌词PV制作_JIZURA。上游MIT及第三方声明保留；详细原版能力与限制见vendor/JIZURA/README.md。
