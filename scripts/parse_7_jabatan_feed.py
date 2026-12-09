#!/usr/bin/env python3
"""
parse_7_jabatan_feed.py
Memindai folder D:\K12 DRIVE\Laporan Sekretaris\MERLINDA_DESK\06_DAILY_REPORTS\
untuk membaca laporan harian dari 7 jabatan (format YYYY-MM-DD_[JABATAN]_[SESI].md),
mengekstrak Bagian A (Voice Brief), Bagian B (Ringkasan Eksekutif), dan Bagian C (Needs Confirmation),
lalu menuliskannya ke:
1. data/7-jabatan-feed.json (dibaca langsung oleh halaman Ruang Pemilik HTML)
2. context/13-laporan-7-jabatan.md (dibaca oleh Voice AI Merlinda)
"""

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

WIB = timezone(timedelta(hours=7))
REPO_ROOT = Path(__file__).resolve().parent.parent
MERLINDA_DESK = Path(
    os.environ.get("MERLINDA_DESK_DIR", r"D:\K12 DRIVE\Laporan Sekretaris\MERLINDA_DESK")
)
REPORTS_DIR = MERLINDA_DESK / "06_DAILY_REPORTS"
FEED_OUT = REPO_ROOT / "data" / "7-jabatan-feed.json"
MD_OUT = REPO_ROOT / "context" / "13-laporan-7-jabatan.md"

VALID_ROLES = {
    "CEO",
    "HEAD_MANAGER",
    "BERITA",
    "PRODUKSI",
    "RISET",
    "PENGEMBANGAN",
    "KEUANGAN",
}

FILENAME_PATTERN = re.compile(
    r"^(\d{4}-\d{2}-\d{2})_(CEO|HEAD_MANAGER|BERITA|PRODUKSI|RISET|PENGEMBANGAN|KEUANGAN)_([A-Z0-9_]+)\.md$"
)


def extract_sections(md_text: str) -> dict:
    """Memisahkan Bagian A, B, C dan baris berlabel [FACT], [ANALYSIS], [PROPOSAL], [NEEDS_CONFIRMATION]."""
    voice_brief = ""
    needs_confirmation = []
    tagged_lines = []

    # Cari blok Bagian A / Voice Brief
    m_voice = re.search(
        r"(?:##+\s*A\s*[·\-:]?\s*Voice\s*Brief.*?\n)(.*?)(?=\n##+\s*B|\Z)",
        md_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if m_voice:
        voice_brief = re.sub(r"\s+", " ", m_voice.group(1)).strip()

    for raw_line in md_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if "[NEEDS_CONFIRMATION]" in line:
            clean_item = re.sub(r"^[-*]\s*", "", line).replace("[NEEDS_CONFIRMATION]", "").strip()
            needs_confirmation.append(clean_item)
        if any(tag in line for tag in ("[FACT]", "[ANALYSIS]", "[PROPOSAL]", "[NEEDS_CONFIRMATION]")):
            tagged_lines.append(re.sub(r"^[-*]\s*", "", line))

    return {
        "voice_brief": voice_brief,
        "needs_confirmation": needs_confirmation,
        "tagged_lines": tagged_lines,
    }


def build_feed() -> None:
    now_wib = datetime.now(WIB)
    today_str = now_wib.strftime("%Y-%m-%d")
    stamp = now_wib.strftime("%d %b %Y %H:%M WIB")

    target_date = today_str
    matched_files = []

    if REPORTS_DIR.is_dir():
        all_files = sorted(REPORTS_DIR.glob("*.md"))
        # Cari file hari ini terlebih dahulu; jika belum ada, ambil tanggal terbaru yang tersedia
        today_files = [f for f in all_files if f.name.startswith(today_str)]
        if today_files:
            matched_files = today_files
        elif all_files:
            latest_prefix = all_files[-1].name[:10]
            if re.match(r"^\d{4}-\d{2}-\d{2}$", latest_prefix):
                target_date = latest_prefix
                matched_files = [f for f in all_files if f.name.startswith(target_date)]

    roles_data = {r: {"reports": [], "last_session": None, "updated_at": None, "latest_summary": ""} for r in VALID_ROLES}
    sessions_data = {}
    all_approvals = []
    priorities = []
    finance_notes = []
    exec_voice_brief = ""

    for fpath in matched_files:
        m = FILENAME_PATTERN.match(fpath.name)
        if not m:
            continue
        _, role, session_code = m.groups()
        raw_text = fpath.read_text(encoding="utf-8", errors="ignore")
        mtime = datetime.fromtimestamp(fpath.stat().st_mtime, tz=WIB).strftime("%H:%M WIB")
        parsed = extract_sections(raw_text)

        summary_block = "\n".join(parsed["tagged_lines"]) if parsed["tagged_lines"] else raw_text[:1200]

        sessions_data[session_code] = {
            "role": role,
            "session": session_code,
            "file": fpath.name,
            "updated_at": mtime,
            "voice_brief": parsed["voice_brief"],
            "summary": summary_block,
            "content": raw_text[:3000],
        }

        roles_data[role]["reports"].append(session_code)
        roles_data[role]["last_session"] = session_code
        roles_data[role]["updated_at"] = mtime
        roles_data[role]["latest_summary"] = summary_block
        if parsed["voice_brief"]:
            roles_data[role]["voice_brief"] = parsed["voice_brief"]

        for item in parsed["needs_confirmation"]:
            all_approvals.append(f"[{role}] {item}")

        if role == "HEAD_MANAGER" and parsed["tagged_lines"]:
            priorities = [ln for ln in parsed["tagged_lines"] if "[FACT]" in ln or "[ANALYSIS]" in ln][:3]

        if role == "KEUANGAN" and parsed["tagged_lines"]:
            finance_notes = parsed["tagged_lines"][:4]

        if role in ("CEO", "HEAD_MANAGER") and parsed["voice_brief"]:
            exec_voice_brief = parsed["voice_brief"]

    if not exec_voice_brief:
        # Gabungkan voice brief yang tersedia jika CEO/HM belum jalan
        available_vb = [v["voice_brief"] for v in roles_data.values() if v.get("voice_brief")]
        exec_voice_brief = " ".join(available_vb[:2]) if available_vb else f"Tercatat {len(sessions_data)} laporan sesi untuk tanggal {target_date}."

    payload = {
        "schema_version": "1.0",
        "date": target_date,
        "updated_at": stamp,
        "voice_brief": exec_voice_brief,
        "priorities": priorities,
        "approvals": all_approvals[:8],
        "finance": finance_notes,
        "sessions": sessions_data,
        "roles": roles_data,
    }

    FEED_OUT.parent.mkdir(parents=True, exist_ok=True)
    FEED_OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    # Susun juga Markdown untuk dibaca Voice AI Merlinda
    md_lines = [
        f"# Konsolidasi Laporan 7 Jabatan mb.studio ({target_date})",
        "",
        f"- **Diperbarui:** {stamp}",
        f"- **Total Sesi Masuk:** {len(sessions_data)} dari 13 sesi harian",
        "",
        "## Voice Brief Eksekutif",
        "",
        exec_voice_brief,
        "",
        "## Status Per Jabatan",
        "",
    ]
    for r_code in ["CEO", "HEAD_MANAGER", "BERITA", "PRODUKSI", "RISET", "PENGEMBANGAN", "KEUANGAN"]:
        info = roles_data[r_code]
        if info["reports"]:
            md_lines.append(f"### {r_code} (Sesi terakhir: {info['last_session']} · {info['updated_at']})")
            md_lines.append(info["latest_summary"] or "-")
            md_lines.append("")
        else:
            md_lines.append(f"### {r_code} (Belum ada laporan masuk)")
            md_lines.append("")

    MD_OUT.parent.mkdir(parents=True, exist_ok=True)
    MD_OUT.write_text("\n".join(md_lines).strip() + "\n", encoding="utf-8")
    print(f"[OK] Feed 7 jabatan berhasil dikompilasi ({len(sessions_data)} sesi) -> {FEED_OUT}")


if __name__ == "__main__":
    build_feed()
