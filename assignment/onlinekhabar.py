import requests
from bs4 import BeautifulSoup
from datetime import datetime
import os

url = 'https://english.onlinekhabar.com/category/lifestyle'
limit = 5

# Save file in SAME folder as this script
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILE = os.path.join(BASE_DIR, "onlinekhabar_lifestyle_news.txt")

response = requests.get(url)
soup = BeautifulSoup(response.text, features='html.parser')

lifestyle = soup.find_all('div', class_='ok-news-post ltr-post')[:limit]
lifestyle_url = []

for each_update in lifestyle:
    content = each_update.find('div', class_='ok-post-contents')
    if content:
        a_tag = content.find('h2').find('a')
        if a_tag:
            lifestyle_url.append(a_tag['href'])

print(f"Found {len(lifestyle_url)} articles")

with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    for article_url in lifestyle_url:
        article_response = requests.get(article_url)
        article_soup = BeautifulSoup(article_response.text, features='html.parser')

        title = article_soup.find('div', class_='ok-post-header').find('h1').get_text(strip=True)

        content_paragraphs = article_soup.find('div', class_='post-content-wrap').find_all('p')

        f.write(f"TITLE: {title}\n")
        f.write(f"URL: {article_url}\n")
        f.write(f"SCRAPED_AT: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

        for p in content_paragraphs:
            text = p.get_text(strip=True)
            if text:
                f.write(text + "\n")

        f.write("\n" + "=" * 80 + "\n\n")

print(f"✅ News saved to {OUTPUT_FILE}")
