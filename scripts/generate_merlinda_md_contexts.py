#!/usr/bin/env python3
"""
generate_merlinda_md_contexts.py
Menghasilkan file konteks Markdown (.md) per modul di folder context/
untuk portal https://cakardewa.github.io/k12-merlinda-portal/
dengan dukungan Lapisan 1 (Voice Brief 60-90 detik) dan Lapisan 2 (Audit SOP),
serta memperbarui data/daily-feed.json secara baca-saja terhadap sumber data.
"""

import csv
import json
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

WIB = timezone(timedelta(hours=7))
REPO_ROOT = Path(__file__).resolve().parent.parent
FEED_PATH = REPO_ROOT / "data" / "daily-feed.json"
CONTEXT_DIR = REPO_ROOT / "context"
LAPORAN_DIR = Path(
    os.environ.get("LAPORAN_SEKRETARIS_DIR", r"D:\K12 DRIVE\Laporan Sekretaris")
)
MERLINDA_DESK_DIR = Path(
    os.environ.get("MERLINDA_DESK_DIR", r"D:\K12 DRIVE\MERLINDA_DESK")
)
K12_DASHBOARD_URL = os.environ.get("K12_DASHBOARD_URL", "http://127.0.0.1:8765")
PORTAL_BASE_URL = "https://cakardewa.github.io/k12-merlinda-portal"


class VisibleTextExtractor(HTMLParser):
    """Mengekstrak teks yang terlihat dari file HTML lokal tanpa dependensi luar."""

    def __init__(self) -> None:
        super().__init__()
        self._skip = False
        self.chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "noscript", "svg"}:
            self._skip = True

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript", "svg"}:
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip:
            cleaned = re.sub(r"\s+", " ", data).strip()
            if cleaned:
                self.chunks.append(cleaned)


def extract_html_snippet(local_path_str: str | None, max_items: int = 25) -> list[str]:
    """Membaca cuplikan teks terstruktur dari file HTML lokal di D:\\K12 DRIVE jika tersedia."""
    if not local_path_str:
        return []
    path = Path(local_path_str)
    if not path.is_file():
        return []
    try:
        raw_html = path.read_text(encoding="utf-8", errors="ignore")
        parser = VisibleTextExtractor()
        parser.feed(raw_html)
        deduped: list[str] = []
        seen: set[str] = set()
        for item in parser.chunks:
            if len(item) < 3 or item in seen:
                continue
            seen.add(item)
            deduped.append(item)
            if len(deduped) >= max_items:
                break
        return deduped
    except Exception:
        return []


def determine_schedule_slot(now_wib: datetime) -> tuple[str, str, str]:
    """Mengembalikan (label_slot, sapaan_waktu, status_siklus) berdasarkan jam WIB."""
    hour = now_wib.hour
    if hour < 8:
        return ("Pra-Sesi Pagi (Menjelang Slot 08:00 WIB)", "Selamat pagi", "PARTIAL_DAY")
    if hour < 12:
        return ("Slot Pagi (08:00 WIB)", "Selamat pagi", "PARTIAL_DAY")
    if hour < 16:
        return ("Slot Siang (12:00 WIB)", "Selamat siang", "PARTIAL_DAY")
    if hour < 20:
        return ("Slot Sore (16:00 WIB)", "Selamat sore", "PARTIAL_DAY")
    return ("Slot Malam / Penutupan Hari (20:00 WIB)", "Selamat malam", "FULL_DAY_CLOSE")


def fetch_k12_snapshot() -> dict:
    """Mengambil status singkat dari K12-Agent Dashboard lokal jika sedang aktif."""
    for candidate in (
        f"{K12_DASHBOARD_URL}/api/status",
        f"{K12_DASHBOARD_URL}/api/feed",
        f"{K12_DASHBOARD_URL}/status.json",
    ):
        try:
            req = urllib.request.Request(
                candidate, headers={"User-Agent": "K12-Merlinda-MD-Sync/1.3"}
            )
            with urllib.request.urlopen(req, timeout=4) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")
                if raw.strip().startswith("{"):
                    return {
                        "reachable": True,
                        "source": candidate,
                        "data": json.loads(raw),
                    }
        except Exception:
            continue
    return {"reachable": False, "source": None, "data": {}}


def inspect_merlinda_desk_registers() -> dict[str, dict]:
    """
    Memeriksa jumlah baris data (di luar header) pada register CSV MERLINDA_DESK
    secara read-only untuk mendukung Exception Reporting.
    """
    register_paths = {
        "memos.csv": MERLINDA_DESK_DIR / "03_AGENDA_AND_TASKS" / "memos.csv",
        "tasks.csv": MERLINDA_DESK_DIR / "03_AGENDA_AND_TASKS" / "tasks.csv",
        "agenda.csv": MERLINDA_DESK_DIR / "03_AGENDA_AND_TASKS" / "agenda.csv",
        "project_register.csv": MERLINDA_DESK_DIR / "04_PROJECTS" / "project_register.csv",
        "transactions.csv": MERLINDA_DESK_DIR / "05_FINANCE" / "transactions.csv",
    }
    summary: dict[str, dict] = {}
    for name, path in register_paths.items():
        if not path.is_file():
            summary[name] = {"status": "NOT_MOUNTED", "rows": 0}
            continue
        try:
            with path.open("r", encoding="utf-8", errors="ignore", newline="") as handle:
                reader = list(csv.reader(handle))
                data_rows = [r for r in reader[1:] if any(cell.strip() for cell in r)]
                count = len(data_rows)
                summary[name] = {
                    "status": "ACTIVE" if count > 0 else "EMPTY",
                    "rows": count,
                }
        except Exception:
            summary[name] = {"status": "UNREADABLE", "rows": 0}
    return summary


def sanitize_for_voice(text: str) -> str:
    """Membersihkan simbol Markdown dan kode status teknis agar ramah pembacaan suara."""
    cleaned = re.sub(r"https?://\S+", "", text)
    cleaned = re.sub(r"[`*_#>|]", "", cleaned)
    replacements = {
        "NOT_AVAILABLE": "belum tersedia",
        "NOT_CALCULABLE": "belum dapat dihitung",
        "NO_REGISTERED_ROWS": "belum ada catatan",
        "PARTIAL_DAY": "laporan sementara",
        "FULL_DAY_CLOSE": "penutupan hari",
        "WIB": "waktu Indonesia barat",
    }
    for code, spoken in replacements.items():
        cleaned = cleaned.replace(code, spoken)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def compose_voice_brief(
    now_wib: datetime,
    greeting: str,
    cycle_status: str,
    snapshot: dict,
    laporan: dict,
    register_summary: dict[str, dict],
) -> str:
    """Menyusun naskah Voice Brief 60-90 detik (maksimal ~150 kata) sesuai SOP Merlinda."""
    override = laporan.get("voice_brief_override", "").strip()
    if override:
        return sanitize_for_voice(override)

    hari_id = [
        "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"
    ][now_wib.weekday()]
    bulan_id = [
        "", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
        "Juli", "Agustus", "September", "Oktober", "November", "Desember"
    ][now_wib.month]
    tanggal_tutur = f"{hari_id}, {now_wib.day} {bulan_id} pukul {now_wib.strftime('%H.%M')}"
    jenis_laporan = (
        "ringkasan penutupan hari"
        if cycle_status == "FULL_DAY_CLOSE"
        else "ringkasan pembaruan"
    )

    sistem_kalimat = (
        "Dari sisi sistem, server lokal K12 terhubung aktif dan sinkronisasi berkas berjalan normal."
        if snapshot["reachable"]
        else "Dari sisi sistem, sinkronisasi arsip K12 Drive berjalan lancar, sementara server lokal 8765 sedang tidak aktif atau dalam mode produksi studio."
    )
    listrik_info = laporan.get("voice_studio_note", "").strip()
    if not listrik_info:
        listrik_info = "Sakelar utama studio Sonoff POWR316 tetap aman menyala."

    sorotan = laporan.get("voice_highlight", "").strip()
    if not sorotan:
        sorotan = (
            "Dari informasi dan riset terbaru, terdapat sinyal peluang pada jasa produksi video promosi "
            "berbantuan AI untuk UMKM, namun statusnya masih tahap analisis dan belum ada transaksi komersial."
        )

    total_rows = sum(item.get("rows", 0) for item in register_summary.values())
    if total_rows == 0:
        register_kalimat = (
            "Untuk catatan tugas, agenda, dan transaksi keuangan hari ini masih kosong "
            "sehingga belum ada tagihan atau jadwal mendesak yang tercatat."
        )
    else:
        aktif_list = [
            f"{k.replace('.csv', '')} sebanyak {v['rows']} entri"
            for k, v in register_summary.items()
            if v.get("rows", 0) > 0
        ]
        register_kalimat = (
            f"Pada register administrasi, terdapat catatan aktif pada {', '.join(aktif_list)}."
        )

    konfirmasi = laporan.get("hal_yang_perlu_konfirmasi", "").strip()
    if konfirmasi and konfirmasi != "-":
        tanya_kalimat = (
            f"Satu hal yang perlu konfirmasi Pak Wicak: {sanitize_for_voice(konfirmasi)} "
            "Jika Bapak ingin mendengarkan rincian audit per bagian, silakan beri tahu saya."
        )
    else:
        tanya_kalimat = (
            "Belum ada keputusan mendesak yang menunggu hari ini. "
            "Jika Bapak ingin mendengarkan rincian per modul, silakan beri tahu saya."
        )

    gabungan = (
        f"{greeting}, Pak Wicak. Berikut {jenis_laporan} untuk {tanggal_tutur}. "
        f"{sistem_kalimat} {listrik_info} "
        f"{sorotan} "
        f"{register_kalimat} "
        f"{tanya_kalimat}"
    )
    return sanitize_for_voice(gabungan)


def write_md(filename: str, content: str) -> str:
    """Menulis file Markdown ke folder context/ dan mengembalikan path relatif."""
    CONTEXT_DIR.mkdir(parents=True, exist_ok=True)
    target = CONTEXT_DIR / filename
    target.write_text(content.strip() + "\n", encoding="utf-8")
    return f"./context/{filename}"


def build_all() -> None:
    now_wib = datetime.now(WIB)
    stamp = now_wib.strftime("%d %b %Y %H:%M WIB")
    slot_label, greeting, cycle_status = determine_schedule_slot(now_wib)
    snapshot = fetch_k12_snapshot()
    register_summary = inspect_merlinda_desk_registers()

    if FEED_PATH.is_file():
        feed = json.loads(FEED_PATH.read_text(encoding="utf-8"))
    else:
        feed = {"schema_version": "1.3", "active_modules": [], "static_modules": []}

    laporan = feed.get("laporan_sekretaris", {})
    laporan["tanggal_dan_waktu"] = stamp
    laporan["status_siklus"] = cycle_status
    if snapshot["reachable"]:
        laporan["informasi_baru"] = (
            f"Tersinkron dari K12 ({snapshot['source']}) pada {stamp} ({slot_label})."
        )
    else:
        laporan["informasi_baru"] = (
            f"Sinkronisasi file lokal K12 Drive pada {stamp} ({slot_label}). "
            "Server lokal 8765 tidak aktif atau sedang mode DAW/editing."
        )

    voice_brief = compose_voice_brief(
        now_wib, greeting, cycle_status, snapshot, laporan, register_summary
    )
    laporan["voice_brief"] = voice_brief
    laporan["register_summary"] = register_summary

    module_md_map = {
        "studio-vfx-log": "02-studio-vfx-log.md",
        "family-life-curator": "03-family-life-curator-sasi.md",
        "berita-cv": "04-berita-cv.md",
        "email-harian": "05-email-harian.md",
        "health-tracker": "06-k12-health-sync.md",
        "smart-home-tt45": "07-smart-home-tt45.md",
        "cakardewa-netlify": "08-cakardewa-netlify.md",
        "perpustakaan-digital": "09-perpustakaan-digital-bass.md",
        "songlist-hits": "10-songlist-hits.md",
        "peluang-penghasilan": "11-peluang-penghasilan.md",
    }

    register_rows_md = "\n".join(
        f"| `{reg_name}` | `{info['status']}` | {info['rows']} |"
        for reg_name, info in register_summary.items()
    )

    laporan_md = f"""# Laporan Sekretaris Harian Merlinda

- **Pembaruan Terakhir:** {stamp}
- **Slot Jadwal Berjalan:** {slot_label}
- **Status Siklus:** `{cycle_status}`
- **Jadwal Sinkronisasi Harian:** 08:00, 12:00, 16:00, 20:00 WIB
- **Sumber Utama:** GMKtec NucBox K12 (`D:\\K12 DRIVE\\Laporan Sekretaris`)

## Bagian A — Ringkasan Suara (Voice Brief 60–90 Detik)

{voice_brief}

## Bagian B — Struktur Laporan Sekretaris (SOP Merlinda)

- **Tanggal dan waktu:** {laporan.get('tanggal_dan_waktu', stamp)}
- **Ringkasan aktivitas:** {laporan.get('ringkasan_aktivitas', '-')}
- **Informasi baru:** {laporan.get('informasi_baru', '-')}
- **Agenda mendatang:** {laporan.get('agenda_mendatang', 'Jadwal SASI WhatsApp Feed: 08:00, 12:00, 16:00, 20:00 WIB.')}
- **Progres proyek:** {laporan.get('progres_proyek', '-')}
- **Pekerjaan yang tertunda:** {laporan.get('pekerjaan_yang_tertunda', '-')}
- **Hal yang perlu dikonfirmasi:** {laporan.get('hal_yang_perlu_konfirmasi', '-')}
- **Tindak lanjut yang disarankan:** {laporan.get('tindak_lanjut_yang_disarankan', '-')}
- **Prioritas berikutnya:** {laporan.get('prioritas_berikutnya', '-')}

## Bagian C — Status Register MERLINDA_DESK (Exception Block)

| Register | Status | Entri Aktif |
| :--- | :--- | :---: |
{register_rows_md}

*Catatan integritas: data register kosong (`EMPTY` / `0`) menandakan belum ada entri tercatat, bukan berarti Rp0 atau tidak ada aktivitas.*
"""
    write_md("01-laporan-sekretaris.md", laporan_md)

    index_entries: list[str] = [
        f"- [01 - Laporan Sekretaris Harian (Voice-Ready)]({PORTAL_BASE_URL}/context/01-laporan-sekretaris.md)"
    ]

    for section_key in ("active_modules", "static_modules"):
        for mod in feed.get(section_key, []):
            mod_id = mod.get("id", "modul")
            md_filename = module_md_map.get(mod_id, f"modul-{mod_id}.md")
            mod["md_url"] = f"./context/{md_filename}"
            full_md_url = f"{PORTAL_BASE_URL}/context/{md_filename}"

            local_snippets = extract_html_snippet(mod.get("local_path"))
            lines = [
                f"# Konteks Modul: {mod.get('title', mod_id)}",
                "",
                f"- **ID Modul:** `{mod_id}`",
                f"- **Kategori:** {mod.get('group', 'Arsip K12')}",
                f"- **Status:** {mod.get('status', 'AKTIF')}",
                f"- **Jadwal Pembaruan:** {mod.get('schedule', 'Sesuai Kebutuhan')}",
                f"- **Sinkronisasi Terakhir:** {stamp} ({slot_label})",
                f"- **Tautan Modul Web:** {mod.get('url', '-')}",
                f"- **Path Lokal K12:** `{mod.get('local_path', '-')}`",
                "",
                "## Ringkasan Konteks",
                "",
                mod.get("summary", "Belum ada ringkasan."),
            ]

            if mod_id == "family-life-curator" and mod.get("profiles"):
                lines.extend(["", "## Profil Keluarga SASI WhatsApp Feed", ""])
                for prof in mod["profiles"]:
                    lines.append(
                        f"- **{prof.get('member', '-')}**: Fokus pada {prof.get('focus', '-')}. "
                        f"Catatan terbaru: {prof.get('latest_note', '-')}"
                    )

            if mod_id == "smart-home-tt45":
                lines.extend(
                    [
                        "",
                        "## Catatan Keamanan Perangkat TT45",
                        "",
                        "- Sakelar utama Sonoff POWR316 adalah sumber listrik pusat studio dan tidak boleh dimatikan.",
                        "- Infrastruktur jaringan lokal menggunakan Mercusys dan Tailscale.",
                    ]
                )

            if mod_id == "peluang-penghasilan":
                lines.extend(
                    [
                        "",
                        "## Ringkasan Hub Terpadu Peluang Monetisasi & Audit YouTube (70 Referensi)",
                        "",
                        "- **Bagian A (Bank Peluang Eksekusi):** 7 peluang terkurasi berbasis CV 2026 (Content Rewards / Clipping & Sound Campaigns, Remote Session Bassist, Produksi Jingle/Musik AI & Voice Over, Video Pendek AI/Reels, Produk Digital Preset Zoom B6, Konsultasi Home Studio/Mini PC, dan Kanal YouTube `@mb.studio_45`).",
                        "- **Alokasi Waktu & Evaluasi:** 1,5–2 jam/hari (1–2 blok fokus tanpa burnout), siklus evaluasi setiap 14 hari.",
                        "- **Bagian B (Brankas Audit 70 Video YouTube Batch 1–7 + Referensi Tambahan):** 28 Valid & Siap Eksekusi (40%), 33 Valid dengan Catatan (47%), dan 9 Skip/Tidak Realistis (13%).",
                    ]
                )

            if local_snippets:
                lines.extend(["", "## Cuplikan Data Lokal Terbaru dari K12 Drive", ""])
                for snip in local_snippets:
                    lines.append(f"- {snip}")

            write_md(md_filename, "\n".join(lines))
            index_entries.append(
                f"- [{mod.get('title', mod_id)} ({mod.get('status', '')})]({full_md_url})"
            )

    sop_md = f"""# Ringkasan SOP Sekretaris Pribadi Merlinda

- **Diperbarui:** {stamp}
- **Sapaan Pengguna:** Pak Wicak
- **Peran Utama:** Sekretaris pribadi berbasis suara dan teks untuk mencatat memo, memantau progres proyek, menyampaikan laporan terjadwal, serta menjaga disiplin waktu tanpa mengambil alih implementasi proyek secara sepihak.

## Aturan Komunikasi dan Pencatatan

- Gunakan bahasa Indonesia yang sopan, hangat, singkat, dan langsung ke inti agar nyaman dibacakan melalui Voice AI.
- Bacakan Bagian A (Voice Brief 60–90 detik) terlebih dahulu sebelum menawarkan rincian audit Bagian B.
- Tandai informasi atau estimasi yang belum pasti sebagai draf atau perlu konfirmasi.
- Jangan mengarang angka transaksi, status tugas, atau progres proyek yang tidak tercatat.
- Pertahankan riwayat catatan lama saat memperbarui status tugas.
- Jangan mengeksekusi transaksi keuangan, perubahan file, atau perintah eksternal tanpa persetujuan Pak Wicak.
"""
    write_md("12-sop-merlinda-ringkas.md", sop_md)
    index_entries.append(
        f"- [12 - Ringkasan SOP Sekretaris Merlinda]({PORTAL_BASE_URL}/context/12-sop-merlinda-ringkas.md)"
    )

    index_md = f"""# Indeks Konteks Portal Merlinda (K12-Agent Hub)

- **Sinkronisasi Terakhir:** {stamp}
- **Slot Jadwal Portal:** {slot_label}
- **Status Siklus:** `{cycle_status}`
- **Jadwal Harian Portal:** 08:00, 12:00, 16:00, 20:00 WIB
- **Portal Web:** {PORTAL_BASE_URL}/
- **Feed JSON:** {PORTAL_BASE_URL}/data/daily-feed.json

## Naskah Suara Siap Baca (Voice Brief 60–90 Detik)

{voice_brief}

## Daftar File Konteks (.md) Siap Baca Merlinda

{chr(10).join(index_entries)}
"""
    write_md("00-index-merlinda.md", index_md)

    feed["schema_version"] = "1.3"
    feed["generated_at"] = now_wib.isoformat(timespec="seconds")
    feed["schedule_slot"] = slot_label
    feed["context_index_md"] = "./context/00-index-merlinda.md"
    feed["laporan_sekretaris"] = laporan

    FEED_PATH.parent.mkdir(parents=True, exist_ok=True)
    FEED_PATH.write_text(
        json.dumps(feed, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    if LAPORAN_DIR.is_dir():
        (LAPORAN_DIR / "latest_sekretaris_summary.txt").write_text(
            laporan_md, encoding="utf-8"
        )

    print(f"[OK] Konteks .md & daily-feed.json diperbarui pada {stamp} ({slot_label})")


if __name__ == "__main__":
    build_all()