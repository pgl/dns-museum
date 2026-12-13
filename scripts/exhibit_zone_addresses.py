#!/usr/bin/env python3
"""Add web addresses to exhibit owners in a BIND text zone read from stdin."""
import argparse
import ipaddress
import re
import sys

ZONE = 'exhibit.dns.museum.'
OWNER = re.compile(r'^([a-z0-9](?:[a-z0-9-]*[a-z0-9])?)\.exhibit\.dns\.museum\.\s+\d+\s+IN\s+(TXT|URI|A|CNAME)\b', re.I)
ADDRESS = re.compile(r'^(\*|[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)\.exhibit\.dns\.museum\.\s+\d+\s+IN\s+A\s+(\S+)', re.I)
SOA = re.compile(r'(^@\s+IN\s+SOA\s+[^\n]*\(\s*)(\d+)', re.M | re.I)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--address', required=True, type=ipaddress.IPv4Address)
    parser.add_argument('--serial', required=True, type=int, help='new serial, greater than both current zone serials')
    args = parser.parse_args()
    text = sys.stdin.read()
    match = SOA.search(text)
    if not match or not int(match.group(2)) < args.serial <= 4294967295:
        parser.error('new serial must exceed the source zone serial and fit in 32 bits')
    records = {}
    addresses = {}
    for line in text.splitlines():
        found = OWNER.match(line)
        if found:
            records.setdefault(found.group(1).lower(), set()).add(found.group(2).upper())
        address = ADDRESS.match(line)
        if address:
            addresses.setdefault(address.group(1).lower(), set()).add(address.group(2))
    exhibits = {name for name, types in records.items() if types & {'TXT', 'URI'}}
    if not exhibits:
        parser.error('no exhibit TXT or URI records found')
    if any('CNAME' in records[name] for name in exhibits):
        parser.error('an exhibit name has a conflicting CNAME')
    for name in exhibits | {'*'}:
        if name in addresses and addresses[name] != {str(args.address)}:
            parser.error(f'{name} has a different A record; review it before proceeding')
    text = SOA.sub(lambda m: m.group(1) + str(args.serial), text, count=1)
    additions = [f'{name}.{ZONE} 3600 IN A {args.address}' for name in sorted(exhibits) if 'A' not in records[name]]
    wildcard = f'*.{ZONE} 3600 IN A {args.address}'
    if '*' not in addresses:
        additions.append(wildcard)
    if additions:
        text = text.rstrip('\n') + '\n' + '\n'.join(additions) + '\n'
    sys.stdout.write(text)


if __name__ == '__main__':
    main()
