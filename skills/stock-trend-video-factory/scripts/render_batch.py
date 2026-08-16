from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, features
except ImportError as exc:  # Keep --help usable before installation finishes.
    np = None
    Image = ImageDraw = ImageFilter = ImageFont = None
    _IMPORT_ERROR = exc
else:
    _IMPORT_ERROR = None


W, H = 1280, 720
FPS = 30
DEFAULT_DURATION = 20.0
PRINCIPAL = 1_000_000.0

BG_TOP = (11, 18, 25)
BG_BOTTOM = (7, 13, 18)
GRID = (29, 40, 49)
TEXT = (233, 238, 242)
MUTED = (141, 153, 162)
PINK = (255, 62, 139)
GREEN = (28, 229, 144)
TEXT_STROKE = (4, 9, 14)


DEFAULT_TARGETS = [
    {
        "slug": "tulip",
        "name": "郁金香",
        "kind": "year",
        "start_title": "1634年",
        "header": "1634—1637 · 郁金香狂热",
        "mode": "历史泡沫代理",
        "bankrupt": True,
        "final_note": "1637年泡沫破裂 · 合约价值近乎归零",
        "sources": [
            "https://www.aeaweb.org/articles?id=10.1257/jep.4.2.35",
            "https://insights.som.yale.edu/insights/classroom-insights-lessons-from-the-first-stock-bubble",
        ],
        "anchors": [
            {"time": 1634, "value": 1.0, "phase": "普通花卉 · 市场尚未发热"},
            {"time": 1636, "value": 3.0, "phase": "合约交易扩张 · 价格开始加速"},
            {"time": 1636.8, "value": 25.0, "phase": "郁金香狂热 · 泡沫膨胀"},
            {"time": 1637, "value": 0.0, "phase": "泡沫破裂 · 价值断崖归零"},
        ],
    },
    {
        "slug": "mississippi",
        "name": "密西西比公司",
        "kind": "year",
        "start_title": "1717年",
        "header": "1717—1720 · 密西西比泡沫",
        "mode": "历史泡沫代理",
        "bankrupt": True,
        "final_note": "1720年崩盘 · 公司进入政府接管",
        "sources": [
            "https://www.mshistorynow.mdah.ms.gov/issue/john-law-and-the-mississippi-bubble-1718-1720",
            "https://www.aeaweb.org/articles?id=10.1257/jep.4.2.35",
        ],
        "anchors": [
            {"time": 1717, "value": 1.0, "phase": "殖民计划启动 · 估值仍很克制"},
            {"time": 1719, "value": 4.0, "phase": "纸币与股票联动 · 泡沫升温"},
            {"time": 1720.2, "value": 30.0, "phase": "全民追涨 · 资产价格脱离现实"},
            {"time": 1720.8, "value": 0.0, "phase": "挤兑崩盘 · 破产清算"},
        ],
    },
    {
        "slug": "voc",
        "name": "荷兰东印度公司",
        "kind": "year",
        "start_title": "1602年",
        "header": "1602—1799 · VOC 的兴衰",
        "mode": "历史公司代理",
        "bankrupt": True,
        "final_note": "1799年解散 · 资产与债务由国家接管",
        "sources": [
            "https://www.britannica.com/topic/Dutch-East-India-Company",
            "https://www.rijksmuseum.nl/en/stories/history-of-the-netherlands/story/the-voc",
        ],
        "anchors": [
            {"time": 1602, "value": 1.0, "phase": "特许成立 · 全球贸易蓝图启动"},
            {"time": 1650, "value": 4.0, "phase": "香料与航运扩张 · 海上霸权形成"},
            {"time": 1720, "value": 12.0, "phase": "帝国高位 · 现金流仍很丰厚"},
            {"time": 1750, "value": 5.0, "phase": "战争与腐败 · 长期回撤开始"},
            {"time": 1799, "value": 0.0, "phase": "公司解散 · 破产清算"},
        ],
    },
    {
        "slug": "railway_mania",
        "name": "英国铁路",
        "kind": "year",
        "start_title": "1843年",
        "header": "1843—1850 · 铁路狂热",
        "mode": "历史行业代理",
        "bankrupt": False,
        "final_note": "泡沫退潮 · 铁路行业并未消失",
        "sources": [
            "https://www.britannica.com/event/Railway-Mania",
            "https://www.quceh.org.uk/uploads/1/0/5/5/10558478/wp20-07.pdf",
        ],
        "anchors": [
            {"time": 1843, "value": 1.0, "phase": "铁路愿景出现 · 早期布局"},
            {"time": 1845, "value": 5.0, "phase": "议会审批潮 · 全民申购"},
            {"time": 1846, "value": 12.0, "phase": "铁路狂热 · 估值冲上高位"},
            {"time": 1847, "value": 1.0, "phase": "利率上升 · 泡沫快速退潮"},
            {"time": 1850, "value": 0.75, "phase": "行业留存 · 进入长期修复"},
        ],
    },
    {
        "slug": "silver",
        "name": "白银",
        "kind": "year",
        "start_title": "1971年",
        "header": "1971—2026 · 白银周期",
        "mode": "商品价格代理",
        "bankrupt": False,
        "final_note": "1979—1980年猎杀泡沫 · 之后多轮周期重启",
        "sources": [
            "https://www.silverinstitute.org/silver-price-history/",
            "https://www.federalreservehistory.org/essays/hunt-brothers-corner-the-silver-market",
        ],
        "anchors": [
            {"time": 1971, "value": 1.0, "phase": "货币体系变化 · 白银周期启动"},
            {"time": 1979, "value": 2.5, "phase": "投机资金涌入 · 价格加速"},
            {"time": 1980, "value": 9.0, "phase": "猎杀白银 · 泡沫冲顶"},
            {"time": 1980.2, "value": 1.1, "phase": "保证金收紧 · 价格断崖"},
            {"time": 2011, "value": 5.0, "phase": "新一轮商品牛市 · 再次冲高"},
            {"time": 2015, "value": 2.0, "phase": "周期退潮 · 进入低谷"},
            {"time": 2026, "value": 4.2, "phase": "工业需求与避险情绪 · 周期回升"},
        ],
    },
    {
        "slug": "oil",
        "name": "原油",
        "kind": "year",
        "start_title": "1970年",
        "header": "1970—2026 · 原油超级周期",
        "mode": "商品价格代理",
        "bankrupt": False,
        "final_note": "危机、崩盘与供需重置 · 周期始终反复",
        "sources": [
            "https://www.eia.gov/finance/markets/crudeoil/specialtopics.php",
            "https://www.imf.org/en/Publications/fandd/issues/Series/Back-to-Basics/Commodity-Prices",
        ],
        "anchors": [
            {"time": 1970, "value": 1.0, "phase": "低价时代 · 能源需求开始扩张"},
            {"time": 1973, "value": 2.0, "phase": "第一次石油危机 · 价格跃升"},
            {"time": 1980, "value": 5.0, "phase": "第二次危机 · 超级周期高位"},
            {"time": 1986, "value": 1.5, "phase": "供给过剩 · 价格断崖"},
            {"time": 2008, "value": 7.0, "phase": "全球增长 · 油价再冲顶"},
            {"time": 2020, "value": 0.8, "phase": "需求冻结 · 历史性暴跌"},
            {"time": 2022, "value": 3.8, "phase": "供给冲击 · 快速反弹"},
            {"time": 2026, "value": 3.1, "phase": "能源转型与传统需求 · 高位震荡"},
        ],
    },
    {
        "slug": "copper",
        "name": "铜",
        "kind": "year",
        "start_title": "1990年",
        "header": "1990—2026 · 铜博士周期",
        "mode": "商品价格代理",
        "bankrupt": False,
        "final_note": "基建、金融危机与能源转型 · 高波动上行",
        "sources": [
            "https://www.usgs.gov/centers/national-minerals-information-center/copper-statistics-and-information",
            "https://www.lme.com/en/Metals/Non-ferrous/LME-Copper",
        ],
        "anchors": [
            {"time": 1990, "value": 1.0, "phase": "工业金属 · 周期仍在低位"},
            {"time": 2008, "value": 3.8, "phase": "全球基建扩张 · 需求冲高"},
            {"time": 2009, "value": 1.6, "phase": "金融危机 · 铜价深度回撤"},
            {"time": 2011, "value": 4.2, "phase": "复苏交易 · 再创新高"},
            {"time": 2016, "value": 1.3, "phase": "中国去库存 · 周期低谷"},
            {"time": 2021, "value": 3.5, "phase": "新能源叙事 · 供需再平衡"},
            {"time": 2026, "value": 4.5, "phase": "电气化需求 · 高位震荡上行"},
        ],
    },
    {
        "slug": "nokia",
        "name": "诺基亚",
        "kind": "year",
        "start_title": "1998年",
        "header": "1998—2026 · 诺基亚的失速",
        "mode": "公司兴衰代理",
        "bankrupt": False,
        "final_note": "功能机王者退潮 · 品牌与业务重组后仍存续",
        "sources": [
            "https://www.britannica.com/money/Nokia",
            "https://www.nokia.com/about-us/company/our-history/",
        ],
        "anchors": [
            {"time": 1998, "value": 1.0, "phase": "移动通信扩张 · 龙头崛起"},
            {"time": 2000, "value": 8.0, "phase": "功能机霸主 · 估值加速"},
            {"time": 2007, "value": 14.0, "phase": "全球市场高位 · 蓝筹幻觉"},
            {"time": 2012, "value": 1.2, "phase": "智能机转型失速 · 市值坍塌"},
            {"time": 2013, "value": 0.8, "phase": "手机业务出售 · 旧叙事终结"},
            {"time": 2026, "value": 0.7, "phase": "转向网络设备 · 低位重组"},
        ],
    },
    {
        "slug": "kodak",
        "name": "柯达",
        "kind": "year",
        "start_title": "1975年",
        "header": "1975—2012 · 柯达的胶片陷阱",
        "mode": "公司兴衰代理",
        "bankrupt": True,
        "final_note": "2012年破产保护 · 原股权归零",
        "sources": [
            "https://www.britannica.com/money/Eastman-Kodak-Company",
            "https://www.sec.gov/Archives/edgar/data/31235/000119312512035603/d279010d8k.htm",
        ],
        "anchors": [
            {"time": 1975, "value": 1.0, "phase": "胶片帝国 · 数字相机已经出现"},
            {"time": 1999, "value": 5.0, "phase": "品牌高位 · 胶片利润仍在"},
            {"time": 2004, "value": 3.0, "phase": "数字化加速 · 核心业务承压"},
            {"time": 2012, "value": 0.0, "phase": "破产保护 · 原股权归零"},
        ],
    },
    {
        "slug": "yahoo",
        "name": "雅虎",
        "kind": "year",
        "start_title": "1996年",
        "header": "1996—2017 · 雅虎从门户到退场",
        "mode": "公司兴衰代理",
        "bankrupt": True,
        "final_note": "2017年被收购 · 原股票终止交易",
        "sources": [
            "https://www.britannica.com/money/Yahoo-Inc",
            "https://www.sec.gov/Archives/edgar/data/1011006/000119312517213290/d216030d8k.htm",
        ],
        "anchors": [
            {"time": 1996, "value": 1.0, "phase": "互联网门户 · 早期流量红利"},
            {"time": 2000, "value": 20.0, "phase": "互联网泡沫 · 估值冲顶"},
            {"time": 2002, "value": 2.0, "phase": "泡沫破裂 · 市值深度回撤"},
            {"time": 2007, "value": 7.0, "phase": "门户广告复苏 · 短暂修复"},
            {"time": 2012, "value": 2.5, "phase": "移动互联网竞争 · 再次失速"},
            {"time": 2017, "value": 0.0, "phase": "被收购 · 破产清算式退场"},
        ],
    },
    {
        "slug": "enron",
        "name": "安然",
        "kind": "year",
        "start_title": "1995年",
        "header": "1995—2001 · 安然神话",
        "mode": "公司崩盘代理",
        "bankrupt": True,
        "final_note": "2001年申请破产 · 股东价值归零",
        "sources": [
            "https://www.britannica.com/topic/Enron-Corporation",
            "https://time.com/6125253/how-the-enron-scandal-changed-american-business-forever/",
        ],
        "anchors": [
            {"time": 1995, "value": 1.0, "phase": "能源交易创新 · 资本市场追捧"},
            {"time": 1999, "value": 5.0, "phase": "增长神话 · 复杂金融工程"},
            {"time": 2000, "value": 8.0, "phase": "华尔街宠儿 · 估值高位"},
            {"time": 2001, "value": 0.0, "phase": "财务造假曝光 · 破产清算"},
        ],
    },
    {
        "slug": "wework",
        "name": "WeWork",
        "kind": "year",
        "start_title": "2019年",
        "header": "2019—2024 · WeWork 的估值坠落",
        "mode": "公司泡沫代理",
        "bankrupt": True,
        "final_note": "2023年申请破产 · 共享办公神话清算",
        "sources": [
            "https://www.reuters.com/business/wework-files-bankruptcy-protection-us-2023-11-07/",
            "https://www.sec.gov/Archives/edgar/data/1813756/000181375623000033/wework-s-1.htm",
        ],
        "anchors": [
            {"time": 2019, "value": 1.0, "phase": "独角兽估值 · IPO叙事启动"},
            {"time": 2021, "value": 6.0, "phase": "SPAC上市 · 估值短暂回光"},
            {"time": 2022, "value": 1.5, "phase": "加息与空置率 · 估值坍塌"},
            {"time": 2023, "value": 0.0, "phase": "申请破产 · 原股权归零"},
        ],
    },
    {
        "slug": "peloton",
        "name": "Peloton",
        "kind": "year",
        "start_title": "2019年",
        "header": "2019—2026 · Peloton 的疫情过山车",
        "mode": "公司周期代理",
        "bankrupt": False,
        "final_note": "居家健身退潮 · 订阅业务仍在修复",
        "sources": [
            "https://investor.onepeloton.com/financials/annual-reports-and-proxies/default.aspx",
            "https://www.reuters.com/technology/peloton-ceo-steps-down-company-cuts-jobs-2022-02-08/",
        ],
        "anchors": [
            {"time": 2019, "value": 1.0, "phase": "高端硬件 · 订阅模式启动"},
            {"time": 2020, "value": 7.0, "phase": "居家健身爆发 · 订单加速"},
            {"time": 2021, "value": 10.0, "phase": "疫情红利高位 · 估值冲顶"},
            {"time": 2022, "value": 0.5, "phase": "线下重启 · 需求断崖"},
            {"time": 2024, "value": 0.7, "phase": "裁员与重组 · 低位修复"},
            {"time": 2026, "value": 0.85, "phase": "订阅业务 · 仍在寻找第二曲线"},
        ],
    },
    {
        "slug": "zoom",
        "name": "Zoom",
        "kind": "year",
        "start_title": "2019年",
        "header": "2019—2026 · Zoom 的云端泡沫",
        "mode": "公司周期代理",
        "bankrupt": False,
        "final_note": "疫情峰值消退 · 企业软件重新定价",
        "sources": [
            "https://investors.zoom.us/financials/annual-reports-and-proxies/default.aspx",
            "https://www.sec.gov/Archives/edgar/data/1585521/000158552120000027/zm-20200131x10k.htm",
        ],
        "anchors": [
            {"time": 2019, "value": 1.0, "phase": "视频会议 · 上市初期"},
            {"time": 2020, "value": 8.0, "phase": "远程办公爆发 · 用户激增"},
            {"time": 2021, "value": 14.0, "phase": "云软件高位 · 估值冲顶"},
            {"time": 2022, "value": 3.0, "phase": "复工复课 · 估值重估"},
            {"time": 2024, "value": 2.0, "phase": "竞争加剧 · 增长放缓"},
            {"time": 2026, "value": 2.2, "phase": "企业软件 · 低位震荡修复"},
        ],
    },
    {
        "slug": "shopify",
        "name": "Shopify",
        "kind": "year",
        "start_title": "2015年",
        "header": "2015—2026 · Shopify 的高波动成长",
        "mode": "公司成长代理",
        "bankrupt": False,
        "final_note": "疫情冲高后重估 · 电商基础设施仍在扩张",
        "sources": [
            "https://www.shopify.com/investors/financials",
            "https://www.sec.gov/Archives/edgar/data/1594805/000159480522000012/shop-20211231.htm",
        ],
        "anchors": [
            {"time": 2015, "value": 1.0, "phase": "电商SaaS · IPO起步"},
            {"time": 2019, "value": 6.0, "phase": "商家生态扩张 · 成长加速"},
            {"time": 2021, "value": 35.0, "phase": "疫情电商红利 · 估值冲顶"},
            {"time": 2022, "value": 8.0, "phase": "利率上升 · 高估值坍塌"},
            {"time": 2024, "value": 25.0, "phase": "利润率改善 · 成长重新定价"},
            {"time": 2026, "value": 28.0, "phase": "商家基础设施 · 高位波动"},
        ],
    },
    {
        "slug": "uber",
        "name": "Uber",
        "kind": "year",
        "start_title": "2019年",
        "header": "2019—2026 · Uber 从烧钱到盈利",
        "mode": "公司成长代理",
        "bankrupt": False,
        "final_note": "疫情冲击后修复 · 平台网络效应继续放大",
        "sources": [
            "https://investor.uber.com/financials/default.aspx",
            "https://www.sec.gov/Archives/edgar/data/1543151/000154315119000014/uber-s1.htm",
        ],
        "anchors": [
            {"time": 2019, "value": 1.0, "phase": "平台上市 · 仍在烧钱换规模"},
            {"time": 2020, "value": 0.6, "phase": "出行冻结 · 估值短暂下探"},
            {"time": 2021, "value": 2.8, "phase": "需求重启 · 成长交易回归"},
            {"time": 2022, "value": 1.3, "phase": "加息与监管 · 再次回撤"},
            {"time": 2024, "value": 3.8, "phase": "自由现金流改善 · 重新定价"},
            {"time": 2026, "value": 4.8, "phase": "平台网络效应 · 盈利扩张"},
        ],
    },
    {
        "slug": "shark",
        "name": "鲨鱼",
        "kind": "ma",
        "start_title": "4.5亿年前",
        "header": "450 Ma—现代 · 鲨鱼的长周期",
        "mode": "演化繁盛度代理",
        "bankrupt": False,
        "final_note": "穿越五次大灭绝 · 现代海洋仍有多样分化",
        "sources": [
            "https://www.nhm.ac.uk/discover/shark-evolution-a-450-million-year-timeline.html",
            "https://australian.museum/publications/sharks/ancient-ones/",
        ],
        "anchors": [
            {"time": 450, "value": 1.0, "phase": "古海洋出现 · 早期形态分化"},
            {"time": 360, "value": 3.0, "phase": "泥盆纪海洋 · 捕食者崛起"},
            {"time": 252, "value": 0.8, "phase": "二叠纪末大灭绝 · 深度回撤"},
            {"time": 200, "value": 2.0, "phase": "中生代海洋 · 形态继续迭代"},
            {"time": 66, "value": 1.5, "phase": "白垩纪末事件 · 再次回撤"},
            {"time": 0, "value": 5.0, "phase": "现代海洋 · 多支系长期存续"},
        ],
    },
    {
        "slug": "dinosaur",
        "name": "恐龙",
        "kind": "ma",
        "start_title": "2.3亿年前",
        "header": "230 Ma—66 Ma · 恐龙超级周期",
        "mode": "演化繁盛度代理",
        "bankrupt": True,
        "final_note": "6600万年前白垩纪末事件 · 非鸟类恐龙退市",
        "sources": [
            "https://www.nhm.ac.uk/discover/what-were-dinosaurs.html",
            "https://www.si.edu/spotlight/why-dinosaurs-went-extinct",
        ],
        "anchors": [
            {"time": 230, "value": 1.0, "phase": "三叠纪出现 · 早期份额很小"},
            {"time": 180, "value": 5.0, "phase": "侏罗纪扩张 · 陆地生态位打开"},
            {"time": 100, "value": 8.0, "phase": "白垩纪高位 · 多样性广泛扩张"},
            {"time": 66, "value": 0.0, "phase": "小行星撞击 · 退市破产清算"},
        ],
    },
    {
        "slug": "angiosperm",
        "name": "被子植物",
        "kind": "ma",
        "start_title": "1.4亿年前",
        "header": "140 Ma—现代 · 被子植物崛起",
        "mode": "演化繁盛度代理",
        "bankrupt": False,
        "final_note": "白垩纪辐射 · 新生代成为陆地生态主力",
        "sources": [
            "https://pmc.ncbi.nlm.nih.gov/articles/PMC1088868/",
            "https://www.kew.org/read-and-watch/consumables/flowering-plants",
        ],
        "anchors": [
            {"time": 140, "value": 1.0, "phase": "早期被子植物 · 生态位尚小"},
            {"time": 120, "value": 2.0, "phase": "白垩纪早期 · 快速辐射"},
            {"time": 100, "value": 8.0, "phase": "花与传粉 · 多样性加速"},
            {"time": 66, "value": 12.0, "phase": "白垩纪末事件后 · 继续扩张"},
            {"time": 23, "value": 25.0, "phase": "新生代陆地生态 · 主导地位形成"},
            {"time": 0, "value": 40.0, "phase": "现代植物界 · 生态与文明双重放大"},
        ],
    },
    {
        "slug": "whale",
        "name": "鲸类",
        "kind": "ma",
        "start_title": "5000万年前",
        "header": "50 Ma—现代 · 鲸类回到海洋",
        "mode": "演化繁盛度代理",
        "bankrupt": False,
        "final_note": "从陆地哺乳动物到海洋巨兽 · 现代仍在低位修复",
        "sources": [
            "https://www.annualreviews.org/content/journals/10.1146/annurev-earth-040809-152453",
            "https://www.nhm.ac.uk/discover/how-whales-evolved.html",
        ],
        "anchors": [
            {"time": 50, "value": 1.0, "phase": "陆地祖先下水 · 早期试错"},
            {"time": 40, "value": 2.0, "phase": "身体流线化 · 海洋生态位打开"},
            {"time": 20, "value": 8.0, "phase": "中新世扩张 · 体型与多样性冲高"},
            {"time": 10, "value": 12.0, "phase": "海洋高位 · 鲸类繁盛"},
            {"time": 2, "value": 6.0, "phase": "气候与人类捕猎 · 长期回撤"},
            {"time": 0, "value": 5.5, "phase": "现代保护 · 低位震荡修复"},
        ],
    },
]

TARGETS = list(DEFAULT_TARGETS)
SKILL_DIR = Path(__file__).resolve().parents[1]
FONT_DIR: Path | None = None
BGM_PATH: Path | None = None
FFMPEG_PATH: str | None = None
BATCH_NAME = "股票走势量产视频"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render portable stock-style timeline videos.")
    parser.add_argument("--start-index", type=int, default=0)
    parser.add_argument("--end-index", type=int, default=None)
    parser.add_argument("--duration", type=float, default=DEFAULT_DURATION)
    parser.add_argument("--fps", type=int, default=FPS)
    parser.add_argument("--manifest-only", action="store_true")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=None,
        help="Optional project root containing 06_原始材料 and 07_产出物",
    )
    parser.add_argument("--output-dir", type=Path, help="Directory for rendered videos")
    parser.add_argument("--raw-dir", type=Path, help="Directory for input JSON and manifests")
    parser.add_argument("--font-dir", type=Path, help="Directory containing the preferred font files")
    parser.add_argument("--bgm", type=Path, help="Optional licensed BGM; silent AAC is used when omitted")
    parser.add_argument("--require-bgm", action="store_true", help="Fail instead of using a silent AAC fallback")
    parser.add_argument("--targets-file", type=Path, help="JSON file containing a target list or {\"targets\": [...]}")
    parser.add_argument("--batch-name", default=None, help="Output batch folder/name")
    parser.add_argument("--principal", type=float, default=PRINCIPAL)
    return parser.parse_args()


def resolve_ffmpeg() -> str:
    configured = os.environ.get("FFMPEG_BINARY")
    if configured and Path(configured).exists():
        return configured
    located = shutil.which("ffmpeg")
    if located:
        return located
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise FileNotFoundError("FFmpeg not found. Run the bundle installer or set FFMPEG_BINARY.") from exc


def versioned_path(directory: Path, stem: str, suffix: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    for version in range(1, 100):
        candidate = directory / f"{stem}_v{version:02d}{suffix}"
        if not candidate.exists():
            return candidate
    raise RuntimeError(f"Too many versions for {stem}")


def load_font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    if features.check("raqm"):
        return ImageFont.truetype(str(path), size=size, layout_engine=ImageFont.Layout.RAQM)
    return ImageFont.truetype(str(path), size=size)


def ensure_runtime() -> None:
    if _IMPORT_ERROR is not None:
        raise RuntimeError(
            "Missing Python packages. Run the bundle installer or install: numpy Pillow imageio-ffmpeg"
        ) from _IMPORT_ERROR


def find_font(filename: str, preferred_dir: Path | None) -> Path:
    aliases = [filename]
    if "Heavy" in filename:
        aliases += ["AlibabaPuHuiTi-3-85-Bold.ttf", "msyhbd.ttc", "simhei.ttf", "NotoSansCJK-Bold.ttc", "NotoSansCJK-Bold.otf", "DejaVuSans-Bold.ttf"]
    else:
        aliases += ["AlibabaPuHuiTi-3-55-Regular.ttf", "msyh.ttc", "simsun.ttc", "NotoSansCJK-Regular.ttc", "NotoSansCJK-Regular.otf", "DejaVuSans.ttf"]
    roots: list[Path] = []
    for root in (preferred_dir, SKILL_DIR / "assets" / "fonts", Path(os.environ.get("WINDIR", r"C:\\Windows")) / "Fonts", Path("/usr/share/fonts")):
        if root and root.exists() and root not in roots:
            roots.append(root)
    for root in roots:
        for alias in aliases:
            direct = root / alias
            if direct.exists():
                return direct
            matches = list(root.rglob(alias))
            if matches:
                return matches[0]
    raise FileNotFoundError(f"No usable font found for {filename}; pass --font-dir")


def load_targets(path: Path | None) -> list[dict]:
    if path is None:
        return list(DEFAULT_TARGETS)
    payload = json.loads(path.expanduser().read_text(encoding="utf-8"))
    targets = payload.get("targets") if isinstance(payload, dict) else payload
    if not isinstance(targets, list) or not targets:
        raise ValueError("targets-file must contain a non-empty JSON list or a {\"targets\": [...]} object")
    required = {"name", "start_title", "header", "mode", "sources", "anchors", "final_note", "bankrupt"}
    for index, target in enumerate(targets, start=1):
        if not isinstance(target, dict) or not required.issubset(target):
            raise ValueError(f"Target {index} is missing one of: {', '.join(sorted(required))}")
    return targets


def choose_path(value: Path | None, default: Path) -> Path:
    return (value or default).expanduser().resolve()


def configure_runtime(args: argparse.Namespace) -> tuple[Path, Path, Path, Path | None]:
    global TARGETS, FONT_DIR, BGM_PATH, FFMPEG_PATH, BATCH_NAME, PRINCIPAL, DEFAULT_DURATION, FPS
    ensure_runtime()
    TARGETS = load_targets(args.targets_file)
    if args.principal <= 0 or args.duration <= 0 or args.fps <= 0:
        raise ValueError("principal, duration, and fps must be positive")
    PRINCIPAL = args.principal
    DEFAULT_DURATION = args.duration
    FPS = args.fps

    root = args.project_root.expanduser().resolve() if args.project_root else None
    if root and root.name in {"stock-trend-video-factory", "scripts"}:
        root = root.parents[2]
    project_root = root or Path.cwd()
    raw_default = project_root / "06_原始材料" / "portable-stock-video"
    output_default = project_root / "07_产物" / "portable-stock-video"
    if not (project_root / "07_产物").exists() and (project_root / "07_产出物").exists():
        output_default = project_root / "07_产出物" / "portable-stock-video"
    font_default = project_root / "06_原始材料" / "字体_阿里巴巴普惠体3.0"
    bgm_candidates = sorted((project_root / "06_原始材料").glob("*.m4a")) if (project_root / "06_原始材料").exists() else []
    if not bgm_candidates:
        bgm_candidates = sorted((SKILL_DIR / "assets" / "audio").glob("*.m4a"))
    output_dir = choose_path(args.output_dir, output_default / (args.batch_name or "2026-08-16_批量输出"))
    raw_dir = choose_path(args.raw_dir, raw_default / (args.batch_name or "2026-08-16_批量输出"))
    skill_font = SKILL_DIR / "assets" / "fonts"
    FONT_DIR = args.font_dir.expanduser().resolve() if args.font_dir else (font_default if font_default.exists() else skill_font if skill_font.exists() else None)
    BGM_PATH = args.bgm.expanduser().resolve() if args.bgm else (bgm_candidates[0] if bgm_candidates else None)
    if args.require_bgm and (BGM_PATH is None or not BGM_PATH.exists()):
        raise FileNotFoundError("--require-bgm was set, but no BGM file was found")
    FFMPEG_PATH = resolve_ffmpeg()
    BATCH_NAME = args.batch_name or "portable-stock-video"
    return project_root, output_dir, raw_dir, BGM_PATH


def fmt_amount(value: float) -> str:
    sign = "-" if value < 0 else ""
    amount = abs(value)
    if amount >= 100_000_000:
        return f"{sign}{amount / 100_000_000:.1f}亿"
    if amount >= 10_000:
        return f"{sign}{amount / 10_000:.1f}万"
    return f"{sign}{amount:,.0f}"


def fmt_axis(value: float) -> str:
    if value >= 100_000_000:
        return f"{value / 100_000_000:.1f}亿"
    if value >= 10_000:
        return f"{value / 10_000:.1f}万"
    return f"{value:,.0f}"


def fmt_pct(value: float) -> str:
    return f"{value * 100:+,.2f}%"


def nice_max(value: float) -> float:
    magnitude = 10 ** math.floor(math.log10(max(value, 1.0)))
    normalized = value / magnitude
    step = 1 if normalized <= 1 else 2 if normalized <= 2 else 5 if normalized <= 5 else 10
    return step * magnitude


def blend_color(base: tuple[int, int, int], alpha: float) -> tuple[int, int, int, int]:
    return (*base, max(0, min(255, int(alpha * 255))))


def draw_center(draw: ImageDraw.ImageDraw, xy: tuple[float, float], text: str,
                font: ImageFont.FreeTypeFont, fill) -> None:
    box = draw.textbbox((0, 0), text, font=font, stroke_width=1)
    draw.text(
        (xy[0] - (box[2] - box[0]) / 2, xy[1] - (box[3] - box[1]) / 2),
        text,
        font=font,
        fill=fill,
        stroke_width=1,
        stroke_fill=TEXT_STROKE,
    )


def draw_right(draw: ImageDraw.ImageDraw, x: float, y: float, text: str,
               font: ImageFont.FreeTypeFont, fill) -> None:
    box = draw.textbbox((0, 0), text, font=font, stroke_width=1)
    draw.text(
        (x - (box[2] - box[0]), y),
        text,
        font=font,
        fill=fill,
        stroke_width=1,
        stroke_fill=TEXT_STROKE,
    )


def format_time(target: dict, value: float) -> str:
    if target["kind"] == "year":
        return f"{math.floor(value)}年"
    if value <= 0.5:
        return "现代"
    return f"{value / 100:.1f}亿年前"


def build_rows(target: dict, row_count: int = 720) -> list[dict]:
    anchors = target["anchors"]
    spans = [abs(anchors[index + 1]["time"] - anchors[index]["time"]) for index in range(len(anchors) - 1)]
    total_span = max(sum(spans), 1.0)
    segment_counts = [max(2, round(row_count * span / total_span)) for span in spans]
    rows: list[dict] = []
    for index, (left, right) in enumerate(zip(anchors[:-1], anchors[1:])):
        count = segment_counts[index]
        for step in range(count):
            ratio = step / count
            eased = ratio * ratio * (3.0 - 2.0 * ratio)
            value = left["value"] + (right["value"] - left["value"]) * eased
            time_value = left["time"] + (right["time"] - left["time"]) * eased
            rows.append({
                "time": time_value,
                "time_display": format_time(target, time_value),
                "value": value * PRINCIPAL,
                "phase": left["phase"],
            })
    final = anchors[-1]
    rows.append({
        "time": final["time"],
        "time_display": format_time(target, final["time"]),
        "value": final["value"] * PRINCIPAL,
        "phase": final["phase"],
    })
    return rows


def gradient_background() -> Image.Image:
    pixels = np.zeros((H, W, 3), dtype=np.uint8)
    top = np.array(BG_TOP, dtype=np.float32)
    bottom = np.array(BG_BOTTOM, dtype=np.float32)
    for y in range(H):
        ratio = y / max(1, H - 1)
        pixels[y, :, :] = (top * (1 - ratio) + bottom * ratio).astype(np.uint8)
    return Image.fromarray(pixels, mode="RGB")


BASE_BACKGROUND = None


def render_frame(idx: int, rows: list[dict], target: dict,
                 fonts: dict[str, ImageFont.FreeTypeFont], final_alpha: float) -> np.ndarray:
    global BASE_BACKGROUND
    if BASE_BACKGROUND is None:
        BASE_BACKGROUND = gradient_background()
    image = BASE_BACKGROUND.copy()
    draw = ImageDraw.Draw(image)
    current = rows[idx]
    value = current["value"]
    roi = value / PRINCIPAL - 1.0
    stat_color = PINK if roi >= 0 else GREEN

    title_left = "假如你朋友"
    title_right = f"在{target['start_title']}买了100万{target['name']}的股票"
    title_font = fonts["title"]
    left_box = draw.textbbox((0, 0), title_left, font=title_font, stroke_width=1)
    right_box = draw.textbbox((0, 0), title_right, font=title_font, stroke_width=1)
    if (left_box[2] - left_box[0]) + (right_box[2] - right_box[0]) > W - 110:
        title_font = fonts["title_small"]
        left_box = draw.textbbox((0, 0), title_left, font=title_font, stroke_width=1)
        right_box = draw.textbbox((0, 0), title_right, font=title_font, stroke_width=1)
    total_width = (left_box[2] - left_box[0]) + (right_box[2] - right_box[0])
    title_x = (W - total_width) / 2
    draw.text((title_x, 35), title_left, font=title_font, fill=TEXT,
              stroke_width=1, stroke_fill=TEXT_STROKE)
    draw.text((title_x + left_box[2] - left_box[0], 35), title_right,
              font=title_font, fill=PINK, stroke_width=1, stroke_fill=TEXT_STROKE)
    draw_center(draw, (W / 2, 92), target["header"], fonts["subtitle"], TEXT)
    event_color = PINK if value >= PRINCIPAL else GREEN
    draw_center(draw, (W / 2, 123), current["phase"], fonts["footnote"], event_color)

    draw.text((70, 43), "100万本金", font=fonts["small_bold"], fill=TEXT,
              stroke_width=1, stroke_fill=TEXT_STROKE)
    draw_right(draw, 1190, 48, "估值变化", fonts["label"], MUTED)
    draw_right(draw, 1190, 67, fmt_pct(roi), fonts["stat"], stat_color)
    draw_right(draw, 1190, 115, fmt_amount(value), fonts["profit"], stat_color)
    draw_right(draw, 1190, 151, current["time_display"], fonts["date"], TEXT)

    chart_left, chart_top, chart_right, chart_bottom = 102, 171, 1172, 550
    visible = rows[: idx + 1]
    values = [row["value"] for row in visible]
    max_value = max(max(values), PRINCIPAL) * 1.08
    y_max = nice_max(max_value)
    for grid_index in range(6):
        y = chart_bottom - (chart_bottom - chart_top) * (grid_index / 5)
        draw.line((chart_left, y, chart_right, y), fill=GRID, width=1)
        label_value = y_max * (grid_index / 5)
        draw_right(draw, chart_left - 14, y - 11, fmt_axis(label_value), fonts["axis"], MUTED)

    def point_for(position: int, row: dict) -> tuple[int, int]:
        total = max(1, len(visible) - 1)
        x = chart_left + (chart_right - chart_left) * (position / total)
        y = chart_bottom - (chart_bottom - chart_top) * (row["value"] / max(1.0, y_max))
        return int(round(x)), int(round(y))

    points = [point_for(position, row) for position, row in enumerate(visible)]
    fill_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fill_draw = ImageDraw.Draw(fill_layer)
    if len(points) >= 2:
        area_points = points + [(points[-1][0], chart_bottom), (points[0][0], chart_bottom)]
        fill_draw.polygon(area_points, fill=blend_color(stat_color, 0.13))
    image = Image.alpha_composite(image.convert("RGBA"), fill_layer).convert("RGB")

    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    for p1, p2, r1, r2 in zip(points[:-1], points[1:], visible[:-1], visible[1:]):
        segment_color = PINK if ((r1["value"] + r2["value"]) / 2) >= PRINCIPAL else GREEN
        glow_draw.line((p1, p2), fill=blend_color(segment_color, 0.26), width=9)
    glow = glow.filter(ImageFilter.GaussianBlur(5))
    image = Image.alpha_composite(image.convert("RGBA"), glow).convert("RGB")
    draw = ImageDraw.Draw(image)
    for p1, p2, r1, r2 in zip(points[:-1], points[1:], visible[:-1], visible[1:]):
        segment_color = PINK if ((r1["value"] + r2["value"]) / 2) >= PRINCIPAL else GREEN
        draw.line((p1, p2), fill=segment_color, width=3)

    endpoint = points[-1]
    for y in range(chart_top + 8, chart_bottom, 16):
        draw.line((endpoint[0], y, endpoint[0], min(y + 7, chart_bottom)), fill=stat_color, width=2)
    pill_w, pill_h = 124, 34
    pill_x = max(chart_left, min(chart_right - pill_w, endpoint[0] - pill_w // 2))
    pill_y = chart_bottom + 8
    draw.rounded_rectangle((pill_x, pill_y, pill_x + pill_w, pill_y + pill_h),
                           radius=6, outline=stat_color, width=1)
    draw_center(draw, (pill_x + pill_w / 2, pill_y + pill_h / 2), current["time_display"],
                fonts["pill"], stat_color)

    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    glow_draw.ellipse((endpoint[0] - 18, endpoint[1] - 18, endpoint[0] + 18, endpoint[1] + 18),
                      fill=blend_color(stat_color, 0.70))
    glow = glow.filter(ImageFilter.GaussianBlur(10))
    image = Image.alpha_composite(image.convert("RGBA"), glow).convert("RGB")
    draw = ImageDraw.Draw(image)
    draw.ellipse((endpoint[0] - 7, endpoint[1] - 7, endpoint[0] + 7, endpoint[1] + 7), fill=stat_color)

    value_text = fmt_amount(value)
    value_box = draw.textbbox((0, 0), value_text, font=fonts["point"], stroke_width=1)
    value_width = value_box[2] - value_box[0]
    value_x = max(chart_left + value_width + 10, min(chart_right - 18, endpoint[0] - 12))
    value_y = max(chart_top + 20, endpoint[1] - 52)
    draw_right(draw, value_x, value_y, value_text, fonts["point"], stat_color)
    draw.text((72, 642), "历史节点 + 平滑估值代理 · 仅作抽象演示",
              font=fonts["footnote"], fill=MUTED, stroke_width=1, stroke_fill=TEXT_STROKE)
    final_value = target["anchors"][-1]["value"] * PRINCIPAL
    draw_right(draw, 1190, 642, f"投入100万 · 最终 {fmt_amount(final_value)}", fonts["footnote"], TEXT)

    if final_alpha > 0:
        overlay = Image.new("RGBA", (W, H), (3, 7, 11, int(210 * final_alpha)))
        image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(image)
        final_roi = final_value / PRINCIPAL - 1.0
        final_color = PINK if final_roi >= 0 else GREEN
        draw_center(draw, (W / 2, 238), "最终变化率", fonts["final_label"], TEXT)
        draw_center(draw, (W / 2, 326), fmt_pct(final_roi), fonts["final_stat"], final_color)
        final_text = "破产清算" if target["bankrupt"] else f"最终估值 {fmt_amount(final_value)}"
        draw_center(draw, (W / 2, 409), final_text, fonts["final_profit"], final_color)
        draw_center(draw, (W / 2, 486), f"{format_time(target, target['anchors'][-1]['time'])} · {target['final_note']}",
                    fonts["final_note"], MUTED)
    return np.asarray(image, dtype=np.uint8)


def write_input(raw_dir: Path, index: int, target: dict, rows: list[dict]) -> Path:
    input_path = versioned_path(raw_dir, f"{BATCH_NAME}_输入_{index:02d}_{target['name']}_股票走势代理", ".json")
    input_path.write_text(json.dumps({
        "asset": target["name"],
        "mode": target["mode"],
        "principal": PRINCIPAL,
        "duration_seconds": DEFAULT_DURATION,
        "proxy_definition": "手工历史节点与平滑插值，仅用于股票走势视觉叙事，不等于逐日股价、真实种群数量或投资建议",
        "sources": target["sources"],
        "anchors": target["anchors"],
        "row_count": len(rows),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return input_path


def render_target(index: int, target: dict, args: argparse.Namespace,
                  output_dir: Path, raw_dir: Path, font_dir: Path | None,
                  bgm_path: Path | None, ffmpeg_path: str) -> dict:
    rows = build_rows(target)
    input_path = write_input(raw_dir, index, target, rows)
    video_path = versioned_path(output_dir, f"{BATCH_NAME}_{index:02d}_{target['name']}_股票走势量产视频", ".mp4")
    raw_path = video_path.with_name(video_path.stem + "_raw.mp4")
    mux_path = video_path.with_name(video_path.stem + "_with_audio.mp4")
    heavy = find_font("AlibabaPuHuiTi-3-105-Heavy.ttf", font_dir)
    regular = find_font("AlibabaPuHuiTi-3-55-Regular.ttf", font_dir)
    fonts = {
        "title": load_font(heavy, 31), "title_small": load_font(heavy, 25),
        "subtitle": load_font(heavy, 22), "small_bold": load_font(heavy, 17),
        "label": load_font(regular, 17), "stat": load_font(heavy, 35),
        "profit": load_font(heavy, 22), "date": load_font(heavy, 18),
        "axis": load_font(regular, 14), "pill": load_font(heavy, 15),
        "point": load_font(heavy, 28), "footnote": load_font(regular, 14),
        "final_label": load_font(heavy, 28), "final_stat": load_font(heavy, 68),
        "final_profit": load_font(heavy, 32), "final_note": load_font(regular, 20),
    }
    total_frames = max(1, int(round(args.duration * args.fps)))
    hold_frames = int(round(min(3.2, args.duration * 0.16) * args.fps))
    animate_frames = max(1, total_frames - hold_frames)
    encoder = subprocess.Popen([
        ffmpeg_path, "-y", "-loglevel", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(args.fps), "-i", "-", "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        str(raw_path),
    ], stdin=subprocess.PIPE)
    try:
        for frame_index in range(total_frames):
            if frame_index < animate_frames:
                ratio = frame_index / max(1, animate_frames - 1)
                data_index = int(round(ratio * (len(rows) - 1)))
                final_alpha = 0.0
            else:
                data_index = len(rows) - 1
                final_alpha = min(1.0, (frame_index - animate_frames) / max(1, int(args.fps * 0.8)))
            frame = render_frame(data_index, rows, target, fonts, final_alpha)
            assert encoder.stdin is not None
            encoder.stdin.write(frame.tobytes())
            if frame_index % max(1, args.fps * 5) == 0:
                print(f"[{index:02d}/{len(TARGETS):02d}] {target['name']} rendered {frame_index + 1}/{total_frames}", flush=True)
    finally:
        if encoder.stdin is not None:
            encoder.stdin.close()
        encoder.wait()
    if encoder.returncode != 0:
        raise RuntimeError(f"Video encoder failed for {target['name']}: {encoder.returncode}")

    if bgm_path and bgm_path.exists():
        audio_input = ["-i", str(bgm_path)]
        audio_map = ["-map", "1:a:0"]
        audio_codec = ["-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2"]
        audio_policy = "licensed BGM"
    else:
        audio_input = ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
        audio_map = ["-map", "1:a:0"]
        audio_codec = ["-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2"]
        audio_policy = "silent AAC fallback"
    ffmpeg_command = [
        ffmpeg_path, "-y", "-loglevel", "error", "-i", str(raw_path), *audio_input,
        "-map", "0:v:0", *audio_map, "-t", str(args.duration),
        "-c:v", "copy", *audio_codec, "-shortest", "-movflags", "+faststart",
        str(mux_path),
    ]
    subprocess.run(ffmpeg_command, check=True)
    os.replace(mux_path, video_path)
    raw_path.unlink(missing_ok=True)
    final_value = target["anchors"][-1]["value"] * PRINCIPAL
    return {
        "index": index,
        "name": target["name"],
        "video": str(video_path),
        "input": str(input_path),
        "duration_seconds": args.duration,
        "width": W,
        "height": H,
        "fps": args.fps,
        "final_value": final_value,
        "final_roi_percent": (final_value / PRINCIPAL - 1.0) * 100,
        "mode": target["mode"],
        "sources": target["sources"],
        "audio_policy": audio_policy,
    }


def main() -> None:
    args = parse_args()
    project_root, output_dir, raw_dir, bgm_path = configure_runtime(args)
    if not 0 <= args.start_index < len(TARGETS):
        raise ValueError("start-index out of range")
    end_index = len(TARGETS) if args.end_index is None else min(args.end_index, len(TARGETS))
    if end_index <= args.start_index:
        raise ValueError("end-index must be greater than start-index")
    ffmpeg_path = FFMPEG_PATH
    if ffmpeg_path is None:
        raise RuntimeError("FFmpeg has not been configured")
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)

    if args.manifest_only:
        results = []
        for index, target in enumerate(TARGETS, start=1):
            videos = sorted(output_dir.glob(
                f"{BATCH_NAME}_{index:02d}_{target['name']}_股票走势量产视频_v*.mp4"
            ))
            if not videos:
                continue
            inputs = sorted(raw_dir.glob(
                f"{BATCH_NAME}_输入_{index:02d}_{target['name']}_股票走势代理_v*.json"
            ))
            final_value = target["anchors"][-1]["value"] * PRINCIPAL
            results.append({
                "index": index,
                "name": target["name"],
                "video": str(videos[-1]),
                "input": str(inputs[-1]) if inputs else "",
                "duration_seconds": args.duration,
                "width": W,
                "height": H,
                "fps": args.fps,
                "final_value": final_value,
                "final_roi_percent": (final_value / PRINCIPAL - 1.0) * 100,
                "mode": target["mode"],
                "sources": target["sources"],
            })
        manifest_path = versioned_path(raw_dir, f"{BATCH_NAME}_批量清单", ".json")
        manifest_path.write_text(json.dumps({
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "batch": BATCH_NAME,
            "duration_seconds": args.duration,
            "fps": args.fps,
            "resolution": [W, H],
            "principal": PRINCIPAL,
            "bgm": str(bgm_path) if bgm_path else None,
            "audio_policy": "licensed BGM when supplied; otherwise silent AAC fallback",
            "selection": [1, len(TARGETS)],
            "results": results,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"manifest": str(manifest_path), "count": len(results)}, ensure_ascii=False, indent=2))
        return

    results = []
    for index in range(args.start_index, end_index):
        results.append(render_target(index + 1, TARGETS[index], args, output_dir, raw_dir,
                                     FONT_DIR, bgm_path, ffmpeg_path))
    print(json.dumps({"results": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
