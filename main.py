from fastapi import FastAPI, Depends, Request
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from database import SessionLocal, VideoData
import jieba

app = FastAPI(title="短视频数据分析 API")
templates = Jinja2Templates(directory="templates")


# 依赖项：获取数据库 Session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def read_root():
    return RedirectResponse(url="/dashboard")


# 1. 页面访问路由：返回带有 ECharts 的 HTML
@app.get("/dashboard")
def render_dashboard(request: Request):
    return templates.TemplateResponse(request, "dashboard.html")


# 2. 数据接口路由：专门负责吐出 JSON 数据 (前后端分离核心)
@app.get("/api/dashboard_data")
def get_dashboard_data(db: Session = Depends(get_db)):
    videos = db.query(VideoData).limit(1000).all()
    total_videos = len(videos)

    # 初始化流量层级计数器
    level_data = {"tail": 0, "waist": 0, "head": 0, "super_head": 0}
    word_freq = {}
    stop_words = {'的', '了', '在', '是', '我', '有', '和', '就', '不', '人', '都', '一', '一个', '上', '也', '很',
                  '到', '说', '要', '去', '你', '会', '着', '没有', '看', '好', '自己', '这', '这视频', '抖音'}

    for v in videos:
        # 统计层级
        if v.like_count < 1000:
            level_data["tail"] += 1
        elif 1000 <= v.like_count < 10000:
            level_data["waist"] += 1
        elif 10000 <= v.like_count < 100000:
            level_data["head"] += 1
        else:
            level_data["super_head"] += 1

        # 统计词频
        if v.title:
            words = jieba.lcut(v.title)
            for word in words:
                if len(word) > 1 and word not in stop_words:
                    word_freq[word] = word_freq.get(word, 0) + 1

    # 排序取前 50 词云数据
    sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:50]
    word_cloud_data = [{"name": item[0], "value": item[1]} for item in sorted_words]

    # 返回纯 JSON 给前端
    return {
        "code": 200,
        "msg": "success",
        "data": {
            "total_videos": total_videos,
            "level_data": level_data,
            "word_cloud_data": word_cloud_data
        }
    }
