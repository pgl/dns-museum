#!/bin/sh
set -eu

[ "${RENEWED_LINEAGE:-}" = /etc/letsencrypt/live/dns-museum-exhibit ] || exit 0
certdir=/etc/caddy/dns-museum-wildcard
install -d -o root -g caddy -m 750 "$certdir"
install -o root -g caddy -m 640 "$RENEWED_LINEAGE/fullchain.pem" "$certdir/fullchain.pem.new"
install -o root -g caddy -m 640 "$RENEWED_LINEAGE/privkey.pem" "$certdir/privkey.pem.new"
certkey=$(openssl x509 -in "$certdir/fullchain.pem.new" -pubkey -noout | openssl pkey -pubin -outform DER | openssl dgst -sha256)
privatekey=$(openssl pkey -in "$certdir/privkey.pem.new" -pubout -outform DER | openssl dgst -sha256)
[ "$certkey" = "$privatekey" ] || { printf '%s\n' 'Certificate and private key do not match.' >&2; exit 1; }
expected=$(openssl x509 -in "$certdir/fullchain.pem.new" -noout -fingerprint -sha256)
mv -f "$certdir/fullchain.pem.new" "$certdir/fullchain.pem"
mv -f "$certdir/privkey.pem.new" "$certdir/privkey.pem"
# Caddy 2.11 can reload its startup config on SIGUSR1 without its admin API.
systemctl kill --kill-whom=main --signal=USR1 caddy
for attempt in 1 2 3 4 5; do
    sleep 1
    actual=$(timeout 5 openssl s_client -connect 127.0.0.1:443 -servername renewal-check.exhibit.dns.museum </dev/null 2>/dev/null | openssl x509 -noout -fingerprint -sha256 2>/dev/null) || actual=
    [ "$actual" = "$expected" ] && exit 0
done
printf '%s\n' 'Caddy did not load the renewed exhibit certificate. Check the Caddy service and certificate files.' >&2
exit 1
