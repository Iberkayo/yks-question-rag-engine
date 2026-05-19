# YKS Question RAG Engine

## Project

**YKS Question RAG Engine** — TYT/AYT/YKS deneme PDF'lerinden soru bazlı veri çıkarıp, RAG destekli soru hazırlama motoru.

## Amaç

TYT ve AYT deneme sınavlarının PDF'lerini yapılandırılmış, aranabilir ve yeniden kullanılabilir soru bankasına dönüştürmek. Her soru; metin, şıklar, konu etiketi, zorluk seviyesi ve vektör embedding'i ile tutulacak. Retrieval augmented generation (RAG) ile benzer sorulardan yola çıkarak yeni, özgün sorular üretilecek.

## İlk Hedef

> 1 deneme PDF → soru bazlı JSONL

İlk milestone'da tek bir deneme PDF'si:
- Sayfa bazlı text'e ayrılacak
- Soru sınırları tespit edilecek
- Her soru ayrı JSON kaydı olacak
- Metadata (sınav türü, ders, konu, zorluk) etiketlenecek

## Neden RAG?

- Deneme üreticilerinin kendi içeriklerinden türetilmiş, telif ihlali riski düşük sorular oluşturmak
- Öğrenci/seviye bazlı kişiselleştirilmiş deneme setleri üretmek
- Benzer soru örneklerini vektör uzayından çekerek LLM'in "inspiration" almasını sağlamak
- Sadece LLM'e "bana TYT Matematik sorusu yaz" demek yerine, gerçek soru kalıplarını kullanmak

## Planlanan Pipeline

```
PDF
  → page text extraction (pymupdf)
  → question segmentation (header/footer temizliği + soru başlangıç tespiti)
  → metadata labeling (LLM / rule-based classifier)
  → vector retrieval (Qdrant + OpenAI embeddings)
  → question generation (retrieved örnekler + prompt → yeni soru)
```

## İlk Gerçek Teknik Milestone

```bash
python scripts/inspect_pdf.py
```

ile PDF parse edilebilir mi, text kalitesi yeterli mi, sayfa düzeni soru tespiti için uygun mu kontrol edilecek.

## Telif Notu

Telifli deneme PDF'leri public repo'ya konmayacak. Repo sadece kod ve örnek/synthetic veri içerecek. Gerçek PDF'ler local ortamda veya private storage'da tutulacak.

## Proje Yapısı

```
.
├── data/
│   ├── raw/exams/          # Deneme PDF'leri (gitignore)
│   ├── processed/          # JSONL, embeddings, manifest
│   └── eval/               # Inspection ve audit raporları
├── scripts/
│   ├── inspect_pdf.py      # PDF text kalite kontrolü
│   ├── extract_questions.py # Soru çıkarma (placeholder)
│   └── build_question_manifest.py # Manifest oluşturma (placeholder)
├── src/
│   ├── ingestion/          # PDF okuma, temizleme
│   ├── parsing/            # Soru segmentasyonu
│   ├── retrieval/          # Vektör DB sorguları
│   ├── generation/         # LLM ile soru üretimi
│   ├── evaluation/         # Kalite değerlendirme
│   ├── rag/                # RAG pipeline orchestration
│   ├── eval/               # Eski yapı (sabit tutuldu)
│   └── config/             # Ayarlar, Pydantic settings
├── tests/
│   ├── unit/
│   └── integration/
├── docs/
│   └── yks_question_rag_plan.md
├── .env.example
├── requirements.txt
└── README.md
```
