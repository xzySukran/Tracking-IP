![---](https://i.ibb.co.com/rMF8ddK/1aed4704-7d43-4a53-b654-d8b3a25d4f24.webp)

# Tracking IP v2.0

[Bahasa Indonesia](#bahasa-indonesia) | [English](#english)

## Bahasa Indonesia

Tool untuk memperkirakan lokasi alamat IP publik dengan membandingkan 4 sumber data.

### Instalasi (Debian/Ubuntu/Kali)

```bash
git clone https://github.com/xzySukran/Tracking-IP.git
cd Tracking-IP
bash install.sh
```

### Menjalankan

```bash
python3 tracking_IP.py
```

### Yang baru di v2.0

- Memeriksa 4 sumber sekaligus: ipinfo.io, ip-api.com, ipwho.is, freeipapi.com
- Memilih lokasi yang didukung sumber terbanyak dalam radius 50 km
- Tingkat keyakinan: `HIGH`, `MEDIUM`, `LOW`
- Peringatan untuk VPN/proxy, hosting, dan jaringan seluler
- Mendukung IPv6
- Tetap berjalan walau sebagian sumber gagal

### Batasan

- Lokasi IP adalah perkiraan area kota atau ISP, bukan alamat rumah atau posisi GPS.
- `HIGH` berarti sumber-sumbernya sepakat, bukan jaminan lokasinya benar.
- IP yang dicek dikirim ke keempat layanan di atas. ip-api.com versi gratis memakai HTTP tanpa enkripsi dan hanya boleh untuk pemakaian non-komersial.

## English

Estimates the location of a public IP address by comparing 4 data sources.

### Installation (Debian/Ubuntu/Kali)

```bash
git clone https://github.com/xzySukran/Tracking-IP.git
cd Tracking-IP
bash install.sh
```

### Usage

```bash
python3 tracking_IP.py
```

### New in v2.0

- Checks 4 sources at once: ipinfo.io, ip-api.com, ipwho.is, freeipapi.com
- Picks the location backed by the most sources within 50 km
- Confidence level: `HIGH`, `MEDIUM`, `LOW`
- Warnings for VPN/proxy, hosting and mobile networks
- IPv6 support
- Keeps working when some sources fail

### Limitations

- IP location is an estimate of the city or ISP area, not a home address or GPS position.
- `HIGH` means the sources agree, not that the location is guaranteed to be right.
- The IP you check is sent to all four services. The free ip-api.com endpoint uses unencrypted HTTP and is for non-commercial use only.
