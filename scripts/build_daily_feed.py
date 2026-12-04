r"""
build_daily_feed.py
Menarik data terbaru dari K12-Agent Dashboard (http://127.0.0.1:8765/),
memperbarui data/daily-feed.json (termasuk format Laporan Sekretaris SOP Merlinda),
dan menyalin ringkasan teks siap-baca ke D:\K12 DRIVE\Laporan Sekretaris\latest_sekretaris_summary.txt.
"""
import json
import os
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

WIB = timezone(timedelta(hours=7))
REPO_ROOT = Path(__file__).resolve().parent.parent
FEED_PATH = REPO_ROOT / "data" / "daily-feed.json"
LAPORAN_DIR = Path(os.environ.get("LAPORAN_SEKRETARIS_DIR", r"D:\K12 DRIVE\Laporan Sekretaris"))
K12_DASHBOARD_URL = os.environ.get("K12_DASHBOARD_URL", "http://127.0.0.1:8765")

def fetch_k12_status():
    candidates = [
        f"{K12_DASHBOARD_URL}/api/status",
        f"{K12_DASHBOARD_URL}/api/feed",
        f"{K12_DASHBOARD_URL}/status.json",
        K12_DASHBOARD_URL,
    ]
    for url in candidates:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "K12-GitHub-Sync/1.1"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")
                if resp.headers.get("Content-Type", "").startswith("application/json") or raw.strip().startswith("{"):
                    return {"reachable": True, "source": url, "payload": json.loads(raw)}
                return {"reachable": True, "source": url, "payload": None}
        except Exception:
            continue
    return {"reachable": False, "source": None, "payload": None}

def main():
    if FEED_PATH.exists():
        data = json.loads(FEED_PATH.read_text(encoding="utf-8"))
    else:
        data = {"schema_version": "1.1", "active_modules": [], "static_modules": []}

    now_wib = datetime.now(WIB)
    stamp_str = now_wib.strftime("%d %b %Y %H:%M WIB")
    k12_info = fetch_k12_status()

    data["generated_at"] = now_wib.isoformat(timespec="seconds")
    data["working_folder"] = str(LAPORAN_DIR)
    data["k12_dashboard_reachable"] = k12_info["reachable"]
    data["last_sync_note"] = (
        f"Tersinkron dari K12 ({k12_info['source']}) pada {stamp_str}"
        if k12_info["reachable"]
        else f"Sinkronisasi file lokal K12 Drive pada {stamp_str} (Dashboard 8765 tidak merespons)"
    )

    if isinstance(k12_info.get("payload"), dict):
        data["k12_live_snapshot"] = k12_info["payload"]

    laporan = data.get("laporan_sekretaris", {})
    laporan["tanggal_dan_waktu"] = stamp_str
    laporan["informasi_baru"] = data["last_sync_note"]
    data["laporan_sekretaris"] = laporan

    FEED_PATH.parent.mkdir(parents=True, exist_ok=True)
    FEED_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    # Tulis ringkasan teks Laporan Sekretaris di D:\K12 DRIVE\Laporan Sekretaris jika folder ada
    if LAPORAN_DIR.exists():
        summary_txt = (
            f"Laporan Sekretaris\n"
            f"Tanggal dan waktu: {laporan.get('tanggal_dan_waktu', stamp_str)}\n"
            f"Ringkasan aktivitas: {laporan.get('ringkasan_aktivitas', '-')}\n"
            f"Informasi baru: {laporan.get('informasi_baru', '-')}\n"
            f"Agenda mendatang: {laporan.get('agenda_mendatang', '-')}\n"
            f"Progres proyek: {laporan.get('progres_proyek', '-')}\n"
            f"Pekerjaan yang tertunda: {laporan.get('pekerjaan_yang_tertunda', '-')}\n"
            f"Hal yang perlu dikonfirmasi: {laporan.get('hal_yang_perlu_konfirmasi', '-')}\n"
            f"Tindak lanjut yang disarankan: {laporan.get('tindak_lanjut_yang_disarankan', '-')}\n"
            f"Prioritas berikutnya: {laporan.get('prioritas_berikutnya', '-')}\n"
        )
        (LAPORAN_DIR / "latest_sekretaris_summary.txt").write_text(summary_txt, encoding="utf-8")

    print(f"[OK] daily-feed.json diperbarui pada {data['generated_at']}")

if __name__ == "__main__":
    main()
