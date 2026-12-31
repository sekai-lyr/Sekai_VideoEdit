---
name: video-lyric-pv
description: 使用JIZURA制作歌词PV、动态文字排版与节拍同步视频；用户指定歌词PV制作插件或要求此类视频时使用。
---

# 歌词PV制作

先读README.md和UPSTREAM.json，再按PROMPT.txt执行。基于852wa/JIZURA v0.13.0，保留原版，不虚构MCP或自动导出API。

1. 定位用户歌词、音乐与输出目录；没有必要输入时先完成可编辑文字项目，缺失项说明清楚。默认9:16、1080p、30fps、120BPM、固定seed，用户设置优先。
2. 运行 `python scripts/prepare_project.py 歌词.txt 输出目录 --title 歌名 --bpm 120 --aspect 9:16 --seed 20261111`。工作目录设为本SKILL.md目录。输出原歌词、可导入JIZURA项目、简体中文制作器及说明；音乐需另行导入。SRT/VTT用制作器原生导入，脚本只接收TXT/LRC。
3. 中文制作器是vendor/JIZURA/zh-hans/index.html；用户可手动打开。仅在用户明确要求浏览器控制时自动操作；不擅自连接浏览器。先检查节拍/逐行时刻，预览，再保存工程和导出。
4. MP4由原版制作器的WebCodecs导出。不能只有JSON就声称已导出视频。AE面板与CEP包保留在vendor/JIZURA；未要求时不安装、不改注册表。上游AE与浏览器表现有差异，不承诺逐像素一致。
5. 交付工程、实际成片或明确未导出状态、来源和验证。保留MIT及第三方声明；歌词/歌曲不因MIT自动获得授权。省token直接复用已封装入口，只按需读对应源码。
