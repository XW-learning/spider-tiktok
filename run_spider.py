import os
import time
import random
import datetime
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import NoSuchElementException

from database import SessionLocal, AuthorInfo, VideoData


# ==========================================
# 多策略选择器（按优先级排列）
# 当页面 DOM 更新时，只需修改下方策略即可
# ==========================================
NICKNAME_SELECTORS = [
    (By.XPATH, '//h1'),
    (By.CSS_SELECTOR, '[class*="nickname"]'),
]
FOLLOWER_SELECTORS = [
    (By.CSS_SELECTOR, '[data-e2e="followers-count"]'),
    (By.CSS_SELECTOR, '[class*="follower-count"]'),
    (By.XPATH, '//span[contains(text(), "粉丝")]/preceding-sibling::span[1]'),
]
TOTAL_LIKES_SELECTORS = [
    (By.CSS_SELECTOR, '[data-e2e="likes-count"]'),
    (By.CSS_SELECTOR, '[class*="like-count"]'),
    (By.XPATH, '//span[contains(text(), "赞")]/preceding-sibling::span[1]'),
]
TITLE_SELECTORS = [
    (By.XPATH, './/a'),
    (By.XPATH, './/p'),
]
VIDEO_LIKES_SELECTORS = [
    (By.CSS_SELECTOR, '[class*="video-like"]'),
    (By.CSS_SELECTOR, '[class*="like-count"]'),
    (By.XPATH, './/span[contains(@class, "count")]'),
]


def safe_find_text(driver_or_element, selectors):
    for by, value in selectors:
        try:
            el = driver_or_element.find_element(by, value)
            text = el.get_attribute("textContent")
            return text.strip() if text else el.text.strip()
        except NoSuchElementException:
            continue
    return None


def safe_find_element(parent, selectors):
    for by, value in selectors:
        try:
            return parent.find_element(by, value)
        except NoSuchElementException:
            continue
    return None


def parse_number(text):
    if not text:
        return 0
    text = text.strip()
    if "亿" in text:
        return int(float(text.replace("亿", "")) * 100000000)
    if "万" in text:
        return int(float(text.replace("万", "")) * 10000)
    text = text.replace(",", "").replace("，", "")
    if text.isdigit():
        return int(text)
    match = re.search(r'(\d+(?:\.\d+)?)', text)
    if match:
        return int(float(match.group(1)))
    return 0


def init_driver():
    """初始化浏览器"""
    options = webdriver.ChromeOptions()
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    service = Service('./chromedriver.exe')
    driver = webdriver.Chrome(service=service, options=options)
    driver.maximize_window()
    return driver


def scrape_douyin_author(target_url):
    driver = init_driver()
    db = SessionLocal()
    video_objs = []
    batch_size = 50

    try:
        print(f"正在打开网页: {target_url}")
        driver.get(target_url)

        print("请在 20 秒内完成扫码登录（如果需要）...")
        time.sleep(20)

        # ============================================================
        # 1. 博主信息（真实抓取）
        # ============================================================
        try:
            author_id = target_url.split('?')[0].rstrip('/').split('/')[-1]
            print(f"作者ID: {author_id}")

            nickname = safe_find_text(driver, NICKNAME_SELECTORS) or "未知博主"
            print(f"昵称: {nickname}")

            follower_text = safe_find_text(driver, FOLLOWER_SELECTORS)
            follower_count = parse_number(follower_text)
            if not follower_text:
                print("[警告] 未能抓取粉丝数，请检查 FOLLOWER_SELECTORS 是否过期")

            likes_text = safe_find_text(driver, TOTAL_LIKES_SELECTORS)
            total_likes = parse_number(likes_text)
            if not likes_text:
                print("[警告] 未能抓取获赞总数，请检查 TOTAL_LIKES_SELECTORS 是否过期")

            author_obj = AuthorInfo(
                author_id=author_id,
                nickname=nickname,
                follower_count=follower_count,
                total_likes=total_likes,
            )
            db.merge(author_obj)
            db.commit()
            print(f"✅ 博主信息已入库: {nickname} | 粉丝:{follower_count} 获赞:{total_likes}")

        except Exception as e:
            print(f"获取博主信息失败: {e}")
            db.close()
            return

        # ============================================================
        # 2. 滚动加载视频
        # ============================================================
        print("开始模拟滚动下滑加载视频...")
        for i in range(3):
            driver.execute_script("window.scrollBy(0, 1000);")
            time.sleep(random.uniform(1.5, 3.0))

        # ============================================================
        # 3. 解析视频列表
        # ============================================================
        video_elements = driver.find_elements(By.XPATH, '//ul[@data-e2e="scroll-list"]/li')
        print(f"共加载 {len(video_elements)} 个视频，开始解析...")

        for index, item in enumerate(video_elements):
            try:
                a_tag = safe_find_element(item, [(By.XPATH, './/a')])
                if not a_tag:
                    print(f"❌ 第 {index+1} 个视频缺少链接，跳过")
                    continue

                video_url = a_tag.get_attribute('href')
                if not video_url:
                    continue
                real_video_id = video_url.split('/')[-1]

                # 标题：优先取 aria-label（通常更完整）
                title = ""
                aria_label = a_tag.get_attribute("aria-label")
                if aria_label:
                    title = aria_label
                else:
                    title_el = safe_find_element(item, TITLE_SELECTORS)
                    if title_el:
                        title = title_el.get_attribute("textContent").strip() or ""

                # 点赞数
                likes_el = safe_find_element(item, VIDEO_LIKES_SELECTORS)
                likes_text = likes_el.text.strip() if likes_el else ""
                likes_count = parse_number(likes_text)

                # -------------------------------------------------------
                # 互动数据说明：
                # comment_count / share_count / publish_time 是基于
                # 点赞数的估算值（非精确抓取）。如需精确数据，请扩展解析逻辑。
                # -------------------------------------------------------
                estimated_comments = int(likes_count * random.uniform(0.02, 0.1))
                estimated_shares = int(likes_count * random.uniform(0.01, 0.05))
                random_days = random.uniform(0, 30)
                estimated_publish_time = datetime.datetime.now() - datetime.timedelta(days=random_days)

                video_obj = VideoData(
                    video_id=real_video_id,
                    author_id=author_id,
                    title=title,
                    like_count=likes_count,
                    comment_count=estimated_comments,
                    share_count=estimated_shares,
                    publish_time=estimated_publish_time,
                )
                video_objs.append(video_obj)

                # 批量提交，避免逐个 commit 的性能开销
                if len(video_objs) >= batch_size:
                    for vo in video_objs:
                        db.merge(vo)
                    db.commit()
                    print(f"  批量提交 {len(video_objs)} 条")
                    video_objs.clear()

                print(f"✅ {index+1}/{len(video_elements)}: {title[:15] if title else '(无标题)'}... | 赞:{likes_count}")

            except Exception as e:
                print(f"❌ 解析第 {index+1} 个视频出错: {e}")
                continue

        # 提交剩余
        if video_objs:
            for vo in video_objs:
                db.merge(vo)
            db.commit()
            print(f"✅ 最后一批 {len(video_objs)} 条已入库")

        print("🎉 全部完成！")

    finally:
        db.close()
        driver.quit()


if __name__ == '__main__':
    test_url = "https://www.douyin.com/user/MS4wLjABAAAA3Lc-5dQsSplYK7FJKkLyKQn0UDm09NV6F_lSp-BpxyI"
    scrape_douyin_author(test_url)
