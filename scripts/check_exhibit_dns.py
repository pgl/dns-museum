#!/usr/bin/env python3
"""Compare the museum's static exhibit inventory with its public DNS directory."""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path


ZONE = "exhibit.dns.museum."
SERVERS = ("ns1.domainintelligence.uk", "ns2.domainintelligence.uk")


def transfer(server: str) -> str:
    result = subprocess.run(
        ["dig", "@" + server, ZONE, "AXFR", "+noall", "+answer", "+tries=1", "+time=5"],
        # Ignore ~/.digrc display settings, including on older dig without -r.
        env={**os.environ, "HOME": "/"}, capture_output=True, text=True, timeout=15,
    )
    if result.returncode:
        detail = (result.stderr or result.stdout).strip().splitlines()
        raise ValueError(detail[-1] if detail else f"dig exited with status {result.returncode}")
    return result.stdout


def txt_value(data: str) -> str:
    # dig quotes each TXT chunk separately and escapes non-ASCII octets as \DDD.
    if not re.fullmatch(r'(?:"(?:[^"\\]|\\.)*"\s*)+', data):
        raise ValueError(f"invalid TXT value {data!r}")
    chunks = re.findall(r'"((?:[^"\\]|\\.)*)"', data)
    raw = re.sub(rb'\\(\d{3}|.)', lambda m: bytes([int(m[1])]) if len(m[1]) == 3 else m[1],
                 "".join(chunks).encode())
    return raw.decode("utf-8")


def parse_zone(answer: str) -> tuple[str, dict[tuple[str, str], str]]:
    records = {}
    soa = []
    for line in answer.splitlines():
        if not line.strip() or line.startswith(";"):
            continue
        owner, _, _, kind, value = line.split(None, 4)
        owner = owner.lower()
        if len(soa) == 2 or (not soa and (owner, kind) != (ZONE, "SOA")):
            raise ValueError("unexpected record outside AXFR SOA boundaries")
        if owner == ZONE and kind == "SOA":
            soa.append(value)
        if kind not in {"A", "TXT", "URI"} or not owner.endswith("." + ZONE):
            continue
        name = owner.removesuffix("." + ZONE)
        if name == "_acme-challenge" or name.endswith("._acme-challenge"):
            continue
        key = (name, kind)
        if key in records:
            raise ValueError(f"multiple {kind} records for {owner}")
        try:
            records[key] = txt_value(value) if kind == "TXT" else value
        except ValueError as error:
            raise ValueError(f"{owner} {kind}: {error}") from error
    if len(soa) != 2 or soa[0] != soa[1] or len(soa[0].split()) != 7:
        raise ValueError("incomplete AXFR (expected matching opening and closing SOA records)")
    return soa[0].split()[2], records


def check_site(site: Path) -> None:
    entries = json.loads((site / "search-index.json").read_text(encoding="utf-8"))
    pages = {p.parent.name for p in (site / "exhibits").glob("*/index.html")}
    if not pages or len(entries) != len(pages) or {e["slug"] for e in entries} != pages:
        raise ValueError("exhibit pages and search-index.json must match and be nonempty")
    for entry in entries:
        if entry["url"] != f'/exhibits/{entry["slug"]}':
            raise ValueError(f'wrong exhibit URL in search-index.json for {entry["slug"]}')

    problems = []
    address = None
    for server in SERVERS:
        try:
            serial, records = parse_zone(transfer(server))
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            problems.append(f"{server}: cannot verify {ZONE} AXFR: {error}")
            continue
        wildcard = records.pop(("*", "A"), None)
        if not wildcard:
            problems.append(f"{server}: missing wildcard A record for *.{ZONE}")
        elif address and address != wildcard:
            problems.append(f"{server}: wildcard A is {wildcard}, expected {address} as on {SERVERS[0]}")
        else:
            address = wildcard
        expected = {}
        for entry in entries:
            slug = entry["slug"]
            expected[slug, "A"] = wildcard
            expected[slug, "TXT"] = entry["summary"]
            expected[slug, "URI"] = f'10 1 "https://dns.museum{entry["url"]}"'
        print(f"{server}: {ZONE} serial {serial}, published exhibit count {len(pages)}", flush=True)
        for key in sorted(expected.keys() | records.keys()):
            label = f"{server}: {key[0]}.{ZONE} {key[1]}"
            if key not in expected:
                problems.append(f"{label} has no published exhibit")
            elif key not in records:
                problems.append(f"{label} missing")
            elif expected[key] is not None and records[key] != expected[key]:
                problems.append(f"{label} expected {expected[key]!r}, got {records[key]!r}")
    if problems:
        raise ValueError("\n".join(problems))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="staged or published static site directory")
    args = parser.parse_args()
    try:
        check_site(args.site)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Exhibit DNS check failed:\n{error}", file=sys.stderr)
        return 1
    print("Both nameservers match the published exhibits.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
