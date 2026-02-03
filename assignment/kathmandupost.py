import requests
from bs4 import BeautifulSoup
from datetime import datetime
import os

BASE_URL = "https://kathmandupost.com"
SECTION_URL = BASE_URL + "/money"   # change to /health if needed

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
}

# Ensure assignment folder exists
os.makedirs("assignment", exist_ok=True)


def fetch_page(url):
    """
    Fetch a webpage and return BeautifulSoup object
    """
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        r.raise_for_status()
        return BeautifulSoup(r.text, "html.parser")
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None


# -----------------------------
# Step 1: Fetch section page
# -----------------------------
home_soup = fetch_page(SECTION_URL)
if not home_soup:
    exit("Could not load Kathmandu Post section page")


# -----------------------------
# Step 2: Collect article links
# -----------------------------
article_links = set()

for a in home_soup.find_all("a", href=True):
    href = a["href"]

    # Kathmandu Post articles contain year in URL
    if href.startswith("/") and "/202" in href:
        article_links.add(BASE_URL + href)

article_links = list(article_links)
print(f"Found {len(article_links)} article URLs")


# -----------------------------
# Step 3: Scrape articles
# -----------------------------
output_path = "assignment/kathmandu_post_news.txt"

with open(output_path, "w", encoding="utf-8") as f:
    for url in article_links[:15]:  # limit for safety
        soup = fetch_page(url)
        if not soup:
            continue

        # Title
        title_tag = soup.find("h1")
        title = title_tag.get_text(strip=True) if title_tag else "No title"

        # Content (Kathmandu Post specific)
        body = soup.find("div", class_="story-content")
        if not body:
            continue

        paragraphs = body.find_all("p")
        if not paragraphs:
            continue

        # Write to text file
        f.write(f"TITLE: {title}\n")
        f.write(f"URL: {url}\n")
        f.write(f"SCRAPED_AT: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

        for p in paragraphs:
            text = p.get_text(strip=True)
            if text:
                f.write(text + "\n")

        f.write("\n" + "=" * 80 + "\n\n")

print(f"Saved scraped data to {output_path}")
