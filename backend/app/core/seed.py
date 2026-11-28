from pathlib import Path
from sqlalchemy.orm import Session
from app.api.auth import ensure_default_roles
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.document_processing.parser import compute_sha256
from app.models.entities import (
    Conversation,
    Document,
    DocumentVersion,
    Feedback,
    Message,
    MessageSource,
    Organization,
    OrganizationMember,
    Permission,
    User,
)
from app.rag.engine import execute_rag_pipeline
from app.services.audit_service import record_audit_log
from app.workers.celery_app import process_document_ingestion_sync

NUSANTARA_DOCS = [
    {
        "title": "Buku Panduan Karyawan & Kebijakan Cuti (Employee Handbook 2026)",
        "filename": "Employee_Handbook_HR_Policy_2026.md",
        "category": "HR & People",
        "content": """# BUKU PANDUAN KARYAWAN (EMPLOYEE HANDBOOK 2026) — PT NUSANTARA TECH CORP

## Halaman 1: Profil Perusahaan, Kebijakan Cuti Tahunan & Izin Kerja

0. **Profil & Identitas Perusahaan**:
   - **Nama Resmi Perusahaan**: **PT Nusantara Tech Corp** (dikenal juga sebagai **Nusantara Tech**).
   - **Bidang Usaha & Industri**: Perusahaan teknologi yang bergerak di bidang *Enterprise Software, Artificial Intelligence, & Financial Technology (FinTech)*.
   - **Kontak Resmi HR & Admin Perusahaan**: `admin@nusantaratech.co.id` atau `hr-helpdesk@nusantaratech.co.id`.

1. **Kuota Cuti Tahunan (Annual Leave)**:
   - Setiap karyawan tetap (permanent employee) berhak mendapatkan **12 hari kerja cuti tahunan** berbayar per tahun kalender setelah melewati masa percobaan (probation) selama 3 bulan.
   - Karyawan dengan masa kerja lebih dari 5 tahun mendapatkan tambahan kuota apresiasi menjadi **15 hari kerja cuti tahunan**.
   - Sisa cuti tahunan dapat dibawa ke tahun berikutnya (carry-over) maksimal **5 hari kerja** dan wajib digunakan sebelum tanggal **31 Maret**.

2. **Prosedur Pengajuan Cuti & Izin Tidak Masuk Kerja**:
   - Pengajuan cuti tahunan rutin wajib diajukan melalui portal HRIS internal minimal **3 hari kerja (H-3)** sebelum tanggal pelaksanaan cuti dan disetujui oleh Atasan Langsung (Line Manager) serta diketahui oleh HR Operations.
   - Untuk **Izin Sakit (Sick Leave)**: Karyawan wajib menginformasikan kepada Atasan Langsung dan tim HR melalui pesan resmi sebelum pukul **09:00 WIB** pada hari pertama tidak masuk kerja. Jika izin sakit berlangsung lebih dari **1 hari**, karyawan wajib melampirkan **Surat Keterangan Dokter (Medical Certificate)** asli saat kembali bekerja.
   - **Cuti Khusus Berbayar**: Cuti melahirkan bagi karyawan wanita diberikan selama **3 bulan (90 hari kalender)** penuh, sedangkan cuti mendampingi istri melahirkan bagi karyawan pria diberikan selama **5 hari kerja**.
\f
## Halaman 2: Jam Kerja, Lembur & Ketentuan Kehadiran

1. **Jam Kerja Operasional**:
   - Hari kerja standar adalah **Senin hingga Jumat**, pukul **08:30 WIB hingga 17:30 WIB** (dengan waktu istirahat pukul 12:00 – 13:00 WIB), total **40 jam kerja per minggu**.
   - Toleransi keterlambatan presensi pagi adalah maksimal **15 menit** (hingga pukul 08:45 WIB).

2. **Kebijakan Kerja Hybrid (Work From Home / WFH)**:
   - Nusantara Tech menerapkan skema **Hybrid 3:2**, di mana karyawan wajib bekerja dari kantor (WFO) minimal **3 hari seminggu** (Selasa, Rabu, Kamis) dan dapat bekerja jarak jauh (WFH) maksimal **2 hari seminggu** (Senin dan Jumat) dengan persetujuan Manager.
""",
    },
    {
        "title": "SOP Pengajuan Reimbursement, Perjalanan Dinas & Klaim Medis",
        "filename": "SOP_Prosedur_Reimbursement_Finance.md",
        "category": "Finance & Reimbursement",
        "content": """# STANDAR OPERASIONAL PROSEDUR (SOP) REIMBURSEMENT & KLAIM BIAYA

## Halaman 1: Prosedur Pengajuan Reimbursement Operasional & Medis

1. **Langkah-langkah Prosedur Pengajuan Reimbursement**:
   - **Langkah 1**: Kumpulkan bukti transaksi asli berupa kwitansi resmi, struk tercetak, atau e-invoice yang mencantumkan tanggal transaksi, nominal biaya, dan nama vendor.
   - **Langkah 2**: Masuk ke sistem Finance Portal dan unggah scan bukti pembayaran paling lambat **14 hari kalender** setelah tanggal transaksi terjadi.
   - **Langkah 3**: Pengajuan akan diverifikasi oleh Atasan Langsung (maksimal 2 hari kerja) dan diaudit oleh Divisi Finance (maksimal 3 hari kerja).
   - **Langkah 4**: Pencairan dana reimbursement dilakukan secara otomatis ke rekening payroll karyawan setiap **hari Jumat pada minggu ke-2 dan minggu ke-4** setiap bulannya.

2. **Plafon & Batas Maksimal Klaim Kesehatan Rawat Jalan (Outpatient Medical)**:
   - Karyawan Level Staff/Associate: Plafon klaim kesehatan rawat jalan, kacamata, dan gigi sebesar **Rp 6.000.000 per tahun**.
   - Karyawan Level Senior/Manager: Plafon klaim kesehatan rawat jalan sebesar **Rp 12.000.000 per tahun**.
\f
## Halaman 2: Tunjangan Perjalanan Dinas (Business Travel Allowance)

1. **Akomodasi & Transportasi Perjalanan Dinas**:
   - Tiket pesawat kelas ekonomi dan pemesanan hotel (maksimal setara bintang 4 dengan batas tarif **Rp 1.250.000 per malam**) dipesan melalui Corporate Travel Desk minimal **5 hari sebelum keberangkatan**.
   - Uang saku harian (Per Diem / Daily Meal Allowance) selama perjalanan dinas domestik adalah **Rp 350.000 per hari**, dan perjalanan dinas internasional adalah **USD 75 per hari**.
""",
    },
    {
        "title": "Panduan Onboarding & Dokumen Administrasi Karyawan Baru",
        "filename": "Panduan_Onboarding_Karyawan_Baru.md",
        "category": "Onboarding",
        "content": """# PANDUAN ONBOARDING KARYAWAN BARU — NUSANTARA TECH CORP

## Halaman 1: Daftar Dokumen Wajib untuk Proses Onboarding

Setiap karyawan baru wajib menyerahkan dokumen administrasi berikut ke portal HR Onboarding paling lambat **3 hari kerja sebelum Hari Pertama Kerja (Day-1)**:
1. **Salinan KTP (Kartu Tanda Penduduk)** yang masih berlaku dan Kartu Keluarga (KK).
2. **Salinan NPWP (Nomor Pokok Wajib Pajak)** untuk keperluan pemotongan pajak PPh 21.
3. **Ijazah Pendidikan Terakhir** beserta Transkrip Nilai resmi.
4. **Kartu BPJS Kesehatan & BPJS Ketenagakerjaan** (jika sudah memiliki dari perusahaan sebelumnya).
5. **Buku Tabungan / Nomor Rekening Bank BCA atau Bank Mandiri** atas nama pribadi karyawan untuk keperluan transfer gaji bulanan (payroll).
6. **Surat Pengalaman Kerja (Paklaring)** dari perusahaan sebelumnya (khusus non-fresh graduate) dan Pas Foto formal ukuran 4x6 berlatar belakang biru/merah.

## Halaman 2: Agenda Orientasi Minggu Pertama & Pengambilan Laptop Kerja

- **Hari Pertama (Day-1)**: Sesi Welcome Onboarding bersama HR pukul 09:00 WIB, penandatanganan Perjanjian Kerja & Non-Disclosure Agreement (NDA), serta serah terima **Laptop Kerja (MacBook Pro / ThinkPad)** beserta akses akun email korporat, SSO, dan VPN dari tim IT Helpdesk.
- **Tanggal Pembayaran Gaji (Payroll Schedule)**: Gaji pokok dan tunjangan tetap dibayarkan setiap **tanggal 25** setiap bulannya (jika tanggal 25 jatuh pada hari libur/akhir pekan, gaji dibayarkan pada hari kerja sebelumnya).
""",
    },
    {
        "title": "Kebijakan Keamanan Informasi, Password, VPN & Perangkat IT",
        "filename": "SOP_IT_Security_&_Data_Protection.md",
        "category": "IT & Security",
        "content": """# KEBIJAKAN KEAMANAN INFORMASI & PERANGKAT IT (ISO 27001 COMPLIANCE)

## Halaman 1: Standar Password, MFA, dan Penggunaan VPN

1. **Kebijakan Kata Sandi (Password & Multi-Factor Authentication)**:
   - Seluruh akun karyawan wajib mengaktifkan **Multi-Factor Authentication (MFA / 2FA)** menggunakan aplikasi autentikator resmi.
   - Panjang password minimal **12 karakter** dengan kombinasi huruf besar, huruf kecil, angka, dan simbol, serta wajib diperbarui setiap **90 hari**.
2. **Akses Jaringan Internal & VPN**:
   - Saat bekerja dari luar kantor (WFH), karyawan wajib terhubung ke **WireGuard Corporate VPN** sebelum mengakses repositori kode, server database internal, maupun dashboard produksi.
   - Dilarang keras mengunggah dokumen rahasia perusahaan atau data pribadi pelanggan (PII) ke layanan AI publik yang tidak terotorisasi.
3. **Pelaporan Insiden Keamanan (Security Incident SLA)**:
   - Apabila terjadi kehilangan laptop kerja atau indikasi phishing/kebocoran akses, karyawan wajib melapor ke **SOC / IT Security Helpdesk (`security@nusantaratech.co.id`) dalam waktu maksimal 1 jam (60 menit)** sejak insiden diketahui.
""",
    },
]

GLOBAL_FINSERVE_DOCS = [
    {
        "title": "Global FinServe Annual Leave & Treasury Compliance Policy",
        "filename": "Global_FinServe_Compliance_2026.md",
        "category": "SOP & Operations",
        "content": """# GLOBAL FINSERVE LTD — INTERNAL COMPLIANCE & HR POLICY

## Page 1: Global FinServe Leave & Trading Blackout Rules

1. **Annual Leave Entitlement at Global FinServe**:
   - All Global FinServe employees receive **22 working days of annual leave** per year and must take a mandatory continuous **5-day compliance block leave** annually.
2. **Trading Blackout Window**:
   - Employees in Treasury and Risk divisions are strictly prohibited from executing personal equities trades during the 15-day quarterly earnings blackout period.
""",
    }
]


def seed_initial_data(db: Session) -> None:
    Base.metadata.create_all(bind=engine)
    roles_map = ensure_default_roles(db)

    # Seed permissions
    perm_specs = [
        ("chat:use", "Ask questions and view grounded citations"),
        ("documents:read", "View organization documents"),
        ("documents:write", "Upload, edit, reprocess, and delete documents"),
        ("users:manage", "Invite, update, and deactivate organization members"),
        ("analytics:view", "View company analytics, feedback, and audit logs"),
        ("platform:manage", "Manage multi-tenant organizations and platform health"),
    ]
    for code, desc in perm_specs:
        if not db.query(Permission).filter(Permission.code == code).first():
            db.add(Permission(code=code, description=desc))
    db.commit()

    # Check if already seeded
    existing_org = db.query(Organization).filter(Organization.slug == "nusantara-tech").first()
    if existing_org:
        return

    # 1. Create Primary Organization: Nusantara Tech Corp
    org1 = Organization(
        name="Nusantara Tech Corp",
        slug="nusantara-tech",
        domain="nusantaratech.co.id",
        industry="Enterprise Software & Financial Technology",
        plan="enterprise",
        is_active=True,
        allow_employee_upload=False,
        chunk_size=600,
        chunk_overlap=100,
        top_k=4,
        similarity_threshold=0.15,
    )
    db.add(org1)

    # 2. Create Secondary Organization for Multi-Tenant Isolation Proof: Global FinServe Ltd
    org2 = Organization(
        name="Global FinServe Ltd",
        slug="global-finserve",
        domain="globalfinserve.com",
        industry="Banking & Capital Markets",
        plan="pro",
        is_active=True,
        allow_employee_upload=False,
        chunk_size=600,
        chunk_overlap=100,
        top_k=4,
        similarity_threshold=0.15,
    )
    db.add(org2)
    db.flush()

    # Create Super Admin
    super_admin = User(
        email="superadmin@enterprise-ai.com",
        full_name="Azhar Zuhro (Platform Super Admin)",
        password_hash=hash_password("SuperAdmin@2026!"),
        is_active=True,
        is_super_admin=True,
    )
    # Create Company Admin for Nusantara Tech
    comp_admin1 = User(
        email="admin@nusantaratech.co.id",
        full_name="Rina Wijaya (HR & Knowledge Admin)",
        password_hash=hash_password("Admin@2026!"),
        is_active=True,
        is_super_admin=False,
    )
    # Create Employee for Nusantara Tech
    emp1 = User(
        email="budi.santoso@nusantaratech.co.id",
        full_name="Budi Santoso (Product Engineer)",
        password_hash=hash_password("Employee@2026!"),
        is_active=True,
        is_super_admin=False,
    )
    # Create Company Admin & Employee for Global FinServe (Tenant 2)
    comp_admin2 = User(
        email="admin@globalfinserve.com",
        full_name="Michael Vance (FinServe Admin)",
        password_hash=hash_password("Admin@2026!"),
        is_active=True,
        is_super_admin=False,
    )
    emp2 = User(
        email="sarah.chen@globalfinserve.com",
        full_name="Sarah Chen (Risk Analyst)",
        password_hash=hash_password("Employee@2026!"),
        is_active=True,
        is_super_admin=False,
    )
    db.add_all([super_admin, comp_admin1, emp1, comp_admin2, emp2])
    db.flush()

    db.add_all(
        [
            OrganizationMember(
                organization_id=org1.id,
                user_id=super_admin.id,
                role_id=roles_map["SUPER_ADMIN"].id,
                department="Platform Operations",
                job_title="Super Administrator",
                is_active=True,
            ),
            OrganizationMember(
                organization_id=org1.id,
                user_id=comp_admin1.id,
                role_id=roles_map["COMPANY_ADMIN"].id,
                department="People & Operations",
                job_title="Head of HR & Knowledge Management",
                is_active=True,
            ),
            OrganizationMember(
                organization_id=org1.id,
                user_id=emp1.id,
                role_id=roles_map["EMPLOYEE"].id,
                department="Engineering",
                job_title="Senior Product Engineer",
                is_active=True,
            ),
            OrganizationMember(
                organization_id=org2.id,
                user_id=comp_admin2.id,
                role_id=roles_map["COMPANY_ADMIN"].id,
                department="Compliance",
                job_title="VP of Compliance",
                is_active=True,
            ),
            OrganizationMember(
                organization_id=org2.id,
                user_id=emp2.id,
                role_id=roles_map["EMPLOYEE"].id,
                department="Treasury Risk",
                job_title="Risk Analyst",
                is_active=True,
            ),
        ]
    )
    db.commit()

    # Ingest Nusantara Tech Knowledge Base Documents
    for spec in NUSANTARA_DOCS:
        raw_bytes = spec["content"].encode("utf-8")
        doc = Document(
            organization_id=org1.id,
            uploaded_by_id=comp_admin1.id,
            title=spec["title"],
            filename=spec["filename"],
            file_extension=".md",
            mime_type="text/markdown",
            file_size=len(raw_bytes),
            storage_path="",
            category=spec["category"],
            status="Pending",
            current_version=1,
        )
        db.add(doc)
        db.flush()

        org_dir = Path(settings.STORAGE_DIR) / org1.id / doc.id
        org_dir.mkdir(parents=True, exist_ok=True)
        file_path = org_dir / f"v1_{spec['filename']}"
        file_path.write_bytes(raw_bytes)
        doc.storage_path = str(file_path)

        ver = DocumentVersion(
            document_id=doc.id,
            organization_id=org1.id,
            version_number=1,
            filename=spec["filename"],
            file_size=len(raw_bytes),
            storage_path=str(file_path),
            checksum_sha256=compute_sha256(raw_bytes),
            uploaded_by_id=comp_admin1.id,
            change_notes="Initial knowledge base seed",
        )
        db.add(ver)
        db.commit()
        process_document_ingestion_sync(db, doc.id)

    # Ingest Global FinServe Knowledge Base Document
    for spec in GLOBAL_FINSERVE_DOCS:
        raw_bytes = spec["content"].encode("utf-8")
        doc = Document(
            organization_id=org2.id,
            uploaded_by_id=comp_admin2.id,
            title=spec["title"],
            filename=spec["filename"],
            file_extension=".md",
            mime_type="text/markdown",
            file_size=len(raw_bytes),
            storage_path="",
            category=spec["category"],
            status="Pending",
            current_version=1,
        )
        db.add(doc)
        db.flush()

        org_dir = Path(settings.STORAGE_DIR) / org2.id / doc.id
        org_dir.mkdir(parents=True, exist_ok=True)
        file_path = org_dir / f"v1_{spec['filename']}"
        file_path.write_bytes(raw_bytes)
        doc.storage_path = str(file_path)

        ver = DocumentVersion(
            document_id=doc.id,
            organization_id=org2.id,
            version_number=1,
            filename=spec["filename"],
            file_size=len(raw_bytes),
            storage_path=str(file_path),
            checksum_sha256=compute_sha256(raw_bytes),
            uploaded_by_id=comp_admin2.id,
            change_notes="Initial tenant seed",
        )
        db.add(ver)
        db.commit()
        process_document_ingestion_sync(db, doc.id)

    # Seed realistic employee conversations & feedback in Nusantara Tech
    sample_questions = [
        "Berapa jumlah cuti tahunan karyawan dan bagaimana aturan carry-over?",
        "Apa prosedur pengajuan reimbursement dan kapan dana dicairkan?",
        "Dokumen apa saja yang dibutuhkan untuk proses onboarding karyawan baru?",
    ]
    for q_text in sample_questions:
        conv = Conversation(
            organization_id=org1.id,
            user_id=emp1.id,
            title=q_text[:50],
        )
        db.add(conv)
        db.flush()

        u_msg = Message(
            conversation_id=conv.id,
            organization_id=org1.id,
            user_id=emp1.id,
            role="user",
            content=q_text,
            is_grounded=True,
            confidence_score=1.0,
        )
        db.add(u_msg)
        db.flush()

        rag = execute_rag_pipeline(db=db, organization=org1, question=q_text)
        a_msg = Message(
            conversation_id=conv.id,
            organization_id=org1.id,
            user_id=None,
            role="assistant",
            content=rag.answer,
            is_grounded=rag.is_grounded,
            confidence_score=rag.confidence_score,
            llm_provider=rag.llm_provider,
            llm_model=rag.llm_model,
            latency_ms=rag.latency_ms,
            prompt_tokens=rag.prompt_tokens,
            completion_tokens=rag.completion_tokens,
        )
        db.add(a_msg)
        db.flush()

        for rank_idx, src in enumerate(rag.sources, start=1):
            db.add(
                MessageSource(
                    message_id=a_msg.id,
                    document_id=src.document_id,
                    chunk_id=src.chunk_id,
                    document_name=src.document_name,
                    category=src.category,
                    page_number=src.page_number,
                    excerpt=src.content[:650],
                    similarity_score=src.similarity_score,
                    rank_order=rank_idx,
                )
            )

        db.add(
            Feedback(
                organization_id=org1.id,
                user_id=emp1.id,
                conversation_id=conv.id,
                message_id=a_msg.id,
                rating="positive",
                comment="Jawaban sangat jelas dan langsung merujuk halaman buku panduan HR.",
            )
        )
        db.commit()

    record_audit_log(
        db=db,
        actor_email=comp_admin1.email,
        action="system.initial_seed",
        resource_type="organization",
        organization_id=org1.id,
        user_id=comp_admin1.id,
        resource_id=org1.id,
        ip_address="127.0.0.1",
        details={"seeded_documents": len(NUSANTARA_DOCS)},
    )


if __name__ == "__main__":
    session = SessionLocal()
    try:
        seed_initial_data(session)
        print("Enterprise AI Chatbot database seeded successfully.")
    finally:
        session.close()

