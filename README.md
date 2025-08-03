# Python Embedding API (Metin ve Görsel)

Bu proje, metin ve görsel verilerden embedding (vektör) çıkarıp SQL Server 2025 veritabanına kaydeden bir Flask API sunar.

## Kurulum

1. **Python 3.8+ yüklü olmalı.**
2. Gerekli kütüphaneleri yükleyin:

```bash
pip install -r requirements.txt
```

3. `app.py` dosyasındaki SQL Server bağlantı bilgilerini kendi ortamınıza göre düzenleyin:

```
conn = pyodbc.connect(
    'DRIVER={ODBC Driver 18 for SQL Server};'
    'SERVER=localhost;'
    'DATABASE=your_db;'
    'UID=your_user;'
    'PWD=your_password;'
    'TrustServerCertificate=yes;'
)
```

4. Uygulamayı başlatın:

```bash
python app.py
```

## Test

### Metin Embedding Testi

```bash
curl -X POST -F "type=text" -F "data=Merhaba dünya" http://localhost:5000/embed
```

### Görsel Embedding Testi

```bash
curl -X POST -F "type=image" -F "data=@resim.png" http://localhost:5000/embed
```

> Not: `resim.png` yerine test etmek istediğiniz görsel dosyasının yolunu yazın.

## Açıklamalar
- API, `/embed` endpoint'ine POST isteği ile çalışır.
- Metin veya görsel veriyi `type` parametresi ile belirtin (`text` veya `image`).
- Embedding ve orijinal veri SQL Server veritabanına kaydedilir.

---
Herhangi bir sorunla karşılaşırsanız, lütfen kodun başındaki açıklamaları ve hata mesajlarını kontrol edin. 

**Vector Search Özellikleri:**

1. **Metin Araması:**
```bash
curl -X POST -F "type=text" -F "data=Merhaba dünya" -F "label=dolmuş" http://localhost:5000/vector_search
```

2. **Görsel Araması:**
```bash
curl -X POST -F "type=image" -F "data=@C:\Users\Gencay\Downloads\g.jpg" -F "label=dolmuş" http://localhost:5000/vector_search
```

**Özellikler:**

1. **SQL Server 2025 Native Vector Similarity:** Vector türü varsa `VECTOR_SIMILARITY` fonksiyonunu kullanır
2. **Fallback Cosine Similarity:** VARBINARY türü varsa Python'da cosine similarity hesaplar
3. **Label Filtreleme:** Belirli label'lara göre arama yapabilir
4. **En İyi Eşleşme:** En yüksek similarity skoruna sahip sonucu döner

**Önce birkaç embedding ekleyelim:**

```bash
# İlk görsel
curl -X POST -F "type=image" -F "data=@C:\Users\Gencay\Downloads\g.jpg" -F "label=dolmuş" http://localhost:5000/embed

# İkinci görsel (farklı bir dosya)
curl -X POST -F "type=image" -F "data=@C:\Users\Gencay\Downloads\farkli.jpg" -F "label=dolmuş" http://localhost:5000/embed

# Metin
curl -X POST -F "type=text" -F "data=Bu bir dolmuş resmi" -F "label=dolmuş" http://localhost:5000/embed
```

**Sonra arama yapalım:**

```bash
<code_block_to_apply_changes_from>
```

SQL Server 2025'in native vector similarity fonksiyonları çok hızlı olacak!
``` 