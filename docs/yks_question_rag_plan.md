# YKS Question RAG Engine — Plan

## 1. Problem Tanımı

TYT/AYT deneme sınavları genellikle PDF formatında dağıtılır. Bu PDF'ler:
- Aranabilir değildir (soru bazlı index yok)
- Yapılandırılmış veri içermez
- Konu/kazanım etiketleri manuel eklenmelidir
- Benzer soruları bulmak için gözle inceleme gerekir

Amacımız: PDF'leri soru bazlı, etiketli, vektörle aranabilir bir veri tabanına dönüştürmek.

## 2. Hedef Ürün

Bir RAG destekli soru hazırlama motoru:
- Input: Deneme PDF'leri + "TYT Matematik, orta zorluk, geometri"
- Retrieval: Benzer sorular vektör DB'den çekilir
- Generation: LLM, retrieved örneklerden yola çıkarak yeni soru üretir
- Output: Yeni soru + şıklar + cevap + açıklama

## 3. Veri Kaynakları

- TYT/AYT deneme kitapçıkları (PDF)
- Cevap anahtarları (varsa ayrı PDF veya sayfa)
- Konu/kazanım listeleri (MEB müfredatı, CSV/JSON)

## 4. Telif / Public Data Riski

- Gerçek deneme PDF'leri **telifli**dir. Public repo'ya konmaz.
- Repo sadece kod, örnek/synthetic veri ve metadata şeması içerir.
- PDF'ler local ortamda veya private storage'da tutulur.
- LLM ile üretilen sorular, orijinal soruların birebir kopyası olmamalıdır.
- Retrieval → sadece "inspiration" amaçlı; LLM'in direkt kopyalaması engellenmeli.

## 5. PDF Parsing Stratejisi

- **Araç**: `pymupdf` (hızlı, Türkçe uyumlu)
- **Adım 1**: `page.get_text()` ile raw text çıkarımı
- **Adım 2**: Sayfa numarası, header/footer temizliği
- **Adım 3**: `scripts/inspect_pdf.py` ile kalite kontrolü
- **Zorluk**: Sorular birden fazla sayfaya yayılabilir. Sayfa sonu/sonraki sayfa başı mantığı kurulmalı.

## 6. Soru Bazlı Chunking Stratejisi

> **Mimari Karar**: Bu projede chunk = soru olmalı.

Sayfa bazlı veya sabit token chunking ilk aşamada doğru değil. Çünkü:
- Bir soru 1-3 sayfa arası değişebilir
- Sorunun içinde tablo, şekil, paragraf olabilir
- Soruyu ortadan kesmek anlamı bozar

**Strateji**:
1. Soru başlangıç işaretçilerini tespit et (örn. "1.", "Soru 1", "Aşağıdakilerden...")
2. Bir sonraki soru başlangıcına kadar olan text'i tek chunk olarak al
3. Chunk'a metadata ekle: başlangıç sayfası, bitiş sayfası, sıra no

## 7. Metadata Şeması

Her soru kaydı şu alanları içerecek:

```json
{
  "question_id": "uuid",
  "source_pdf": "deneme_a_tyt_mat_2024.pdf",
  "page_start": 3,
  "page_end": 3,
  "question_number": 1,
  "exam_type": "TYT",
  "subject": "Matematik",
  "topic": "Geometri",
  "difficulty": null,
  "question_text": "...",
  "options": {
    "A": "...",
    "B": "...",
    "C": "...",
    "D": "...",
    "E": "..."
  },
  "correct_answer": "B",
  "explanation": null,
  "has_image": false,
  "image_refs": [],
  "text_hash": "md5",
  "embedding_id": null
}
```

> **Mimari Karar**: Şıklar ayrı alanlarda tutulacak.
> **Mimari Karar**: Cevap anahtarı varsa bağlanacak (ayrı sayfa/PDF'den).
> **Mimari Karar**: Konu/kazanım bilgisi PDF'de yoksa sonradan LLM/classifier ile etiketlenecek.

## 8. RAG Retrieval Mantığı

- **Embedding modeli**: OpenAI `text-embedding-3-small` (veya büyük)
- **Vektör DB**: Qdrant
- **Collection**: `yks_questions`
- **Query**: Yeni soru üretimi talebi → embedding'e çevir → en yakın N soruyu getir
- **Filtreler**: Sınav türü, ders, zorluk seviyesi

> **Mimari Karar**: Retrieval yeni soru üretirken benzer soru örneklerini getirmek için kullanılacak.

## 9. Soru Üretim Pipeline'ı

```
Kullanıcı Talebi
  → Konu + Zorluk + Sınav Türü
  → Vektör DB'den benzer soruları retrieve et (top-k=5)
  → Prompt oluştur: "Aşağıdaki örnek soruların tarzında, ama farklı bir soru yaz..."
  → LLM (gpt-4o / gpt-4o-mini)
  → Çıktı: Yeni soru + şıklar + cevap + açıklama
```

> **Mimari Karar**: LLM retrieved soruları birebir kopyalamamalı. Prompt'ta "farklı bir soru", "benzer tarzda ama özgün" vurgusu yapılacak.

## 10. Evaluation Planı

- **Parse doğruluğu**: İnsan tarafından 100 soru üzerinde manuel kontrol
- **Segmentasyon doğruluğu**: Soru başlangıç/bitiş tespiti doğruluğu
- **Metadata doğruluğu**: Konu/zorluk etiketlerinin doğruluğu (varsa ground truth ile karşılaştır)
- **Retrieval kalitesi**: Query → retrieved soruların alakası (manuel değerlendirme)
- **Generation kalitesi**: Üretilen soruların:
  - TYT/AYT seviyesine uygunluğu
  - Özgünlüğü (orijinal soruya benzerlik skoru)
  - Şıkların tutarlılığı
  - Cevap anahtarının doğruluğu

## 11. MVP Roadmap

| Aşama | Hedef | Çıktı |
|-------|-------|-------|
| **MVP-0** | PDF parse edilebilir mi? | `scripts/inspect_pdf.py` + `pdf_inspection.xlsx` |
| **MVP-1** | Soru segmentation | `scripts/extract_questions.py` → JSONL |
| **MVP-2** | Metadata + manifest | `scripts/build_question_manifest.py` → manifest.jsonl |
| **MVP-3** | Embedding + Qdrant | `src/ingestion/` + `src/retrieval/` |
| **MVP-4** | RAG question generation | `src/generation/` + pipeline |
| **MVP-5** | Evaluation + iterasyon | `src/evaluation/` + test suite |

## 12. Önemli Mimari Kararlar (Özet)

1. **Chunk = Soru**: Sayfa bazlı veya sabit token chunking doğru değil.
2. **Her soru ayrı JSON kaydı**: Kolon bazlı değil, satır bazlı.
3. **Şıklar ayrı alanlarda**: `options.A`, `options.B` şeklinde.
4. **Cevap anahtarı bağlanacak**: Ayrı kaynak varsa merge edilecek.
5. **Konu/kazanım sonradan etiketlenecek**: PDF'de yoksa LLM/classifier.
6. **Retrieval = inspiration**: Yeni soru üretirken benzer örnekler getirilecek.
7. **LLM kopyalamayacak**: Prompt'ta özgünlük vurgusu.
