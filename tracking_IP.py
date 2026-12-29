#!/usr/bin/env python3
import ipaddress
import math
import sys
from concurrent.futures import ThreadPoolExecutor

import requests

VERSION = "2.0"

G = '\033[32m'
C = '\033[36m'
Y = '\033[33m'
R = '\033[31m'
M = '\033[35m'
B = '\033[34m'
W = '\033[0m'

hand_ascii = rf"""
{Y} _______                _     _                {B}  _____ _____  
{Y}|__   __|          ____  | | (_)        ____   {B} |_   _|  __ \ 
{Y}   | |  __ _ _ __/  __ | | ___  _ __   / () |  {B}   | | | |__) |
{G}   | |/  _` | '__| |   | |/ /  | '_ \  \ __ |  {M}   | | |  ___/ 
{G}   | |  (_| | |  | |__ |   < | | | | |    | |  {M}  _| |_| |  
{R}   |_|\ __,_|_|  \ __,_|_|\ _\ |_| |_|  __| |  {C} |_____|__| 
                                      {R}/ ___ |  {Y}↘
                                                {R}©Razor{C}Xzy {W}v{VERSION}
                                            {W}
"""

TIMEOUT = 10        # detik, per sumber
AGREE_KM = 50       # sumber dianggap sepakat kalau jaraknya <= 50 km


def validate_ip(ip_address):
    try:
        ipaddress.ip_address(ip_address)
    except ValueError:
        return False
    return "%" not in ip_address  # tolak zone id IPv6, mis. fe80::1%eth0


def is_public(ip_address):
    ip = ipaddress.ip_address(ip_address)
    return ip.is_global and not ip.is_multicast


# ---------- Sumber data ----------
# Tiap parser mengubah respons API ke bentuk yang sama.

def parse_ipinfo(d):
    lat, _, lon = (d.get("loc") or "").partition(",")
    return {"city": d.get("city"), "region": d.get("region"), "country": d.get("country"),
            "lat": lat, "lon": lon, "org": d.get("org"), "postal": d.get("postal"),
            "timezone": d.get("timezone"), "hostname": d.get("hostname")}


def parse_ipapi(d):
    if d.get("status") != "success":
        raise ValueError(d.get("message") or "lookup failed")
    return {"city": d.get("city"), "region": d.get("regionName"), "country": d.get("countryCode"),
            "lat": d.get("lat"), "lon": d.get("lon"), "org": d.get("isp"), "postal": d.get("zip"),
            "timezone": d.get("timezone"),
            "mobile": d.get("mobile"), "proxy": d.get("proxy"), "hosting": d.get("hosting")}


def parse_ipwhois(d):
    if not d.get("success"):
        raise ValueError(d.get("message") or "lookup failed")
    return {"city": d.get("city"), "region": d.get("region"),
            "country": d.get("country_code") or d.get("country"),
            "lat": d.get("latitude"), "lon": d.get("longitude"),
            "org": (d.get("connection") or {}).get("isp"), "postal": d.get("postal"),
            "timezone": (d.get("timezone") or {}).get("id")}


def parse_freeipapi(d):
    return {"city": d.get("cityName"), "region": d.get("regionName"), "country": d.get("countryCode"),
            "lat": d.get("latitude"), "lon": d.get("longitude"),
            "org": d.get("asnOrganization"), "postal": d.get("zipCode"), "proxy": d.get("isProxy")}


SOURCES = [
    ("ipinfo.io", "https://ipinfo.io/{ip}/json", parse_ipinfo),
    # ip-api.com versi gratis hanya mendukung HTTP dan hanya untuk non-komersial
    ("ip-api.com", "http://ip-api.com/json/{ip}?fields=status,message,countryCode,regionName,"
                   "city,zip,lat,lon,timezone,isp,mobile,proxy,hosting", parse_ipapi),
    ("ipwho.is", "https://ipwho.is/{ip}", parse_ipwhois),
    ("freeipapi.com", "https://free.freeipapi.com/api/v1/json/{ip}", parse_freeipapi),
]


def clean(value):
    """Rapikan teks dari API dan buang karakter kontrol terminal."""
    if not isinstance(value, str):
        return value
    value = "".join(ch for ch in value if ch.isprintable()).strip()
    return None if value in ("", "-") else value


def to_coords(lat, lon):
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return None  # 0,0 berarti "tidak diketahui"
    return lat, lon


def query_source(source, ip_address):
    name, url, parse = source
    result = {"source": name, "coords": None}
    try:
        response = requests.get(url.format(ip=ip_address), timeout=TIMEOUT)
        if response.status_code == 429:
            raise ValueError("rate limit reached")
        if response.status_code != 200:
            raise ValueError(f"HTTP {response.status_code}")
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("unexpected response")
        result.update({key: clean(value) for key, value in parse(data).items()})
        result["coords"] = to_coords(result.pop("lat"), result.pop("lon"))
        if result["coords"] is None:
            result["error"] = "no coordinates"
    except requests.Timeout:
        result["error"] = "timeout"
    except requests.ConnectionError:
        result["error"] = "connection failed"
    except requests.RequestException:
        result["error"] = "invalid response"
    except AttributeError:  # struktur JSON tidak sesuai
        result["error"] = "invalid response"
    except ValueError as e:
        result["error"] = clean(str(e)) or "invalid response"
    return result


# ---------- Gabungkan hasil ----------

def distance_km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * math.asin(math.sqrt(min(1, h)))


def find_consensus(results):
    """Pilih titik yang didukung sumber terbanyak dalam radius AGREE_KM.

    Hasilnya selalu titik asli dari satu sumber, bukan rata-rata: rata-rata dua
    kota berbeda akan jatuh di tempat yang tidak disebut sumber mana pun.
    """
    located = [r for r in results if r["coords"]]
    if not located:
        return None, [], located

    def supporters(r):
        return [o for o in located if distance_km(r["coords"], o["coords"]) <= AGREE_KM]

    def rank(r):
        group = supporters(r)
        return -len(group), sum(distance_km(r["coords"], o["coords"]) for o in group)

    best = min(located, key=rank)
    return best, supporters(best), located


def get_confidence(agree, total, flags, checked):
    if flags["proxy"] or flags["hosting"] or agree < 2 or agree * 2 <= total:
        return "LOW"
    if agree >= 3 and checked and not flags["mobile"]:
        return "HIGH"
    return "MEDIUM"


# ---------- Tampilan ----------

def show(label, value):
    print(f"{C}{label}: {W}{value or 'N/A'}")


def print_report(ip_address, results):
    best, group, located = find_consensus(results)

    print(f"\n{M}--- Sources ---{W}")
    for r in results:
        if r["coords"]:
            place = ", ".join(r.get(k) or "?" for k in ("city", "region", "country"))
            mark = f"{G}[=]{W}" if r in group else f"{Y}[x]{W}"
            gap = distance_km(best["coords"], r["coords"])
            print(f"{mark} {r['source']:<14} {place} ({gap:.0f} km)")
        else:
            print(f"{R}[!]{W} {r['source']:<14} {r['error']}")

    if best is None:
        print(f"\n{R}No source returned a location. Check your connection or try again later.{W}")
        return

    flags = {k: any(r.get(k) is True for r in results) for k in ("mobile", "proxy", "hosting")}
    checked = any(r.get("hosting") is not None for r in results)  # hanya dari ip-api.com
    level = get_confidence(len(group), len(located), flags, checked)
    color = {"HIGH": G, "MEDIUM": Y, "LOW": R}[level]

    def pick(key, sources):
        return next((r[key] for r in [best] + sources if r.get(key)), None)

    lat, lon = best["coords"]
    print(f"\n{M}--- Result ---{W}")
    show("IP Address", ip_address)
    show("Hostname", pick("hostname", results))
    # Lokasi hanya dari sumber terbaik, supaya kota dan koordinat tidak tercampur
    show("City", best.get("city"))
    show("Region", best.get("region"))
    show("Country", best.get("country"))
    show("Postal Code", best.get("postal"))
    show("Latitude", f"{lat:.4f}")
    show("Longitude", f"{lon:.4f}")
    show("Google Maps Link", f"https://www.google.com/maps?q={lat:.4f},{lon:.4f}")
    show("Organization", pick("org", group + results))
    show("Timezone", pick("timezone", group))
    print(f"{C}Confidence: {color}{level}{W} "
          f"({len(group)} of {len(located)} sources agree within {AGREE_KM} km)")

    if not checked:
        print(f"{Y}! VPN/hosting/mobile check unavailable (ip-api.com did not respond).{W}")
    if flags["proxy"]:
        print(f"{Y}! Proxy/VPN/Tor: this is the server location, not the user's.{W}")
    if flags["hosting"]:
        print(f"{Y}! Hosting/data center: this is a server location.{W}")
    if flags["mobile"]:
        print(f"{Y}! Mobile network: the real location can be in another city.{W}")
    print(f"{Y}! IP location is an estimate of the city/ISP area, not a street address.{W}")


def get_geoip(ip_address):
    if not validate_ip(ip_address):
        print(f"{Y}Invalid IP Address: {ip_address}{W}")
        return
    if not is_public(ip_address):
        print(f"{Y}{ip_address} is a bogon IP (private or reserved).{W}")
        return

    print(f"{B}Checking {len(SOURCES)} sources...{W}")
    with ThreadPoolExecutor(len(SOURCES)) as pool:
        results = list(pool.map(lambda s: query_source(s, ip_address), SOURCES))
    print_report(ip_address, results)

    print(f"\n{Y}| ©OwnerCode by RazorXzy")
    print(f"   ↳ github : https://github.com/muhammadsukran")
    print(f"      ↳ M.SU{W}")


def main():
    # Terminal Windows lama (cp1252) tidak punya karakter seperti "↘"
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    print(hand_ascii)
    try:
        ip_address = input(f"{Y}Public IP Address: {W}").strip()
        get_geoip(ip_address)
    except (KeyboardInterrupt, EOFError):
        print(f"\n{Y}Cancelled.{W}")


if __name__ == "__main__":
    main()
