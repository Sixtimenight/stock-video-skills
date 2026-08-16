# TikTok 股票走势视频制作规范

## 画面

- 画布：1080×1920，9:16，30fps。
- 时长：36 秒。
- 背景：深海军蓝渐变，低对比网格和轻微暗角。
- 标题：顶部两行，第一行 POV: You invested $1,000 in，第二行使用橙色大写标的名。
- 副标题：HODL THROUGH THE VOLATILITY。
- 信息区：左侧 STARTING CASH，右侧 RETURN、当前金额、日期。
- 曲线：全历史压缩到固定横轴，不做视口滑动；本金以下用绿色，盈利用橙色。
- 终点：虚线指示线、发光终点、金额标签和日期 pill。
- 结尾：约 4 秒暗场卡 FINAL RETURN、回报率、$1,000 -> final value、年份范围和 ticker。
- 底部：Historical simulation • SYMBOL daily close • no fees 与 Not investment advice。

## 字体与音频

- 优先使用项目原始素材目录中的 Alibaba PuHui Ti Heavy 与 Regular。
- 沿用项目内从“活化石”参考视频提取的 36 秒 BGM；视频编码完成后再合成音轨。
- 统一输出 H.264 + AAC，AAC 44.1kHz、立体声。

## 文件命名

    06_数据/2026-08-14_input_TikTok_{slug}.json
    06_数据/2026-08-14_snapshot_{slug}_{symbol}_{start}_to_{end}.json
    07_产出物/2026-08-14_TikTok_{slug}_what-if_36s_v01.mp4
    07_产出物/2026-08-14_TikTok_{slug}_preview_36s_v01.jpg

新版本递增 v02、v03，不覆盖已有成片。
