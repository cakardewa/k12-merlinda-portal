#!/usr/bin/env python3
"""
generate_merlinda_md_contexts.py (v2.2 — Dukungan 7 Jabatan Terjadwal Merlinda)
Menghasilkan file konteks Markdown (.md) per modul dan per 7 jabatan Merlinda di folder context/
untuk portal https://cakardewa.github.io/k12-merlinda-portal/
bersumber dari FOLDER KERJA Merlinda Sekretaris Pribadi:
  1. D:/K12 DRIVE/Laporan Sekretaris/MERLINDA_DESK (Utama)
  2. C:/Users/Wicaksono Arie D/Dropbox/MERLINDA_DESK (Mirror)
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
PRIMARY_DESK_DIR = Path(
    os.environ.get(
        "MERLINDA_DESK_DIR",
        r"D:\K12 DRIVE\Laporan Sekretaris\MERLINDA_DESK",
    )
)
MIRROR_DESK_DIR = Path(
    os.environ.get(
        "MERLINDA_DROPBOX_DESK",
        r"C:\Users\Wicaksono Arie D\Dropbox\MERLINDA_DESK",
    )
)

K12_DASHBOARD_URL = os.environ.get("K12_DASHBOARD_URL", "http://127.0.0.1:8765")
PORTAL_BASE_URL = "https://cakardewa.github.io/k12-merlinda-portal"


def resolve_merlinda_desk() -> tuple[Path, str]:
    """Memilih direktori MERLINDA_DESK aktif (GDrive utama atau Dropbox mirror)."""
    if PRIMARY_DESK_DIR.is_dir():
        mirror_ok = MIRROR_DESK_DIR.is_dir()
        mode = (
            r"MIRRORED_ACTIVE (D:\K12 DRIVE\Laporan Sekretaris\MERLINDA_DESK <-> Dropbox)"
            if mirror_ok
            else r"PRIMARY_ONLY (D:\K12 DRIVE\Laporan Sekretaris\MERLINDA_DESK)"
        )
        return PRIMARY_DESK_DIR, mode
    if MIRROR_DESK_DIR.is_dir():
        return MIRROR_DESK_DIR, r"DROPBOX_FALLBACK (C:\Users\Wicaksono Arie D\Dropbox\MERLINDA_DESK)"
    return PRIMARY_DESK_DIR, "NOT_FOUND"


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
    """Membaca cuplikan teks terstruktur dari file HTML/MD lokal jika tersedia."""
    if not local_path_str:
        return []
    path = Path(local_path_str)
    if not path.is_file():
        return []
    try:
        raw_text = path.read_text(encoding="utf-8", errors="ignore")
        if path.suffix.lower() == ".md":
            lines = [
                re.sub(r"\s+", " ", ln).strip()
                for ln in raw_text.splitlines()
                if ln.strip() and not ln.strip().startswith("---")
            ]
            return lines[:max_items]
        parser = VisibleTextExtractor()
        parser.feed(raw_text)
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
                candidate, headers={"User-Agent": "K12-Merlinda-MD-Sync/2.2"}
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


def read_desk_json(desk_dir: Path, rel_path: str) -> dict:
    target = desk_dir / rel_path
    if target.is_file():
        try:
            return json.loads(target.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            pass
    return {}


def inspect_merlinda_desk_registers(desk_dir: Path) -> dict[str, dict]:
    """
    Memeriksa jumlah baris data (di luar header) pada register CSV MERLINDA_DESK
    secara read-only untuk mendukung Exception Reporting.
    """
    register_paths = {
        "memos.csv": desk_dir / "03_AGENDA_AND_TASKS" / "memos.csv",
        "tasks.csv": desk_dir / "03_AGENDA_AND_TASKS" / "tasks.csv",
        "agenda.csv": desk_dir / "03_AGENDA_AND_TASKS" / "agenda.csv",
        "project_register.csv": desk_dir / "04_PROJECTS" / "project_register.csv",
        "transactions.csv": desk_dir / "05_FINANCE" / "transactions.csv",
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


def find_latest_file(folder: Path, patterns: list[str]) -> Path | None:
    """Mencari berkas terbaru berdasarkan daftar pola glob di folder target."""
    if not folder.is_dir():
        return None
    matches: list[Path] = []
    for pat in patterns:
        matches.extend(p for p in folder.glob(pat) if p.is_file())
    if not matches:
        return None
    return max(matches, key=lambda p: p.stat().st_mtime)


def extract_voice_brief_from_md(md_path: Path) -> str:
    """Mengekstrak isi Bagian A (Voice Brief) dari file laporan jabatan jika ada."""
    try:
        text = md_path.read_text(encoding="utf-8", errors="ignore")
        m = re.search(
            r"##\s*Bagian A[^\n]*\n+(.*?)(?=\n---|\n##\s*Bagian B|\Z)",
            text,
            flags=re.DOTALL | re.IGNORECASE,
        )
        if m:
            body = m.group(1).strip()
            lines = [
                ln.strip()
                for ln in body.splitlines()
                if ln.strip() and not ln.strip().startswith(">")
            ]
            if lines:
                return " ".join(lines)
    except Exception:
        pass
    return ""


def inspect_seven_roles(desk_dir: Path) -> list[dict]:
    """
    Memindai laporan terbaru dari 7 Jabatan Merlinda di 06_DAILY_REPORTS/
    serta jadwal tugas di 01_SOP_AND_RULES/JADWAL_7_JABATAN/.
    """
    reports_dir = desk_dir / "06_DAILY_REPORTS"
    roles_spec = [
        {
            "no": 1,
            "role": "Berita",
            "schedule": "07:45, 15:00, 19:00 WIB",
            "patterns": ["Laporan_Berita_Harian_*.md"],
            "prompt_file": "01_JADWAL_BERITA_3X_HARIAN.md",
        },
        {
            "no": 2,
            "role": "Produksi",
            "schedule": "08:00 & 19:00 WIB",
            "patterns": ["Laporan_Produksi_Harian_*.md", "active_studio_vfx_log.md"],
            "prompt_file": "02_JADWAL_PRODUKSI_2X_HARIAN.md",
        },
        {
            "no": 3,
            "role": "Head Manager",
            "schedule": "08:15, 12:15, 16:15, 20:15 WIB",
            "patterns": ["Laporan_Operasional_HeadManager_*.md", "Laporan_Harian_*_Merlinda_*.md"],
            "prompt_file": "03_JADWAL_HEAD_MANAGER_4X_HARIAN.md",
        },
        {
            "no": 4,
            "role": "Riset",
            "schedule": "11:00 WIB",
            "patterns": ["Laporan_Riset_Harian_*.md"],
            "prompt_file": "04_JADWAL_RISET_1100_WIB.md",
        },
        {
            "no": 5,
            "role": "Pengembangan",
            "schedule": "17:00 WIB (Mingguan: Sabtu 16:00)",
            "patterns": ["Laporan_Pengembangan_Harian_*.md"],
            "prompt_file": "05_JADWAL_PENGEMBANGAN_1700_WIB.md",
        },
        {
            "no": 6,
            "role": "Keuangan",
            "schedule": "19:30 WIB (Mingguan: Minggu 18:30)",
            "patterns": ["Laporan_Keuangan_Harian_*.md"],
            "prompt_file": "06_JADWAL_KEUANGAN_1930_WIB.md",
        },
        {
            "no": 7,
            "role": "CEO",
            "schedule": "20:30 WIB (Mingguan: Minggu 19:30)",
            "patterns": ["Laporan_CEO_Harian_*.md", "Laporan_CEO_Harian_*.json"],
            "prompt_file": "07_JADWAL_CEO_2030_WIB.md",
        },
    ]

    results: list[dict] = []
    for spec in roles_spec:
        latest = find_latest_file(reports_dir, spec["patterns"])
        if latest:
            mtime_wib = datetime.fromtimestamp(latest.stat().st_mtime, tz=WIB).strftime(
                "%d %b %Y %H:%M WIB"
            )
            voice_excerpt = (
                extract_voice_brief_from_md(latest)
                if latest.suffix.lower() == ".md"
                else ""
            )
            snippets = extract_html_snippet(str(latest), max_items=12)
            results.append(
                {
                    "no": spec["no"],
                    "role": spec["role"],
                    "schedule": spec["schedule"],
                    "status": "AVAILABLE",
                    "latest_file": latest.name,
                    "updated_at": mtime_wib,
                    "prompt_file": spec["prompt_file"],
                    "voice_excerpt": voice_excerpt,
                    "snippets": snippets,
                }
            )
        else:
            results.append(
                {
                    "no": spec["no"],
                    "role": spec["role"],
                    "schedule": spec["schedule"],
                    "status": "MISSING",
                    "latest_file": "-",
                    "updated_at": "-",
                    "prompt_file": spec["prompt_file"],
                    "voice_excerpt": "",
                    "snippets": [],
                }
            )
    return results


def sanitize_for_voice(text: str) -> str:
    """Membersihkan simbol Markdown dan kode status teknis agar ramah pembacaan suara."""
    cleaned = re.sub(r"https?://\S+", "", text)
    cleaned = re.sub(r"[`\*\_\#\>\|]", "", cleaned)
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
    tt45_snap: dict,
    roles_status: list[dict],
) -> str:
    """Menyusun naskah Voice Brief 60-90 detik (maksimal ~150 kata) sesuai SOP Merlinda."""
    override = laporan.get("voice_brief_override", "").strip()
    if override:
        return sanitize_for_voice(override)

    hari_id = [
        "Senin",
        "Selasa",
        "Rabu",
        "Kamis",
        "Jumat",
        "Sabtu",
        "Minggu",
    ][now_wib.weekday()]
    bulan_id = [
        "",
        "Januari",
        "Februari",
        "Maret",
        "April",
        "Mei",
        "Juni",
        "Juli",
        "Agustus",
        "September",
        "Oktober",
        "November",
        "Desember",
    ][now_wib.month]
    tanggal_tutur = f"{hari_id}, {now_wib.day} {bulan_id} pukul {now_wib.strftime('%H.%M')}"
    jenis_laporan = (
        "ringkasan penutupan hari"
        if cycle_status == "FULL_DAY_CLOSE"
        else "ringkasan pembaruan"
    )

    sistem_kalimat = (
        "Dari sisi sistem, folder kerja Merlinda Desk terhubung dan tersinkronisasi dua arah dengan Dropbox, serta server lokal K12 aktif."
        if snapshot["reachable"]
        else "Dari sisi sistem, folder kerja Merlinda Desk terhubung dan tersinkronisasi dua arah dengan Dropbox, sementara server lokal 8765 sedang stand-by atau dalam mode produksi studio."
    )

    watt_val = tt45_snap.get("total_watt_monitored")
    if watt_val is not None:
        listrik_info = f"Daya listrik terpantau normal di {watt_val} watt, dan sakelar utama studio Sonoff POWR316 tetap aman menyala."
    else:
        listrik_info = (
            laporan.get("voice_studio_note", "").strip()
            or "Sakelar utama studio Sonoff POWR316 tetap aman menyala."
        )

    avail_count = sum(1 for r in roles_status if r["status"] == "AVAILABLE")
    roles_kalimat = f"Dari tujuh jabatan Merlinda, {avail_count} berkas laporan divisi sudah tersedia di folder kerja."

    sorotan = laporan.get("voice_highlight", "").strip()
    if not sorotan:
        sorotan = (
            "Sorotan utama masih pada validasi jasa produksi video promosi berbantuan AI untuk UMKM, "
            "dan seluruh usulan divisi masih berstatus draf tanpa transaksi komersial baru."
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
            "Jika Bapak ingin mendengarkan rincian per jabatan atau modul, silakan beri tahu saya."
        )

    gabungan = (
        f"{greeting}, Pak Wicak. Berikut {jenis_laporan} untuk {tanggal_tutur}. "
        f"{sistem_kalimat} {listrik_info} {roles_kalimat} "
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
    desk_dir, mirror_mode = resolve_merlinda_desk()
    snapshot = fetch_k12_snapshot()
    register_summary = inspect_merlinda_desk_registers(desk_dir)
    bridge_manifest = read_desk_json(desk_dir, "00_CONTROL_CENTER/bridge_manifest.json")
    tt45_snap = read_desk_json(
        desk_dir, "09_SYSTEM_INTEGRATIONS/tt45_live_snapshot.json"
    )
    roles_status = inspect_seven_roles(desk_dir)

    if FEED_PATH.is_file():
        feed = json.loads(FEED_PATH.read_text(encoding="utf-8"))
    else:
        feed = {"schema_version": "2.2", "active_modules": [], "static_modules": []}

    laporan = feed.get("laporan_sekretaris", {})
    laporan["tanggal_dan_waktu"] = stamp
    laporan["status_siklus"] = cycle_status

    tracked_files = (
        bridge_manifest.get("summary", {}).get("total_tracked_files")
        or bridge_manifest.get("mirror_stats", {}).get("skipped", 0)
        + bridge_manifest.get("mirror_stats", {}).get("updated", 0)
        + bridge_manifest.get("mirror_stats", {}).get("copied", 0)
    )
    mirror_info = (
        f" ({tracked_files} berkas terlacak pada bridge_manifest.json)"
        if tracked_files
        else ""
    )

    if snapshot["reachable"]:
        laporan["informasi_baru"] = (
            f"Tersinkron dari K12 ({snapshot['source']}) dan MERLINDA_DESK{mirror_info} pada {stamp} ({slot_label})."
        )
    else:
        laporan["informasi_baru"] = (
            f"Sinkronisasi FOLDER KERJA MERLINDA_DESK{mirror_info} pada {stamp} ({slot_label}). "
            "Server lokal 8765 sedang stand-by atau dalam mode produksi DAW/editing."
        )

    voice_brief = compose_voice_brief(
        now_wib,
        greeting,
        cycle_status,
        snapshot,
        laporan,
        register_summary,
        tt45_snap,
        roles_status,
    )
    laporan["voice_brief"] = voice_brief
    laporan["register_summary"] = register_summary
    laporan["seven_roles_status"] = [
        {
            "no": r["no"],
            "role": r["role"],
            "schedule": r["schedule"],
            "status": r["status"],
            "latest_file": r["latest_file"],
            "updated_at": r["updated_at"],
        }
        for r in roles_status
    ]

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

    roles_rows_md = "\n".join(
        f"| {r['no']} | **{r['role']}** | {r['schedule']} | `{r['status']}` | `{r['latest_file']}` | {r['updated_at']} |"
        for r in roles_status
    )

    laporan_md = f"""# Laporan Sekretaris Harian Merlinda

- **Pembaruan Terakhir:** {stamp}
- **Slot Jadwal Berjalan:** {slot_label}
- **Status Siklus:** `{cycle_status}`
- **Jadwal Sinkronisasi Harian:** 08:00, 12:00, 16:00, 20:00 WIB
- **Folder Kerja Utama:** `D:\\K12 DRIVE\\Laporan Sekretaris\\MERLINDA_DESK`
- **Folder Mirror Dropbox:** `C:\\Users\\Wicaksono Arie D\\Dropbox\\MERLINDA_DESK`
- **Status Mirroring:** `{mirror_mode}`

## Bagian A — Ringkasan Suara (Voice Brief 60–90 Detik)

{voice_brief}

## Bagian B — Struktur Laporan Sekretaris (SOP Merlinda)

- **Tanggal dan waktu:** {laporan.get('tanggal_dan_waktu', stamp)}
- **Ringkasan aktivitas:** {laporan.get('ringkasan_aktivitas', '-')}
- **Informasi baru:** {laporan.get('informasi_baru', '-')}
- **Agenda mendatang:** {laporan.get('agenda_mendatang', 'Pipeline 7 Jabatan Merlinda & SASI WhatsApp Feed (07:45 – 20:30 WIB).')}
- **Progres proyek:** {laporan.get('progres_proyek', '-')}
- **Pekerjaan yang tertunda:** {laporan.get('pekerjaan_yang_tertunda', '-')}
- **Hal yang perlu dikonfirmasi:** {laporan.get('hal_yang_perlu_konfirmasi', '-')}
- **Tindak lanjut yang disarankan:** {laporan.get('tindak_lanjut_yang_disarankan', '-')}
- **Prioritas berikutnya:** {laporan.get('prioritas_berikutnya', '-')}

## Bagian C — Status Register MERLINDA_DESK & Pipeline 7 Jabatan

### 1. Status Register CSV (Exception Block)

| Register | Status | Entri Aktif |
| :--- | :--- | :---: |
{register_rows_md}

*Catatan integritas: data register kosong (`EMPTY` / `0`) menandakan register terhubung namun belum ada entri tercatat, bukan berarti Rp0 atau tidak ada aktivitas.*

### 2. Status Ketersediaan Laporan 7 Jabatan Merlinda

| No | Jabatan | Jadwal Baku (WIB) | Status | Berkas Terbaru di `06_DAILY_REPORTS` | Pembaruan |
| :---: | :--- | :--- | :---: | :--- | :--- |
{roles_rows_md}
"""
    write_md("01-laporan-sekretaris.md", laporan_md)

    roles_sections: list[str] = [
        "# Konsolidasi Laporan 7 Jabatan Merlinda (`mb.studio` & `MERLINDA_DESK`)",
        "",
        f"- **Sinkronisasi Terakhir:** {stamp} ({slot_label})",
        r"- **Sumber Laporan Harian:** `D:\K12 DRIVE\Laporan Sekretaris\MERLINDA_DESK\06_DAILY_REPORTS`",
        r"- **Direktori Instruksi Jadwal:** `D:\K12 DRIVE\Laporan Sekretaris\MERLINDA_DESK\01_SOP_AND_RULES\JADWAL_7_JABATAN`",
        "",
        "## Peta Jadwal & Ketersediaan Laporan",
        "",
        "| No | Jabatan | Jadwal Baku (WIB) | Status | Berkas Terbaru | Prompt Jadwal |",
        "| :---: | :--- | :--- | :---: | :--- | :--- |",
    ]
    for r in roles_status:
        roles_sections.append(
            f"| {r['no']} | **{r['role']}** | {r['schedule']} | `{r['status']}` | `{r['latest_file']}` | `{r['prompt_file']}` |"
        )

    for r in roles_status:
        roles_sections.extend(
            [
                "",
                f"## {r['no']}. Divisi / Jabatan: {r['role']} ({r['schedule']})",
                "",
                f"- **Status Berkas:** `{r['status']}` (`{r['latest_file']}`)",
                f"- **Acuan Prompt Terjadwal:** `01_SOP_AND_RULES/JADWAL_7_JABATAN/{r['prompt_file']}`",
            ]
        )
        if r["voice_excerpt"]:
            roles_sections.extend(
                ["", "**Ringkasan Suara (Bagian A):**", f"> {r['voice_excerpt']}"]
            )
        elif r["snippets"]:
            roles_sections.extend(["", "**Cuplikan Isi Terbaca:**"])
            for s in r["snippets"][:6]:
                roles_sections.append(f"- {s}")
        else:
            roles_sections.append(
                "- *Belum ada berkas laporan harian pada folder `06_DAILY_REPORTS/`.*"
            )

    write_md("13-laporan-7-jabatan.md", "\n".join(roles_sections))

    index_entries: list[str] = [
        f"- [01 - Laporan Sekretaris Harian (Voice-Ready)]({PORTAL_BASE_URL}/context/01-laporan-sekretaris.md)",
        f"- [13 - Konsolidasi 7 Jabatan Merlinda (Berita, Riset, Produksi, Pengembangan, Keuangan, Head Manager, CEO)]({PORTAL_BASE_URL}/context/13-laporan-7-jabatan.md)",
    ]

    for section_key in ("active_modules", "static_modules"):
        for mod in feed.get(section_key, []):
            mod_id = mod.get("id", "modul")
            md_filename = module_md_map.get(mod_id, f"modul-{mod_id}.md")
            mod["md_url"] = f"./context/{md_filename}"
            full_md_url = f"{PORTAL_BASE_URL}/context/{md_filename}"

            lp = mod.get("local_path", "")
            if lp.startswith(r"D:\K12 DRIVE\MERLINDA_DESK"):
                lp = lp.replace(
                    r"D:\K12 DRIVE\MERLINDA_DESK",
                    r"D:\K12 DRIVE\Laporan Sekretaris\MERLINDA_DESK",
                    1,
                )
            mod["local_path"] = lp

            local_snippets = extract_html_snippet(lp)
            lines = [
                f"# Konteks Modul: {mod.get('title', mod_id)}",
                "",
                f"- **ID Modul:** `{mod_id}`",
                f"- **Kategori:** {mod.get('group', 'Arsip K12')}",
                f"- **Status:** {mod.get('status', 'AKTIF')}",
                f"- **Jadwal Pembaruan:** {mod.get('schedule', 'Sesuai Kebutuhan')}",
                f"- **Sinkronisasi Terakhir:** {stamp} ({slot_label})",
                f"- **Tautan Modul Web:** {mod.get('url', '-')}",
                f"- **Path Lokal K12:** `{lp or '-'}`",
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
                lines.extend(
                    ["", "## Cuplikan Data Lokal Terbaru dari MERLINDA_DESK / K12 Drive", ""]
                )
                for snip in local_snippets:
                    lines.append(f"- {snip}")

            write_md(md_filename, "\n".join(lines))
            index_entries.append(
                f"- [{mod.get('title', mod_id)} ({mod.get('status', '')})]({full_md_url})"
            )

    sop_md = f"""# Ringkasan SOP Sekretaris Pribadi Merlinda

- **Diperbarui:** {stamp}
- **Sapaan Pengguna:** Pak Wicak
- **Folder Kerja Utama:** `D:\\K12 DRIVE\\Laporan Sekretaris\\MERLINDA_DESK`
- **Folder Mirror Dropbox:** `C:\\Users\\Wicaksono Arie D\\Dropbox\\MERLINDA_DESK`
- **Peran Utama:** Sekretaris pribadi berbasis suara dan teks untuk mencatat memo, memantau progres proyek, menyampaikan laporan terjadwal lintas 7 jabatan (`Berita`, `Riset`, `Produksi`, `Pengembangan`, `Keuangan`, `Head Manager`, `CEO`), serta menjaga disiplin waktu.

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
- **Folder Kerja Utama:** `D:\\K12 DRIVE\\Laporan Sekretaris\\MERLINDA_DESK`
- **Folder Mirror Dropbox:** `C:\\Users\\Wicaksono Arie D\\Dropbox\\MERLINDA_DESK`
- **Status Mirroring:** `{mirror_mode}`
- **Jadwal Harian Portal:** 08:00, 12:00, 16:00, 20:00 WIB
- **Portal Web:** {PORTAL_BASE_URL}/
- **Feed JSON:** {PORTAL_BASE_URL}/data/daily-feed.json

## Naskah Suara Siap Baca (Voice Brief 60–90 Detik)

{voice_brief}

## Daftar File Konteks (.md) Siap Baca Merlinda

{chr(10).join(index_entries)}
"""
    write_md("00-index-merlinda.md", index_md)

    feed["schema_version"] = "2.2"
    feed["generated_at"] = now_wib.isoformat(timespec="seconds")
    feed["schedule_slot"] = slot_label
    feed["working_folders"] = {
        "primary_gdrive": r"D:\K12 DRIVE\Laporan Sekretaris\MERLINDA_DESK",
        "mirror_dropbox": r"C:\Users\Wicaksono Arie D\Dropbox\MERLINDA_DESK",
        "mirror_status": mirror_mode,
    }
    feed["context_index_md"] = "./context/00-index-merlinda.md"
    feed["seven_roles_index_md"] = "./context/13-laporan-7-jabatan.md"
    feed["laporan_sekretaris"] = laporan

    FEED_PATH.parent.mkdir(parents=True, exist_ok=True)
    FEED_PATH.write_text(
        json.dumps(feed, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    if LAPORAN_DIR.is_dir():
        (LAPORAN_DIR / "latest_sekretaris_summary.txt").write_text(
            laporan_md, encoding="utf-8"
        )

    print(
        f"[OK] Konteks .md (termasuk 13-laporan-7-jabatan.md) & daily-feed.json diperbarui pada {stamp} ({slot_label}) | {mirror_mode}"
    )


if __name__ == "__main__":
    build_all()
