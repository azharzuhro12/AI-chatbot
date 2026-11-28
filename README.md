# AI Chatbot — RAG Knowledge Base Platform

Aplikasi chatbot berbasis **Retrieval-Augmented Generation (RAG)** yang menjawab pertanyaan pengguna berdasarkan dokumen sumber yang diunggah oleh admin. Sistem ini dapat digunakan sebagai layanan informasi publik, *customer service* otomatis, maupun pusat bantuan internal perusahaan.

Semua pengguna dapat langsung mengakses halaman utama dan bertanya ke chatbot tanpa perlu login terlebih dahulu. Login hanya digunakan oleh admin untuk mengunggah dokumen sumber, memperbarui basis pengetahuan (*knowledge base*), dan melihat statistik penggunaan. Jika pertanyaan pengguna tidak ditemukan di dalam dokumen sumber, chatbot akan memberitahu bahwa informasi tersebut belum tersedia dan mengarahkan pengguna untuk menghubungi admin.

---

## Demo Aplikasi

![Demo Aplikasi](demo-chatbot.gif)

Video resolusi penuh tersedia di [demo-chatbot.mp4](demo-chatbot.mp4) atau [demo-chatbot.webm](demo-chatbot.webm).

---

## Fitur Utama

1. **Chatbot Tanpa Login untuk Pengguna**
   - Pengguna dapat langsung membuka halaman utama dan mengajukan pertanyaan dalam Bahasa Indonesia maupun Bahasa Inggris.
   - Mendukung pertanyaan lanjutan (*follow-up questions*), toleransi salah ketik (*typo*), serta merespons sapaan atau ucapan terima kasih secara natural.
   - Dilengkapi riwayat percakapan, pencarian riwayat, filter kategori topik, dan tombol salin jawaban.

2. **Jawaban Berbasis Dokumen Sumber (RAG)**
   - Setiap jawaban diambil dari dokumen yang telah diunggah dan diindeks ke dalam database vektor.
   - Apabila informasi yang ditanyakan tidak ada di dalam dokumen sumber, chatbot tidak akan mengarang jawaban dan akan mengarahkan pengguna ke admin.

3. **Manajemen Dokumen oleh Admin (Knowledge Base)**
   - Mendukung unggah dokumen berformat **PDF**, **DOCX**, **TXT**, dan **Markdown (`.md`)**.
   - Dokumen yang diunggah otomatis diekstrak teksnya, dibagi menjadi bagian-bagian teks (*chunks*) dengan menyimpan nomor halaman, lalu diubah menjadi vektor (*embeddings*).
   - Admin dapat memperbarui versi dokumen, memproses ulang indeks (*reprocess*), menonaktifkan dokumen sementara, atau menghapus dokumen beserta data vektornya.

4. **Dashboard Admin & Keamanan**
   - Menampilkan statistik jumlah dokumen terindeks, jumlah pertanyaan harian, topik yang paling sering ditanyakan, dan ulasan kepuasan pengguna (*feedback*).
   - Autentikasi admin menggunakan Argon2id, JWT access token, rotasi refresh token, pembatasan laju permintaan (*rate limiting*), validasi file unggahan, dan pencatatan *audit log*.

---

## Teknologi yang Digunakan

- **Frontend:** Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS
- **Backend:** Python 3.12+, FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2
- **Database & Cache:** PostgreSQL 16 (`pgvector`), Redis 7, Celery 5
- **AI & Pemrosesan Dokumen:** Hybrid Vector & Keyword Retrieval (384-D embeddings), Configurable LLM Provider (`openai/gpt-oss-120b` / `Gemini` / `GLM`), `pypdf`, `python-docx`
- **Testing & Deployment:** Pytest, Docker, Docker Compose, Nginx

---

## Struktur Direktori

```text
AI-chatbot/
├── backend/
│   ├── app/
│   │   ├── ai/                  # Modul embedding, normalisasi teks, dan koneksi LLM
│   │   ├── api/                 # Endpoint REST API (auth, chat, documents, organizations, admin)
│   │   ├── core/                # Konfigurasi aplikasi, database, keamanan, dan data awal (seed)
│   │   ├── document_processing/ # Ekstraksi teks PDF/DOCX/TXT/MD dan pemotongan teks (chunker)
│   │   ├── models/              # Skema tabel database SQLAlchemy
│   │   ├── rag/                 # Orkestrasi pencarian dokumen dan penyusunan jawaban RAG
│   │   ├── schemas/             # Skema validasi request dan response Pydantic
│   │   ├── services/            # Pencatatan audit log
│   │   ├── workers/             # Worker pemrosesan dokumen di latar belakang
│   │   └── main.py              # Entrypoint server FastAPI
│   ├── migrations/              # Migrasi database Alembic
│   ├── tests/                   # Pengujian otomatis (Pytest)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/                 # Halaman Next.js (/chat, /login, /register, /admin/*)
│   │   ├── components/          # Komponen navigasi dan perender Markdown
│   │   ├── context/             # State autentikasi
│   │   ├── lib/                 # Klien HTTP API
│   │   └── types/               # Tipe data TypeScript
│   ├── package.json
│   └── tsconfig.json
├── infrastructure/
│   ├── docker/                  # Dockerfile backend dan frontend
│   └── nginx/                   # Konfigurasi reverse proxy Nginx
├── docs/                        # Dokumentasi arsitektur, API, database, keamanan, dan deployment
├── demo-chatbot.gif             # Animasi pratinjau aplikasi
├── demo-chatbot.mp4             # Video demo aplikasi (MP4)
├── demo-chatbot.webm            # Video demo aplikasi (WebM)
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Cara Menjalankan

### 1. Menjalankan Secara Lokal

**Backend (FastAPI):**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp ../.env.example .env
alembic upgrade head
python -m app.core.seed

uvicorn app.main:app --host 0.0.0.0 --port 8040 --reload
```

**Frontend (Next.js):**
```bash
cd frontend
npm install
npm run dev
```

Akses aplikasi:
- **Halaman Chatbot:** `http://localhost:3040`
- **Halaman Login Admin:** `http://localhost:3040/login`
- **Dokumentasi API (Swagger):** `http://localhost:8040/api/v1/docs`

### 2. Menjalankan dengan Docker Compose

```bash
cp .env.example .env
docker compose up -d --build
```

---

## Akun Demo

Pengguna biasa dapat langsung bertanya di halaman utama tanpa login. Untuk mencoba halaman admin dan fitur unggah dokumen sumber, gunakan akun berikut:

| Peran | Email | Password | Keterangan |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin@nusantaratech.co.id` | `Admin@2026!` | Mengunggah dokumen sumber, melihat statistik, dan mengelola pengguna |
| **Pengguna** | `budi.santoso@nusantaratech.co.id` | `Employee@2026!` | Akun pengguna standar |
| **Super Admin** | `superadmin@enterprise-ai.com` | `SuperAdmin@2026!` | Mengelola daftar organisasi/workspace |

---

## Pengujian

Untuk menjalankan pengujian otomatis pada backend:

```bash
cd backend
pytest -v
```
