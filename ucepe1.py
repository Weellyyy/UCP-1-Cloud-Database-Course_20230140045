import requests
from bs4 import BeautifulSoup
from pymongo import MongoClient, InsertOne
import time

#koenksi db
MONGO_URI = 'mongodb+srv://welly_db_user:user123@testingp2.hcayut5.mongodb.net/'
client = MongoClient(MONGO_URI)
db = client['ucepee']
collection = db['cnbc_ucepe']

headers = {
    "User-Agent": "Mozilla/5.0"
}


# Ambil isi berita lengkap

def get_full_content(url):
    try:
        res = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(res.text, 'lxml')

        # Ambil author
        author = soup.find('div', class_='author')

        # Thumbnail & tag
        thumb = soup.find('meta', attrs={'property': 'og:image'})
        tags = soup.find('meta', attrs={'name': 'keywords'})

        # FIX UTAMA (ambil konten)
        body = soup.find('div', class_='detail_text')

        if body:
            content = body.get_text(separator=' ', strip=True)
        else:
            # 🔥 fallback ambil semua paragraf
            paragraphs = soup.find_all('p')
            content = ' '.join([p.get_text(strip=True) for p in paragraphs])

        # Bersihkan teks
        if content:
            content = content.split("ADVERTISEMENT")[0]
            content = content.split("SCROLL TO RESUME CONTENT")[0]

        # VALIDASI
        if not content or len(content) < 50:
            return None

        return {
            'author': author.get_text(strip=True) if author else "Redaksi",
            'isi_berita': content,
            'thumbnail': thumb['content'] if thumb else None,
            'tag_kategori': tags['content'] if tags else "News"
        }

    except Exception as e:
        print(f"❌ Error ambil detail: {e}")
        return None


# Crawl CNBC
def ucp_crawl():
    rss_urls = [
        "https://www.cnbcindonesia.com/news/rss",
        "https://www.cnbcindonesia.com/market/rss",
        "https://www.cnbcindonesia.com/tech/rss"
    ]

    results = []
    count = 0
    max_data = 5  # 🔥 ambil hanya 5 data

    try:
        for rss_url in rss_urls:
            if count >= max_data:
                break  # ⬅️ STOP total

            print(f"\n📡 Mengakses: {rss_url}")

            res = requests.get(rss_url, headers=headers)
            soup = BeautifulSoup(res.content, features="xml")
            items = soup.find_all('item')

            for item in items:
                if count >= max_data:
                    break  # ⬅️ STOP loop item

                title = item.title.text.strip()
                link = item.link.text.strip()
                pub_date = item.pubDate.text.strip()

                print(f"🔎 Ambil data ke-{count+1}: {title[:60]}")

                detail = get_full_content(link)

                # ✅ VALIDASI (biar count naik)
                if detail and detail['isi_berita']:
                    data = {
                        'judul': title,
                        'url': link,
                        'tanggal_publish': pub_date,
                        'author': detail['author'],
                        'isi_berita': detail['isi_berita'],
                        'thumbnail': detail['thumbnail'],
                        'tag_kategori': detail['tag_kategori'],
                        'scraped_at': time.strftime("%Y-%m-%d %H:%M:%S")
                    }

                    results.append(InsertOne(data))
                    count += 1
                    print(f"✅ Berhasil ambil ({count}/{max_data})")
                    time.sleep(1)
                else:
                    print("⚠️ Konten kosong, skip")

        # Simpan ke MongoDB
        if results:
            try:
                result = collection.bulk_write(results, ordered=False)
                print(f"\n🚀 BERHASIL! {result.inserted_count} data masuk ke MongoDB.")
            except Exception as e:
                print(f"❌ Gagal insert ke MongoDB: {e}")
        else:
            print("\n⚠️ Tidak ada data valid untuk disimpan.")

    except Exception as e:
        print(f"❌ Terjadi kesalahan utama: {e}")

# =========================
# RUN
# =========================
if __name__ == "__main__":
    ucp_crawl()
