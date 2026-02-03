import requests
from bs4 import BeautifulSoup
from datetime import datetime
import os

# -----------------------------
# Target website
# -----------------------------
BASE_URL = "https://nepalitimes.com"
HEADERS = {"User-Agent": "Mozilla/5.0"}

# Save file in SAME folder as this script
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILE = os.path.join(BASE_DIR, "nepali_times_news.txt")


# -----------------------------
# Fetch homepage
# -----------------------------
response = requests.get(BASE_URL, headers=HEADERS)
soup = BeautifulSoup(response.text, "html.parser")

# -----------------------------
# Collect article URLs
# -----------------------------
articles_url = []

latest_news = soup.find_all("article", class_="list")

for item in latest_news:
    parent_a = item.find_parent("a")
    if parent_a and parent_a.get("href"):
        full_url = BASE_URL + parent_a["href"]
        articles_url.append(full_url)

print(f"Found {len(articles_url)} articles")


# -----------------------------
# Visit articles & extract text
# -----------------------------
with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    for each_article_url in articles_url:
        article_response = requests.get(each_article_url, headers=HEADERS)
        article_soup = BeautifulSoup(article_response.text, "html.parser")

        # Title
        title_tag = article_soup.find("article", class_="article__full")
        if not title_tag:
            continue

        title = title_tag.find("h1").get_text(strip=True)

        # Content
        content_div = article_soup.find("div", class_="article__text")
        if not content_div:
            continue

        paragraphs = content_div.find_all("p")
        if not paragraphs:
            continue

        # Write to text file
        f.write(f"TITLE: {title}\n")
        f.write(f"URL: {each_article_url}\n")
        f.write(f"SCRAPED_AT: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

        for p in paragraphs:
            text = p.get_text(strip=True)
            if text:
                f.write(text + "\n")

        f.write("\n" + "=" * 80 + "\n\n")

print(f"✅ News saved to {OUTPUT_FILE}")
