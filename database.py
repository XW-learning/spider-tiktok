import os
from sqlalchemy import create_engine, Column, String, Integer, DateTime, ForeignKey
from sqlalchemy.orm import sessionmaker, declarative_base, relationship
from dotenv import load_dotenv

load_dotenv()

DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "123456")
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_NAME = os.getenv("DB_NAME", "douyin_data")

SQLALCHEMY_DATABASE_URL = (
    f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
)

engine = create_engine(SQLALCHEMY_DATABASE_URL, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class AuthorInfo(Base):
    __tablename__ = "author_info"
    author_id = Column(String(100), primary_key=True, comment="博主ID")
    nickname = Column(String(100), comment="博主昵称")
    follower_count = Column(Integer, default=0, comment="粉丝数")
    total_likes = Column(Integer, default=0, comment="获赞总数")


class VideoData(Base):
    __tablename__ = "video_data"
    video_id = Column(String(100), primary_key=True, comment="视频ID")
    author_id = Column(String(100), ForeignKey('author_info.author_id', ondelete="CASCADE"), comment="所属博主")
    title = Column(String(500), comment="视频标题/文案")
    like_count = Column(Integer, default=0, comment="点赞数")
    comment_count = Column(Integer, default=0, comment="评论数")
    share_count = Column(Integer, default=0, comment="转发数")
    publish_time = Column(DateTime, comment="发布时间")

    # 建立反向关联关系
    author = relationship("AuthorInfo", backref="videos")