# Gerekli kütüphaneler import ediliyor
from flask import Flask, request, jsonify
from sentence_transformers import SentenceTransformer
from PIL import Image
import io
import base64
import pyodbc
import numpy as np
import torch
import os

# Flask uygulaması başlatılıyor
app = Flask(__name__)

# Metin verileri için embedding modeli yükleniyor
text_model = SentenceTransformer('all-MiniLM-L6-v2')

# Görsel veriler için CLIP tabanlı embedding modeli yükleniyor
clip_model = SentenceTransformer('clip-ViT-B-32')

# SQL Server veritabanına bağlantı kuruluyor
try:
    # Direkt Example veritabanına bağlan
    conn = pyodbc.connect(
        'DRIVER={ODBC Driver 17 for SQL Server};'
        'SERVER=localhost,1433;'
        'DATABASE=Example;'
        'UID=sa;'
        'PWD=Test123!;'
        'TrustServerCertificate=yes;'
    )
    cursor = conn.cursor()
    print("Example veritabanına bağlantı başarılı!")
    
except Exception as e:
    print(f"SQL Server bağlantısı hatası: {e}")
    print("Lütfen SQL Server'ın çalıştığından ve Example veritabanının mevcut olduğundan emin olun!")
    raise

# Embeddings tablosu oluşturuluyor
def create_table():
    try:
        # Tablo var mı kontrol et
        cursor.execute("""
        IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='embeddings' and xtype='U')
        BEGIN
            CREATE TABLE embeddings (
                id INT IDENTITY(1,1) PRIMARY KEY,
                data_type NVARCHAR(10),
                original_data NVARCHAR(MAX),
                embedding VECTOR(512),  -- SQL Server 2025 VECTOR türü - CLIP modeli 512 boyutlu
                original_data_type NVARCHAR(20),
                file_path NVARCHAR(255),
                label NVARCHAR(100)
            )
            PRINT 'VECTOR embeddings tablosu oluşturuldu!'
        END
        ELSE
        BEGIN
            PRINT 'Embeddings tablosu zaten mevcut!'
        END
        """)
        
        conn.commit()
    except Exception as e:
        print(f"Tablo oluşturulurken hata: {e}")
        raise

# Tabloyu oluştur
create_table()

# /embed endpoint'i
@app.route('/embed', methods=['POST'])
def embed():
    try:
        data_type = request.form.get('type')
        file_path = None
        original_data_type = data_type
        label = request.form.get('label')

        if data_type == 'text':
            text = request.form.get('data')
            if not text:
                return jsonify({'error': 'Metin verisi eksik!'}), 400

            try:
                embedding = text_model.encode(text)
            except Exception as e:
                return jsonify({'error': f'Embedding alınırken hata: {e}'}), 500

            original_data = text
            file_path = None

        elif data_type == 'image':
            if 'data' not in request.files:
                return jsonify({'error': 'Görsel dosyası eksik!'}), 400

            image_file = request.files['data']
            try:
                image = Image.open(image_file.stream).convert('RGB')
            except Exception as e:
                return jsonify({'error': f'Görsel okunamadı: {e}'}), 400

            save_dir = 'uploaded_images'
            os.makedirs(save_dir, exist_ok=True)
            image_filename = image_file.filename
            save_path = os.path.join(save_dir, image_filename)
            try:
                image.save(save_path)
            except Exception as e:
                return jsonify({'error': f'Görsel kaydedilemedi: {e}'}), 500

            file_path = save_path

            try:
                embedding = clip_model.encode(image)
            except Exception as e:
                return jsonify({'error': f'Embedding alınırken hata: {e}'}), 500

            try:
                buffered = io.BytesIO()
                image.save(buffered, format="PNG")
                original_data = base64.b64encode(buffered.getvalue()).decode()
            except Exception as e:
                return jsonify({'error': f'Base64 dönüştürme hatası: {e}'}), 500

        else:
            return jsonify({'error': 'type must be text or image'}), 400

        # Embedding'i hazırla
        try:
            embedding_array = embedding.astype(np.float32)
            embedding_str = f"[{','.join(map(str, embedding_array))}]"
        except Exception as e:
            return jsonify({'error': f'Embedding vectore dönüştürülürken hata: {e}'}), 500

        # Veritabanına ekle
        try:
            # Önce tablo türünü kontrol et
            cursor.execute("SELECT DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'embeddings' AND COLUMN_NAME = 'embedding'")
            column_type = cursor.fetchone()[0]
            
            if column_type == 'vector':
                # Vector türü için doğrudan SQL kullan
                embedding_values = ','.join(map(str, embedding.astype(np.float32)))
                sql = f"INSERT INTO embeddings (data_type, original_data, embedding, original_data_type, file_path, label) VALUES (?, ?, CAST('[{embedding_values}]' AS VECTOR(512)), ?, ?, ?)"
                cursor.execute(sql, data_type, original_data, original_data_type, file_path, label)
            else:
                # VARBINARY kullan
                embedding_bytes = embedding.astype(np.float32).tobytes()
                cursor.execute(
                    "INSERT INTO embeddings (data_type, original_data, embedding, original_data_type, file_path, label) VALUES (?, ?, ?, ?, ?, ?)",
                    data_type, original_data, embedding_bytes, original_data_type, file_path, label
                )
        except Exception as e:
            return jsonify({'error': f'Veritabanına ekleme hatası: {e}'}), 500
        
        conn.commit()
        return jsonify({'status': 'success'})

    except Exception as e:
        return jsonify({'error': f'Bilinmeyen hata: {e}'}), 500

# /vector_search endpoint'i
@app.route('/vector_search', methods=['POST'])
def vector_search():
    try:
        data_type = request.form.get('type')
        
        if data_type == 'text':
            text = request.form.get('data')
            if not text:
                return jsonify({'error': 'Metin verisi eksik!'}), 400
            query_embedding = text_model.encode(text)
        elif data_type == 'image':
            if 'data' not in request.files:
                return jsonify({'error': 'Görsel dosyası eksik!'}), 400
            image_file = request.files['data']
            image = Image.open(image_file.stream).convert('RGB')
            query_embedding = clip_model.encode(image)
        else:
            return jsonify({'error': 'type must be text or image'}), 400

        # Tüm embedding'leri çek
        cursor.execute("SELECT id, data_type, original_data, embedding, original_data_type, file_path, label FROM embeddings")
        results = cursor.fetchall()

        if not results:
            return jsonify({'error': 'Hiç embedding bulunamadı.'}), 404

        # Tablo türünü kontrol et
        cursor.execute("SELECT DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'embeddings' AND COLUMN_NAME = 'embedding'")
        column_type = cursor.fetchone()[0]

        # En benzer sonucu bul
        best_match = None
        best_similarity = -1

        print(f"Toplam {len(results)} embedding bulundu")
        print(f"Tablo türü: {column_type}")

        for row in results:
            db_id, db_data_type, db_original_data, db_embedding, db_original_data_type, db_file_path, db_label = row
            
            try:
                if column_type == 'vector':
                    # Vector türü için Python'da cosine similarity kullan
                    # Vector'ü string'den parse et
                    vector_str = str(db_embedding)
                    # [1.0,2.0,3.0] formatından array'e çevir
                    vector_values = vector_str.strip('[]').split(',')
                    db_embedding_array = np.array([float(x.strip()) for x in vector_values], dtype=np.float32)
                    
                    # Cosine similarity hesapla
                    similarity = np.dot(query_embedding, db_embedding_array) / (np.linalg.norm(query_embedding) * np.linalg.norm(db_embedding_array))
                    print(f"ID {db_id} vector cosine similarity: {similarity}")
                else:
                    # VARBINARY için cosine similarity
                    db_embedding_array = np.frombuffer(db_embedding, dtype=np.float32)
                    similarity = np.dot(query_embedding, db_embedding_array) / (np.linalg.norm(query_embedding) * np.linalg.norm(db_embedding_array))
                    print(f"ID {db_id} varbinary cosine similarity: {similarity}")
                
                # Threshold'u düşür - 0.1'den büyük olanları kabul et
                if similarity > 0.1 and similarity > best_similarity:
                    best_similarity = similarity
                    best_match = {
                        'id': db_id,
                        #'data_type': db_data_type,
                        #'original_data': db_original_data,
                        #'original_data_type': db_original_data_type,
                        'file_path': db_file_path,
                        'label': db_label,
                        'similarity': float(similarity)
                    }
            except Exception as e:
                print(f"Similarity hesaplama hatası ID {db_id}: {e}")
                continue

        print(f"En iyi similarity: {best_similarity}")
        print(f"En iyi match: {best_match}")

        if best_match:
            return jsonify(best_match)
        else:
            return jsonify({'error': 'Benzer sonuç bulunamadı.'}), 404

    except Exception as e:
        return jsonify({'error': f'Hata: {e}'}), 500

# Debug endpoint'i - embedding sayısını kontrol et
@app.route('/debug', methods=['GET'])
def debug():
    try:
        cursor.execute("SELECT COUNT(*) FROM embeddings")
        count = cursor.fetchone()[0]
        
        cursor.execute("SELECT id, data_type, label FROM embeddings")
        embeddings = cursor.fetchall()
        
        return jsonify({
            'total_embeddings': count,
            'embeddings': [{'id': row[0], 'type': row[1], 'label': row[2]} for row in embeddings]
        })
    except Exception as e:
        return jsonify({'error': f'Debug hatası: {e}'}), 500

# Flask uygulaması başlatılıyor
if __name__ == '__main__':
    app.run(debug=True) 