#!/bin/sh
# Rilis produk (Django) dari tag Git, di VPS sebagai root:
#   sudo /opt/<nama-app>/app/deploy/rilis.sh <nama-app> v2027.01.15
#   sudo /opt/<nama-app>/app/deploy/rilis.sh <nama-app> --kembali     # kembali ke tag sebelumnya (kode saja)
# Konfigurasi: /etc/<nama-app>/rilis.conf (lihat deploy/rilis.conf.contoh) dan /etc/<nama-app>/env.
# Langkah: backup pg_dump -> checkout tag -> pip install -> migrate -> collectstatic -> restart -> cek https://DOMAIN/sehat/.
# Bila cek gagal: kode + paket dikembalikan otomatis. Migrasi DB TIDAK dibatalkan otomatis; pulihkan dengan
#   pg_restore --clean --no-owner -d <db> <backup .dump>   bila memang perlu.
set -eu

if [ "${RILIS_SALINAN:-}" != "1" ]; then
  tmp=$(mktemp /tmp/rilis.XXXXXX.sh); cp "$0" "$tmp"
  RILIS_SALINAN=1 exec sh "$tmp" "$@"
fi
trap 'rm -f "$0"' EXIT

[ "$(id -u)" = 0 ] || { echo "Jalankan dengan sudo."; exit 1; }
[ $# = 2 ] || { echo "Pemakaian: $0 <nama-app> <tag> | <nama-app> --kembali"; exit 1; }
NAMA=$1
case "$NAMA" in ''|*[!a-z0-9-]*) echo "Nama app hanya huruf kecil, angka, dan '-'."; exit 1;; esac
CONF=/etc/$NAMA/rilis.conf
[ -f "$CONF" ] || { echo "Tidak ada $CONF"; exit 1; }
. "$CONF"
SIMPAN=${RILIS_SIMPAN:-10}
case "$SIMPAN" in ''|*[!0-9]*|0) echo "RILIS_SIMPAN harus bilangan bulat >= 1."; exit 1;; esac
git config --global --get-all safe.directory | grep -qx "$APP_DIR" || git config --global --add safe.directory "$APP_DIR"

sekarang=$(git -C "$APP_DIR" describe --tags --exact-match 2>/dev/null || git -C "$APP_DIR" rev-parse --short HEAD)
if [ "$2" = "--kembali" ]; then
  tujuan=$(grep " OK " "$LOG" 2>/dev/null | tail -1 | awk '{print $4}')
  [ -n "$tujuan" ] && [ "$tujuan" != "$sekarang" ] || { echo "Tidak ada tag sebelumnya di $LOG."; exit 1; }
else
  tujuan=$2
fi
if [ -n "$(git -C "$APP_DIR" status --porcelain --untracked-files=no)" ]; then
  echo "Ada perubahan lokal di $APP_DIR (seharusnya tidak pernah ada)."; git -C "$APP_DIR" status --short; exit 1
fi

echo "== Rilis $NAMA: $sekarang -> $tujuan"
mkdir -p "$BACKUP_DIR"
TS=$(date +%Y%m%d-%H%M%S)
BAK="$BACKUP_DIR/$NAMA-sebelum-rilis-$tujuan-$TS.dump"
runuser -u "$APP_USER" -- pg_dump -Fc -f "$BAK" "$DB_NAME"
echo "== Backup DB: $BAK ($(du -h "$BAK" | cut -f1))"
ls -1t "$BACKUP_DIR"/"$NAMA"-sebelum-rilis-*.dump 2>/dev/null | tail -n +$((SIMPAN + 1)) | while read -r lama; do
  [ "$lama" = "$BAK" ] && continue
  rm -f -- "$lama" && echo "   rotasi: hapus $(basename "$lama")"
done

django() {
  runuser -u "$APP_USER" -- sh -c "set -a; . /etc/$NAMA/env; set +a; cd '$APP_DIR' && '$VENV/bin/python' manage.py $*"
}
pasang() {
  git -C "$APP_DIR" fetch -q --tags --force origin
  git -C "$APP_DIR" -c advice.detachedHead=false checkout -q --detach "$1"
  chown -R root:"$APP_USER" "$APP_DIR"
  chmod -R u=rwX,g=rX,o= "$APP_DIR"
  chmod 750 "$APP_DIR"/deploy/*.sh
  "$VENV/bin/pip" install -q -r "$APP_DIR/requirements.txt"
}
sehat() {
  for i in $(seq 1 30); do
    k=$(curl -s -o /dev/null -w "%{http_code}" --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/sehat/" || true)
    if [ "$k" = 200 ] && systemctl is-active -q "$LAYANAN"; then echo "   sehat: $k"; return 0; fi
    sleep 1
  done
  echo "   TIDAK SEHAT: $k"; return 1
}

MULAI=$(date "+%Y-%m-%d %H:%M:%S")
pasang "$tujuan"
django migrate --noinput
django collectstatic --noinput -v0
systemctl restart "$LAYANAN"
if sehat; then
  echo "$(date '+%F %T') OK $sekarang $tujuan $BAK" >> "$LOG"
  echo "== Selesai: aktif $(git -C "$APP_DIR" describe --tags)"
else
  echo "== Gagal, kembali ke $sekarang (DB tidak dibatalkan)"
  journalctl -u "$LAYANAN" --since "$MULAI" --no-pager | tail -20
  pasang "$sekarang"
  django collectstatic --noinput -v0
  systemctl restart "$LAYANAN"
  sehat && echo "$(date '+%F %T') GAGAL $sekarang $tujuan $BAK (dikembalikan)" >> "$LOG"
  exit 1
fi
